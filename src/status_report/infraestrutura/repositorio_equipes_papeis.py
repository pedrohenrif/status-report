"""Leitura da planilha Equipes e Papeis (Excel no Drive ou Google Sheets).

Nao rotaciona por abas: usa a aba Modelo (ou similar) e extrai o snapshot
da coluna de data mais recente que tenha dados preenchidos.
"""
from __future__ import annotations

import datetime
import io
import re
import unicodedata
from datetime import date

import openpyxl
from googleapiclient.http import MediaIoBaseDownload

from status_report.dominio.modelos import EquipesPapeis, ItemEquipePapel
from status_report.infraestrutura.repositorio_planilha import ler_intervalo
from status_report.infraestrutura.repositorio_projeto_funcional import (
    extrair_id_planilha,
)

_MIME_GOOGLE_SHEET = "application/vnd.google-apps.spreadsheet"
_MIMES_EXCEL = {
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-excel",
}

_MAX_ITENS_SLIDES = 42  # 2 slides x 21 linhas
_MIN_PREENCHIDOS = 5

_PAPEIS_LIDERANCA = {
    "sponsor",
    "gerente do projeto",
    "fiscal do projeto",
    "coordenador (ghr)",
    "coordenador",
    "responsavel comercial (ghr)",
    "responsavel comercial",
    "arquiteto (ghr)",
    "arquiteto",
}

_CABECALHOS_IGNORAR = {
    "dono do processo",
    "key user",
    "keyuser",
}


class PlanilhaEquipesPapeisInvalida(RuntimeError):
    """Erro ao localizar/ler a planilha de Equipes e Papeis."""


def ler_equipes_papeis(sheets, drive, spreadsheet_id: str) -> EquipesPapeis:
    mimetype, nome_arquivo = _obter_metadados(drive, spreadsheet_id)

    if mimetype == _MIME_GOOGLE_SHEET:
        linhas, nome_aba = _carregar_google(sheets, spreadsheet_id)
    elif mimetype in _MIMES_EXCEL:
        linhas, nome_aba = _carregar_excel(drive, spreadsheet_id)
    else:
        raise PlanilhaEquipesPapeisInvalida(
            f"Tipo de arquivo nao suportado para '{nome_arquivo}' ({mimetype}). "
            "Use um Google Sheets ou um arquivo Excel (.xlsx)."
        )

    return _parsear(linhas, nome_aba=nome_aba)


def _parsear(linhas: list[list], *, nome_aba: str) -> EquipesPapeis:
    if not linhas:
        raise PlanilhaEquipesPapeisInvalida(
            f"Aba '{nome_aba}' vazia na planilha de Equipes e Papeis."
        )

    datas = _localizar_colunas_data(linhas)
    if not datas:
        raise PlanilhaEquipesPapeisInvalida(
            f"Nao encontrei colunas de data na aba '{nome_aba}' "
            "(esperado cabecalho com datas na linha 3)."
        )

    col_dono, data_ref = _escolher_coluna(linhas, datas)
    col_key = col_dono + 1
    itens = _extrair_itens(linhas, col_dono=col_dono, col_key=col_key)
    if not itens:
        raise PlanilhaEquipesPapeisInvalida(
            f"Nenhum papel/processo preenchido na coluna de {data_ref} "
            f"(aba '{nome_aba}')."
        )

    return EquipesPapeis(
        nome_aba=nome_aba,
        data_referencia=data_ref,
        itens=itens[:_MAX_ITENS_SLIDES],
        total_itens=len(itens),
    )


def _localizar_colunas_data(linhas: list[list]) -> list[tuple[int, date]]:
    """Retorna (indice_coluna_0based, data) a partir da linha de datas."""
    candidatos_linhas = []
    for idx in range(min(6, len(linhas))):
        encontrados = []
        for c, valor in enumerate(linhas[idx]):
            dt = _para_data(valor)
            if dt is not None:
                encontrados.append((c, dt))
        if len(encontrados) >= 1:
            candidatos_linhas.append(encontrados)
    if not candidatos_linhas:
        return []
    # Prefere a linha com mais datas (tipicamente a linha 3 / indice 2).
    return max(candidatos_linhas, key=len)


def _escolher_coluna(
    linhas: list[list], datas: list[tuple[int, date]]
) -> tuple[int, date]:
    """Mais recente entre colunas 'completas'; ignora stubs quase vazios."""
    pontuados: list[tuple[int, int, date]] = []
    for col, dt in datas:
        filled = 0
        for linha in linhas[4:]:
            dono = _celula(linha, col)
            key = _celula(linha, col + 1)
            if _eh_cabecalho_interno(dono) or _eh_cabecalho_interno(key):
                continue
            if dono or key:
                filled += 1
        pontuados.append((filled, col, dt))

    max_filled = max((p[0] for p in pontuados), default=0)
    limiar = max(_MIN_PREENCHIDOS, int(0.5 * max_filled)) if max_filled else _MIN_PREENCHIDOS
    com_dados = [p for p in pontuados if p[0] >= limiar]
    if com_dados:
        melhor = max(com_dados, key=lambda p: (p[2], p[0]))
    else:
        melhor = max(pontuados, key=lambda p: (p[0], p[2]))
    return melhor[1], melhor[2]


def _extrair_itens(
    linhas: list[list], *, col_dono: int, col_key: int
) -> list[ItemEquipePapel]:
    # Coluna B = papel/processo (indice 1). Fallback: primeira coluna com texto.
    col_papel = 1 if any(_celula(l, 1) for l in linhas[4:12]) else 0
    itens: list[ItemEquipePapel] = []
    i = 4
    while i < len(linhas):
        papel = _celula(linhas[i], col_papel)
        dono = _celula(linhas[i], col_dono)
        key = _celula(linhas[i], col_key)
        if _eh_cabecalho_interno(papel) or _eh_cabecalho_interno(dono):
            i += 1
            continue
        if not papel:
            i += 1
            continue

        key_user = key
        # Padrao da planilha: linha do processo = Dono; linha seguinte (sem nome)
        # traz o Key User na mesma coluna do Dono.
        if i + 1 < len(linhas):
            prox_papel = _celula(linhas[i + 1], col_papel)
            prox_dono = _celula(linhas[i + 1], col_dono)
            prox_key = _celula(linhas[i + 1], col_key)
            if (
                not prox_papel
                and (prox_dono or prox_key)
                and not _eh_cabecalho_interno(prox_dono)
                and not _eh_cabecalho_interno(prox_key)
            ):
                key_user = prox_key or prox_dono
                i += 1

        itens.append(
            ItemEquipePapel(
                papel=papel,
                dono=dono,
                key_user=key_user,
                eh_lideranca=_eh_lideranca(papel),
            )
        )
        i += 1
    return itens


def _eh_lideranca(papel: str) -> bool:
    n = _normalizar(papel)
    if n in _PAPEIS_LIDERANCA:
        return True
    return any(
        n.startswith(p)
        for p in (
            "sponsor",
            "gerente",
            "fiscal",
            "coordenador",
            "responsavel comercial",
            "arquiteto",
        )
    )


def _eh_cabecalho_interno(texto: str) -> bool:
    return _normalizar(texto) in _CABECALHOS_IGNORAR


def _para_data(valor) -> date | None:
    if valor is None or valor == "":
        return None
    if isinstance(valor, datetime.datetime):
        return valor.date()
    if isinstance(valor, datetime.date):
        return valor
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        # Serial Excel / Sheets
        try:
            base = datetime.datetime(1899, 12, 30)
            return (base + datetime.timedelta(days=float(valor))).date()
        except (OverflowError, ValueError):
            return None
    texto = str(valor).strip()
    if not texto:
        return None
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y", "%d-%m-%y"):
        try:
            return datetime.datetime.strptime(texto, fmt).date()
        except ValueError:
            continue
    # Ex.: 23-jul-26 / 23/jul/2026
    m = re.match(
        r"^(\d{1,2})[\-/\s]([A-Za-zçÇ]{3,9})[\-/\s](\d{2,4})$",
        texto,
    )
    if m:
        meses = {
            "jan": 1,
            "fev": 2,
            "mar": 3,
            "abr": 4,
            "mai": 5,
            "jun": 6,
            "jul": 7,
            "ago": 8,
            "set": 9,
            "out": 10,
            "nov": 11,
            "dez": 12,
        }
        mes = meses.get(_normalizar(m.group(2))[:3])
        if mes:
            ano = int(m.group(3))
            if ano < 100:
                ano += 2000
            try:
                return date(ano, mes, int(m.group(1)))
            except ValueError:
                return None
    return None


def _celula(linha: list, indice: int) -> str:
    if indice < 0 or indice >= len(linha):
        return ""
    return _formatar(linha[indice])


def _formatar(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, datetime.datetime):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, datetime.date):
        return valor.strftime("%d/%m/%Y")
    return re.sub(r"\s+", " ", str(valor).replace("\n", " ")).strip()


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


def _escolher_aba(titulos: list[str]) -> str:
    for t in titulos:
        if _normalizar(t) == "modelo":
            return t
    for t in titulos:
        n = _normalizar(t)
        if "equipe" in n or "papel" in n:
            return t
    if not titulos:
        raise PlanilhaEquipesPapeisInvalida("Planilha sem abas.")
    return titulos[0]


def _carregar_excel(drive, spreadsheet_id: str) -> tuple[list[list], str]:
    buf = io.BytesIO()
    request = drive.files().get_media(fileId=spreadsheet_id, supportsAllDrives=True)
    downloader = MediaIoBaseDownload(buf, request)
    concluido = False
    while not concluido:
        _, concluido = downloader.next_chunk()
    buf.seek(0)
    wb = openpyxl.load_workbook(buf, data_only=True, read_only=True)
    nome_aba = _escolher_aba(list(wb.sheetnames))
    ws = wb[nome_aba]
    linhas: list[list] = []
    for row in ws.iter_rows(max_row=300, max_col=80, values_only=True):
        linhas.append(list(row))
    return linhas, nome_aba


def _carregar_google(sheets, spreadsheet_id: str) -> tuple[list[list], str]:
    meta = (
        sheets.spreadsheets()
        .get(spreadsheetId=spreadsheet_id, fields="sheets(properties(title))")
        .execute()
    )
    titulos = [s["properties"]["title"] for s in meta.get("sheets", [])]
    nome_aba = _escolher_aba(titulos)
    bruto = ler_intervalo(sheets, spreadsheet_id, f"'{nome_aba}'!A1:BZ300")
    return [list(linha) for linha in bruto], nome_aba


__all__ = [
    "PlanilhaEquipesPapeisInvalida",
    "extrair_id_planilha",
    "ler_equipes_papeis",
]
