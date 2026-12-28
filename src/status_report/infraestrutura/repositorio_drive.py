"""Operacoes na Google Drive API: copia, exporta apresentacoes e publica."""
from __future__ import annotations

import io
import re
from datetime import date
from pathlib import Path

from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload

_MIME_GSLIDES = "application/vnd.google-apps.presentation"
_MIME_PPTX = (
    "application/vnd.openxmlformats-officedocument.presentationml.presentation"
)
_MIME_PDF = "application/pdf"


def copiar_apresentacao(
    drive, id_modelo: str, nome_da_copia: str, id_pasta_destino: str | None = None
) -> str:
    body: dict = {"name": nome_da_copia, "mimeType": _MIME_GSLIDES}
    if id_pasta_destino:
        body["parents"] = [id_pasta_destino]
    resposta = (
        drive.files()
        .copy(
            fileId=id_modelo,
            body=body,
            fields="id",
            supportsAllDrives=True,
        )
        .execute()
    )
    return resposta["id"]


def obter_link_arquivo(drive, id_arquivo: str) -> str:
    resposta = (
        drive.files()
        .get(fileId=id_arquivo, fields="webViewLink", supportsAllDrives=True)
        .execute()
    )
    return resposta.get("webViewLink", "")


def remover_arquivo(drive, id_arquivo: str) -> None:
    drive.files().delete(fileId=id_arquivo, supportsAllDrives=True).execute()


def criar_ou_obter_subpasta(drive, id_pasta_pai: str, nome: str) -> str:
    """Retorna o ID de uma subpasta existente ou cria uma nova."""
    nome_seguro = _nome_pasta_seguro(nome)
    nome_escaped = nome_seguro.replace("\\", "\\\\").replace("'", "\\'")
    query = (
        f"name='{nome_escaped}' and '{id_pasta_pai}' in parents "
        f"and mimeType='application/vnd.google-apps.folder' and trashed=false"
    )
    resultado = (
        drive.files()
        .list(q=query, fields="files(id)", supportsAllDrives=True, includeItemsFromAllDrives=True)
        .execute()
    )
    encontrados = resultado.get("files", [])
    if encontrados:
        return encontrados[0]["id"]
    metadata = {
        "name": nome_seguro,
        "mimeType": "application/vnd.google-apps.folder",
        "parents": [id_pasta_pai],
    }
    pasta = (
        drive.files()
        .create(body=metadata, fields="id", supportsAllDrives=True)
        .execute()
    )
    return pasta["id"]


def criar_ou_obter_pasta_coordenadora_data(
    drive,
    id_pasta_saida: str,
    nome_coordenadora: str,
    data_referencia: date,
) -> str:
    """Garante pasta Coordenadora/AAAA-MM-DD e retorna o ID da pasta da data."""
    nome_coord = (nome_coordenadora or "").strip() or "Sem coordenadora"
    id_pasta_coord = criar_ou_obter_subpasta(
        drive=drive,
        id_pasta_pai=id_pasta_saida,
        nome=nome_coord,
    )
    return criar_ou_obter_subpasta(
        drive=drive,
        id_pasta_pai=id_pasta_coord,
        nome=data_referencia.strftime("%Y-%m-%d"),
    )


def verificar_acesso_pasta(drive, id_pasta: str) -> tuple[bool, str]:
    """Testa se o usuario delegado consegue ler a pasta. Retorna (ok, mensagem)."""
    try:
        meta = (
            drive.files()
            .get(
                fileId=id_pasta,
                fields="id,name,mimeType",
                supportsAllDrives=True,
            )
            .execute()
        )
        if meta.get("mimeType") != "application/vnd.google-apps.folder":
            return False, "O link informado nao e uma pasta do Drive."
        return True, str(meta.get("name") or id_pasta)
    except HttpError as erro:
        status = getattr(erro.resp, "status", None)
        if status in {403, 404}:
            return False, "sem_acesso"
        return False, str(erro)
    except Exception as erro:  # noqa: BLE001
        return False, str(erro)


def criar_ou_obter_pasta_cliente_mes_dia(
    drive,
    id_pasta_cliente: str,
    data_referencia: date,
    nome_cliente: str,
) -> str:
    """Estrutura: PastaCliente / AAAA-MM / AAAA-MM-DD - NomeCliente."""
    id_mes = criar_ou_obter_subpasta(
        drive=drive,
        id_pasta_pai=id_pasta_cliente,
        nome=data_referencia.strftime("%Y-%m"),
    )
    nome_dia = (
        f"{data_referencia.strftime('%Y-%m-%d')} - "
        f"{_nome_pasta_seguro(nome_cliente)}"
    )
    return criar_ou_obter_subpasta(
        drive=drive,
        id_pasta_pai=id_mes,
        nome=nome_dia,
    )


def copiar_arquivo_para_pasta(
    drive, id_arquivo: str, id_pasta_destino: str, nome: str | None = None
) -> str:
    """Copia um arquivo ja gerado para outra pasta (mantem o original)."""
    body: dict = {"parents": [id_pasta_destino]}
    if nome:
        body["name"] = nome
    resposta = (
        drive.files()
        .copy(
            fileId=id_arquivo,
            body=body,
            fields="id,webViewLink",
            supportsAllDrives=True,
        )
        .execute()
    )
    return resposta["id"]


def exportar_apresentacao(drive, id_apresentacao: str, mime_type: str) -> bytes:
    """Exporta apresentacao Google Slides para o MIME informado."""
    buffer = io.BytesIO()
    request = drive.files().export_media(
        fileId=id_apresentacao,
        mimeType=mime_type,
    )
    downloader = MediaIoBaseDownload(buffer, request)
    concluido = False
    while not concluido:
        _, concluido = downloader.next_chunk()
    return buffer.getvalue()


def salvar_bytes_local(conteudo: bytes, caminho: Path) -> Path:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_bytes(conteudo)
    return caminho.resolve()


def baixar_apresentacoes_locais(
    drive,
    id_apresentacao: str,
    pasta_base: Path,
    data_referencia: date,
    nome_arquivo: str,
    nome_coordenadora: str = "",
) -> tuple[list[Path], list[str]]:
    """Exporta PDF e PPTX completos. Retorna (arquivos salvos, avisos)."""
    nome_coord = _nome_pasta_seguro(
        (nome_coordenadora or "").strip() or "Sem coordenadora"
    )
    pasta_destino = pasta_base / nome_coord / data_referencia.isoformat()
    nome_base = _nome_arquivo_seguro(nome_arquivo)
    salvos: list[Path] = []
    avisos: list[str] = []

    formatos = (
        ("pdf", _MIME_PDF, "PDF"),
        ("pptx", _MIME_PPTX, "PowerPoint"),
    )
    for extensao, mime_type, rotulo in formatos:
        destino = pasta_destino / f"{nome_base}.{extensao}"
        try:
            conteudo = exportar_apresentacao(drive, id_apresentacao, mime_type)
            salvos.append(salvar_bytes_local(conteudo, destino))
        except HttpError as erro:
            if _eh_limite_exportacao(erro):
                avisos.append(
                    f"{rotulo}: apresentacao completa grande demais para exportar "
                    f"(limite do Google). Edite online pelo link do Drive."
                )
            else:
                avisos.append(f"{rotulo}: falha na exportacao ({erro})")

    return salvos, avisos


def _eh_limite_exportacao(erro: BaseException) -> bool:
    if not isinstance(erro, HttpError):
        return False
    texto = str(erro).lower()
    return "exportsizelimitexceeded" in texto or "too large to be exported" in texto


def _nome_arquivo_seguro(nome: str) -> str:
    limpo = re.sub(r'[<>:"/\\|?*]', "-", (nome or "").strip())
    return limpo or "status-report"


def _nome_pasta_seguro(nome: str) -> str:
    limpo = re.sub(r'[<>:"/\\|?*]', "-", (nome or "").strip())
    limpo = re.sub(r"\s+", " ", limpo).strip(" .")
    return limpo or "Sem coordenadora"
