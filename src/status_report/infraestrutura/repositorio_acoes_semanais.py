"""Leitura da planilha semanal de Acoes (Excel no Drive ou Google Sheets).

Mesma logica de Alvos: ignora Processo/Estacionamento e escolhe a aba
com a data mais recente no nome (DDMMYYYY / DD-MM-YYYY / DD/MM/YYYY).
"""
from __future__ import annotations

import datetime
import io
import re
import unicodedata
from datetime import date

import openpyxl
from googleapiclient.http import MediaIoBaseDownload

from status_report.dominio.modelos import AcoesSemanais, ItemAcaoSemanal
from status_report.infraestrutura.repositorio_alvos import (
    escolher_aba_mais_recente,
    parse_data_aba,
)
from status_report.infraestrutura.repositorio_planilha import ler_intervalo
from status_report.infraestrutura.repositorio_projeto_funcional import (
    extrair_id_planilha,
)

_MIME_GOOGLE_SHEET = "application/vnd.google-apps.spreadsheet"
_MIMES_EXCEL = {
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-excel",
}

_LIMITE_LINHAS_SLIDE = 14


class PlanilhaAcoesSemanaisInvalida(RuntimeError):
    """Erro ao localizar/ler a planilha de Acoes Semanais."""


def ler_acoes_semanais(
    sheets,
    drive,
    spreadsheet_id: str,
    mapeamentos: list | None = None,
) -> AcoesSemanais:
    regras = _regras_de_mapeamento(mapeamentos)
    mimetype, nome_arquivo = _obter_metadados(drive, spreadsheet_id)

    if mimetype == _MIME_GOOGLE_SHEET:
        titulos, carregar = _listar_abas_google(sheets, spreadsheet_id)
    elif mimetype in _MIMES_EXCEL:
        titulos, carregar = _listar_abas_excel(drive, spreadsheet_id)
    else:
        raise PlanilhaAcoesSemanaisInvalida(
            f"Tipo de arquivo nao suportado para '{nome_arquivo}' ({mimetype}). "
            "Use um Google Sheets ou um arquivo Excel (.xlsx)."
        )

    try:
        nome_aba, data_aba = escolher_aba_mais_recente(titulos)
    except Exception as erro:  # noqa: BLE001
        raise PlanilhaAcoesSemanaisInvalida(str(erro)) from erro

    linhas = carregar(nome_aba)
    return _parsear_linhas(linhas, nome_aba=nome_aba, data_aba=data_aba, regras=regras)


def _parsear_linhas(
    linhas: list[list[str]],
    *,
    nome_aba: str,
    data_aba: date | None,
    regras: dict[str, list[str]],
) -> AcoesSemanais:
    cliente = _ler_cliente_projeto(linhas)
    idx_cab = _localizar_linha_cabecalho(linhas, regras)
    if idx_cab is None:
        raise PlanilhaAcoesSemanaisInvalida(
            f"Nao encontrei o cabecalho (Descricao / Status) na aba '{nome_aba}'. "
            "Ajuste o mapeamento em Cadastros → Painéis / Colunas (Ações semanais)."
        )

    mapa = _mapear_colunas(linhas[idx_cab], regras)
    itens: list[ItemAcaoSemanal] = []
    for linha in linhas[idx_cab + 1 :]:
        item = _linha_para_item(linha, mapa)
        if item is not None:
            itens.append(item)

    return AcoesSemanais(
        nome_aba=nome_aba,
        data_aba=data_aba,
        cliente_projeto=cliente,
        itens=itens[:_LIMITE_LINHAS_SLIDE],
        total_itens=len(itens),
    )


def _ler_cliente_projeto(linhas: list[list[str]]) -> str:
    for linha in linhas[:4]:
        for i, celula in enumerate(linha):
            if _normalizar(celula) in {"cliente/projeto", "cliente", "projeto"}:
                if i + 1 < len(linha) and (linha[i + 1] or "").strip():
                    return str(linha[i + 1]).strip()
            if str(celula or "").strip().upper().startswith("ID:"):
                return str(celula).strip()
    return ""


def _linha_para_item(linha: list[str], mapa: dict[str, int]) -> ItemAcaoSemanal | None:
    descricao = _valor(linha, mapa.get("descricao"))
    responsavel = _valor(linha, mapa.get("responsavel"))
    status = _valor(linha, mapa.get("status"))
    desfecho = _valor(linha, mapa.get("desfecho"))
    if not descricao and not status:
        return None
    # Ignora linhas da legenda (so status sem descricao util)
    if not descricao and status:
        return None
    return ItemAcaoSemanal(
        descricao=descricao,
        responsavel=responsavel,
        status=status,
        desfecho=desfecho,
    )


def _regras_de_mapeamento(mapeamentos: list | None) -> dict[str, list[str]]:
    if not mapeamentos:
        return {}
    regras: dict[str, list[str]] = {}
    for m in mapeamentos:
        if not getattr(m, "extrair", True) or not getattr(m, "ativo", True):
            continue
        campo = str(getattr(m, "campo_interno", "") or "").strip()
        if not campo:
            continue
        aliases_fn = getattr(m, "aliases", None)
        brutos = aliases_fn() if callable(aliases_fn) else []
        aliases = [_normalizar(str(a)) for a in brutos if _normalizar(str(a))]
        if aliases:
            regras[campo] = aliases
    return regras


def _campo_do_cabecalho(
    celula: str, regras: dict[str, list[str]] | None = None
) -> str | None:
    n = _normalizar(celula)
    if not n:
        return None
    if regras:
        for campo, aliases in regras.items():
            for alias in aliases:
                if n == alias or (len(alias) >= 4 and alias in n):
                    return campo
        return None
    if "descricao" in n or n in {"acao", "ações", "acoes"}:
        return "descricao"
    if "responsavel" in n:
        return "responsavel"
    if n == "status" or n.startswith("status"):
        return "status"
    if "desfecho" in n:
        return "desfecho"
    return None


def _localizar_linha_cabecalho(
    linhas: list[list[str]], regras: dict[str, list[str]] | None = None
) -> int | None:
    for indice, linha in enumerate(linhas):
        campos = {_campo_do_cabecalho(c, regras) for c in linha}
        if "descricao" in campos and "status" in campos:
            return indice
    return None


def _mapear_colunas(
    linha_cabecalho: list[str], regras: dict[str, list[str]] | None = None
) -> dict[str, int]:
    mapa: dict[str, int] = {}
    for indice, celula in enumerate(linha_cabecalho):
        campo = _campo_do_cabecalho(celula, regras)
        if campo and campo not in mapa:
            mapa[campo] = indice
    return mapa


def _valor(linha: list[str], indice: int | None) -> str:
    if indice is None or indice >= len(linha) or linha[indice] is None:
        return ""
    return _formatar_celula(linha[indice])


def _formatar_celula(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, datetime.datetime):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, datetime.date):
        return valor.strftime("%d/%m/%Y")
    return str(valor).strip()


def _normalizar(texto: str) -> str:
    texto = (texto or "").strip().lower()
    decomposto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in decomposto if unicodedata.category(c) != "Mn")


def _obter_metadados(drive, spreadsheet_id: str) -> tuple[str, str]:
    meta = (
        drive.files()
        .get(fileId=spreadsheet_id, fields="mimeType,name", supportsAllDrives=True)
        .execute()
    )
    return meta.get("mimeType", ""), meta.get("name", "")


def _listar_abas_google(sheets, spreadsheet_id: str):
    meta = (
        sheets.spreadsheets()
        .get(spreadsheetId=spreadsheet_id, fields="sheets(properties(title))")
        .execute()
    )
    titulos = [s["properties"]["title"] for s in meta.get("sheets", [])]

    def carregar(titulo: str) -> list[list[str]]:
        bruto = ler_intervalo(sheets, spreadsheet_id, f"'{titulo}'!A1:Z200")
        return [[_formatar_celula(c) for c in linha] for linha in bruto]

    return titulos, carregar


def _listar_abas_excel(drive, spreadsheet_id: str):
    buf = io.BytesIO()
    request = drive.files().get_media(fileId=spreadsheet_id, supportsAllDrives=True)
    downloader = MediaIoBaseDownload(buf, request)
    concluido = False
    while not concluido:
        _, concluido = downloader.next_chunk()
    buf.seek(0)
    wb = openpyxl.load_workbook(buf, data_only=True, read_only=True)
    titulos = list(wb.sheetnames)

    def carregar(titulo: str) -> list[list[str]]:
        ws = wb[titulo]
        linhas: list[list[str]] = []
        for row in ws.iter_rows(max_row=200, max_col=26, values_only=True):
            linhas.append([_formatar_celula(c) for c in row])
        return linhas

    return titulos, carregar


__all__ = [
    "PlanilhaAcoesSemanaisInvalida",
    "extrair_id_planilha",
    "ler_acoes_semanais",
    "parse_data_aba",
]
