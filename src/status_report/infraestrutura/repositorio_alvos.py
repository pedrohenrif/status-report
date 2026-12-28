"""Leitura da planilha semanal de Alvos (Excel no Drive ou Google Sheets).

Fluxo:
1. Baixa/le o arquivo (mesmo padrao do Projeto Funcional).
2. Ignora abas fixas (Processo, Estacionamento, ...).
3. Seleciona a aba com a data mais recente no nome
   (DDMMYYYY, DD/MM/YYYY ou DD-MM-YYYY).
4. Extrai Origem | Dono | Descricao/Acao | Desfecho.
"""
from __future__ import annotations

import datetime
import io
import re
import unicodedata
from datetime import date

import openpyxl
from googleapiclient.http import MediaIoBaseDownload

from status_report.dominio.modelos import AlvosSemana, ItemAlvo
from status_report.infraestrutura.repositorio_planilha import ler_intervalo
from status_report.infraestrutura.repositorio_projeto_funcional import (
    PlanilhaProjetoInvalida,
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
    "capa",
    "indice",
    "legenda",
}

_RE_BARRA = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
_RE_HIFEN = re.compile(r"^(\d{2})-(\d{2})-(\d{4})$")
_RE_COMPACTO = re.compile(r"^(\d{2})(\d{2})(\d{4})$")

_LIMITE_LINHAS_SLIDE = 14


class PlanilhaAlvosInvalida(RuntimeError):
    """Erro ao localizar/ler a planilha de Alvos."""


def parse_data_aba(titulo: str) -> date | None:
    """Converte nome de aba em data, se for um padrao semanal conhecido."""
    t = (titulo or "").strip()
    for rx in (_RE_BARRA, _RE_HIFEN, _RE_COMPACTO):
        m = rx.match(t)
        if not m:
            continue
        dia, mes, ano = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            return date(ano, mes, dia)
        except ValueError:
            return None
    return None


def escolher_aba_mais_recente(titulos: list[str]) -> tuple[str, date | None]:
    """Retorna (nome_aba, data). Prefere abas com data; senão a ultima nao-fixa."""
    candidatas: list[tuple[date, str]] = []
    outras: list[str] = []
    for titulo in titulos:
        if _normalizar(titulo) in _ABAS_FIXAS:
            continue
        dt = parse_data_aba(titulo)
        if dt is not None:
            candidatas.append((dt, titulo))
        else:
            outras.append(titulo)
    if candidatas:
        dt, titulo = max(candidatas, key=lambda x: x[0])
        return titulo, dt
    if outras:
        return outras[-1], None
    raise PlanilhaAlvosInvalida(
        "Nenhuma aba semanal encontrada na planilha de Alvos "
        "(esperado nome DDMMYYYY, DD/MM/YYYY ou DD-MM-YYYY)."
    )


def ler_alvos_semana(
    sheets,
    drive,
    spreadsheet_id: str,
    mapeamentos: list | None = None,
) -> AlvosSemana:
    """Le a aba semanal mais recente e devolve itens tipados."""
    regras = _regras_de_mapeamento(mapeamentos)
    mimetype, nome_arquivo = _obter_metadados(drive, spreadsheet_id)

    if mimetype == _MIME_GOOGLE_SHEET:
        titulos, carregar = _listar_abas_google(sheets, spreadsheet_id)
    elif mimetype in _MIMES_EXCEL:
        titulos, carregar = _listar_abas_excel(drive, spreadsheet_id)
    else:
        raise PlanilhaAlvosInvalida(
            f"Tipo de arquivo nao suportado para '{nome_arquivo}' ({mimetype}). "
            "Use um Google Sheets ou um arquivo Excel (.xlsx)."
        )

    nome_aba, data_aba = escolher_aba_mais_recente(titulos)
    linhas = carregar(nome_aba)
    return _parsear_linhas(linhas, nome_aba=nome_aba, data_aba=data_aba, regras=regras)


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


def _parsear_linhas(
    linhas: list[list[str]],
    *,
    nome_aba: str,
    data_aba: date | None,
    regras: dict[str, list[str]],
) -> AlvosSemana:
    meta = _ler_metadados_cabecalho(linhas)
    idx_cab = _localizar_linha_cabecalho(linhas, regras)
    if idx_cab is None:
        raise PlanilhaAlvosInvalida(
            f"Nao encontrei o cabecalho (Origem / Descricao) na aba '{nome_aba}'. "
            "Ajuste o mapeamento em Cadastros → Painéis / Colunas (Alvos)."
        )

    mapa = _mapear_colunas(linhas[idx_cab], regras)
    itens: list[ItemAlvo] = []
    for linha in linhas[idx_cab + 1 :]:
        item = _linha_para_item(linha, mapa)
        if item is not None:
            itens.append(item)

    # Prioriza linhas de item; grupos entram se houver espaco.
    itens_dados = [i for i in itens if not i.eh_grupo]
    total = len(itens_dados)
    exibicao = itens[:_LIMITE_LINHAS_SLIDE]

    return AlvosSemana(
        nome_aba=nome_aba,
        data_aba=data_aba,
        dt_inicio=meta.get("dt_inicio", ""),
        dt_final=meta.get("dt_final", ""),
        cliente=meta.get("cliente", ""),
        itens=exibicao,
        total_itens=total,
    )


def _ler_metadados_cabecalho(linhas: list[list[str]]) -> dict[str, str]:
    meta: dict[str, str] = {}
    for linha in linhas[:6]:
        if not linha:
            continue
        rotulo = _normalizar(linha[0] if linha else "")
        valor = ""
        if len(linha) > 1:
            valor = _formatar_celula(linha[1])
        if "inicio" in rotulo:
            meta["dt_inicio"] = valor
        elif "final" in rotulo or "fim" in rotulo:
            meta["dt_final"] = valor
        elif "cliente" in rotulo:
            meta["cliente"] = valor
    return meta


def _linha_para_item(linha: list[str], mapa: dict[str, int]) -> ItemAlvo | None:
    origem = _valor(linha, mapa.get("origem"))
    dono = _valor(linha, mapa.get("dono"))
    descricao = _valor(linha, mapa.get("descricao"))
    desfecho = _valor(linha, mapa.get("desfecho"))
    if not origem and not dono and not descricao and not desfecho:
        return None
    # Linha de grupo/secao (ex.: "Sistemas")
    eh_grupo = bool(origem) and not dono and not descricao and not desfecho
    if eh_grupo:
        return ItemAlvo(origem=origem, dono="", descricao="", desfecho="", eh_grupo=True)
    if not descricao and not origem:
        return None
    return ItemAlvo(
        origem=origem,
        dono=dono,
        descricao=descricao,
        desfecho=desfecho,
        eh_grupo=False,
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
    if n == "origem" or n.startswith("origem"):
        return "origem"
    if "dono" in n or "responsavel" in n:
        return "dono"
    if "descricao" in n or n in {"acao", "descrição/ação"}:
        return "descricao"
    if "desfecho" in n or n in {"status", "situacao"}:
        return "desfecho"
    return None


def _localizar_linha_cabecalho(
    linhas: list[list[str]], regras: dict[str, list[str]] | None = None
) -> int | None:
    for indice, linha in enumerate(linhas):
        campos = {_campo_do_cabecalho(c, regras) for c in linha}
        if "origem" in campos and "descricao" in campos:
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
    return str(linha[indice]).strip()


def _formatar_celula(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, datetime.datetime):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, datetime.date):
        return valor.strftime("%d/%m/%Y")
    texto = str(valor).strip()
    # Datas serializadas como '2026-08-13 00:00:00'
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


# ---------------------------------------------------------------------------
# Leitura de arquivo
# ---------------------------------------------------------------------------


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


# Reexport para callers que ja usam o helper de ID.
__all__ = [
    "PlanilhaAlvosInvalida",
    "PlanilhaProjetoInvalida",
    "escolher_aba_mais_recente",
    "extrair_id_planilha",
    "ler_alvos_semana",
    "parse_data_aba",
]
