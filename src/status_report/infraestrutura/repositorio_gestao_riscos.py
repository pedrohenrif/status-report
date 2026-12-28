"""Leitura da planilha de Gestao de Riscos (Excel no Drive ou Google Sheets).

Prioridade de aba:
1. Se existir aba com data no nome (DDMMYYYY / DD-MM-YYYY / DD/MM/YYYY),
   usa a mais recente (preparado para o futuro).
2. Caso contrario, usa a aba ''Gestao de Riscos''.
3. Fallback: primeira aba nao-fixa.
"""
from __future__ import annotations

import datetime
import io
import re
import unicodedata
from datetime import date

import openpyxl
from googleapiclient.http import MediaIoBaseDownload

from status_report.dominio.modelos import GestaoRiscos, ItemRisco
from status_report.infraestrutura.repositorio_alvos import parse_data_aba
from status_report.infraestrutura.repositorio_planilha import ler_intervalo
from status_report.infraestrutura.repositorio_projeto_funcional import (
    extrair_id_planilha,
)

_MIME_GOOGLE_SHEET = "application/vnd.google-apps.spreadsheet"
_MIMES_EXCEL = {
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-excel",
}

_ABAS_FIXAS = {
    "processo",
    "estacionamento",
    "catalogo",
    "capa",
    "indice",
    "legenda",
}

_LIMITE_LINHAS_SLIDE = 12
_NOME_ABA_PADRAO = "gestao de riscos"


class PlanilhaGestaoRiscosInvalida(RuntimeError):
    """Erro ao localizar/ler a planilha de Gestao de Riscos."""


def escolher_aba_gestao_riscos(titulos: list[str]) -> tuple[str, date | None]:
    """Seleciona a aba: data mais recente (futuro) ou 'Gestao de Riscos'."""
    candidatas_data: list[tuple[date, str]] = []
    candidata_nome: str | None = None
    outras: list[str] = []

    for titulo in titulos:
        n = _normalizar(titulo)
        if n in _ABAS_FIXAS:
            continue
        dt = parse_data_aba(titulo)
        if dt is not None:
            candidatas_data.append((dt, titulo))
            continue
        if _NOME_ABA_PADRAO in n or n == "riscos":
            candidata_nome = titulo
            continue
        outras.append(titulo)

    if candidatas_data:
        dt, titulo = max(candidatas_data, key=lambda x: x[0])
        return titulo, dt
    if candidata_nome:
        return candidata_nome, None
    if outras:
        return outras[0], None
    raise PlanilhaGestaoRiscosInvalida(
        "Nenhuma aba de Gestao de Riscos encontrada na planilha."
    )


def ler_gestao_riscos(
    sheets,
    drive,
    spreadsheet_id: str,
    mapeamentos: list | None = None,
) -> GestaoRiscos:
    regras = _regras_de_mapeamento(mapeamentos)
    mimetype, nome_arquivo = _obter_metadados(drive, spreadsheet_id)

    if mimetype == _MIME_GOOGLE_SHEET:
        titulos, carregar = _listar_abas_google(sheets, spreadsheet_id)
    elif mimetype in _MIMES_EXCEL:
        titulos, carregar = _listar_abas_excel(drive, spreadsheet_id)
    else:
        raise PlanilhaGestaoRiscosInvalida(
            f"Tipo de arquivo nao suportado para '{nome_arquivo}' ({mimetype}). "
            "Use um Google Sheets ou um arquivo Excel (.xlsx)."
        )

    nome_aba, data_aba = escolher_aba_gestao_riscos(titulos)
    linhas = carregar(nome_aba)
    return _parsear_linhas(linhas, nome_aba=nome_aba, data_aba=data_aba, regras=regras)


def _parsear_linhas(
    linhas: list[list[str]],
    *,
    nome_aba: str,
    data_aba: date | None,
    regras: dict[str, list[str]],
) -> GestaoRiscos:
    itens: list[ItemRisco] = []
    mapa_atual: dict[str, int] | None = None
    secao_atual = ""

    for linha in linhas:
        if not any((c or "").strip() for c in linha):
            continue

        # Titulo de secao (ex.: "Gestao de Riscos", "Riscos Gerenciados")
        if _eh_titulo_secao(linha):
            secao_atual = (linha[0] or "").strip()
            itens.append(
                ItemRisco(
                    data="",
                    risco=secao_atual,
                    consequencia="",
                    criticidade="",
                    medida="",
                    responsavel="",
                    evidencia="",
                    eh_grupo=True,
                )
            )
            mapa_atual = None
            continue

        # Cabecalho de tabela
        if _parece_cabecalho(linha, regras):
            mapa_atual = _mapear_colunas(linha, regras)
            continue

        if mapa_atual is None:
            continue

        item = _linha_para_item(linha, mapa_atual)
        if item is not None:
            itens.append(item)

    itens_dados = [i for i in itens if not i.eh_grupo]
    # Remove cabecalhos de secao sem nenhum item depois deles (limpeza visual)
    limpos = _comprimir_secoes_vazias(itens)
    return GestaoRiscos(
        nome_aba=nome_aba,
        data_aba=data_aba,
        itens=limpos[:_LIMITE_LINHAS_SLIDE],
        total_itens=len(itens_dados),
    )


def _comprimir_secoes_vazias(itens: list[ItemRisco]) -> list[ItemRisco]:
    """Mantem grupo so se houver ao menos um item real a seguir."""
    resultado: list[ItemRisco] = []
    i = 0
    while i < len(itens):
        atual = itens[i]
        if not atual.eh_grupo:
            resultado.append(atual)
            i += 1
            continue
        j = i + 1
        tem_dados = False
        while j < len(itens) and not itens[j].eh_grupo:
            tem_dados = True
            j += 1
        if tem_dados:
            resultado.append(atual)
            resultado.extend(itens[i + 1 : j])
        i = j
    return resultado


def _eh_titulo_secao(linha: list[str]) -> bool:
    preenchidas = [(c or "").strip() for c in linha if (c or "").strip()]
    if len(preenchidas) != 1:
        return False
    n = _normalizar(preenchidas[0])
    return "risco" in n and "data" not in n


def _parece_cabecalho(linha: list[str], regras: dict[str, list[str]] | None) -> bool:
    campos = {_campo_do_cabecalho(c, regras) for c in linha}
    return "risco" in campos and ("data" in campos or "criticidade" in campos)


def _linha_para_item(linha: list[str], mapa: dict[str, int]) -> ItemRisco | None:
    data = _valor(linha, mapa.get("data"))
    risco = _valor(linha, mapa.get("risco"))
    consequencia = _valor(linha, mapa.get("consequencia"))
    criticidade = _valor(linha, mapa.get("criticidade"))
    medida = _valor(linha, mapa.get("medida"))
    responsavel = _valor(linha, mapa.get("responsavel"))
    evidencia = _valor(linha, mapa.get("evidencia"))
    if not any([data, risco, consequencia, criticidade, medida, responsavel, evidencia]):
        return None
    nao_vazios = [
        v
        for v in (risco, consequencia, criticidade, medida, responsavel, evidencia)
        if (v or "").strip()
    ]
    if nao_vazios and all(_eh_na(v) for v in nao_vazios):
        return None
    if not risco and not data:
        return None
    return ItemRisco(
        data=data,
        risco=risco,
        consequencia=consequencia,
        criticidade=criticidade,
        medida=medida,
        responsavel=responsavel,
        evidencia=evidencia,
        eh_grupo=False,
    )


def _eh_na(texto: str) -> bool:
    return _normalizar(texto) in {"n/a", "na", "-", "nao se aplica", "não se aplica"}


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
    if n == "data":
        return "data"
    if "risco" in n:
        return "risco"
    if "consequencia" in n or "prejuizo" in n:
        return "consequencia"
    if "criticidade" in n:
        return "criticidade"
    if "medida" in n or "preventiva" in n:
        return "medida"
    if "responsavel" in n:
        return "responsavel"
    if "evidencia" in n:
        return "evidencia"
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
    texto = str(valor).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}", texto):
        try:
            return datetime.datetime.fromisoformat(texto[:19]).strftime("%d/%m/%Y")
        except ValueError:
            return texto
    return texto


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
    "PlanilhaGestaoRiscosInvalida",
    "escolher_aba_gestao_riscos",
    "extrair_id_planilha",
    "ler_gestao_riscos",
]
