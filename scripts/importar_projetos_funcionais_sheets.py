"""Importa a aba Projetos_Funcionais do Sheets para o Postgres.

Le ID do projeto (col A), link/chip da planilha (col B) e coordenadora (col C),
e grava em ``sr_cadastro_projeto_funcional`` (aba Cadastros do app).

Uso (VPN + .env ok):
    poetry run python scripts/importar_projetos_funcionais_sheets.py
    poetry run python scripts/importar_projetos_funcionais_sheets.py --dry-run

Variavel opcional:
    GOOGLE_PROJECTS_INDEX_RANGE  (padrao: Projetos_Funcionais!A1:C500)
"""
from __future__ import annotations

import argparse
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

from status_report.configuracao import carregar_configuracoes
from status_report.infraestrutura.autenticacao_google import construir_servicos_google
from status_report.infraestrutura.repositorio_cadastros import (
    extrair_codigo_projeto,
    upsert_projeto_funcional,
)
from status_report.infraestrutura.repositorio_postgres import garantir_schema

_INTERVALO_PADRAO = "Projetos_Funcionais!A1:C500"
_RE_HYPERLINK = re.compile(
    r"""^=?HYPERLINK\s*\(\s*["']([^"']+)["']""",
    re.IGNORECASE,
)


def _texto(celula: dict | None) -> str:
    if not celula:
        return ""
    return str(celula.get("formattedValue") or "").strip()


def _chips(celula: dict | None) -> list[tuple[str, str, str]]:
    """Retorna [(uri, rotulo, mime), ...]."""
    if not celula:
        return []
    texto = _texto(celula)
    saida: list[tuple[str, str, str]] = []
    for run in celula.get("chipRuns") or []:
        chip = run.get("chip") or {}
        props = chip.get("richLinkProperties") or {}
        uri = str(props.get("uri") or "").strip()
        mime = str(props.get("mimeType") or "").strip()
        if uri:
            saida.append((uri, texto, mime))
    return saida


def _link_celula(celula: dict | None) -> str:
    if not celula:
        return ""
    hyperlink = str(celula.get("hyperlink") or "").strip()
    if hyperlink:
        return hyperlink
    for run in celula.get("textFormatRuns") or []:
        uri = str((run.get("format") or {}).get("link", {}).get("uri") or "").strip()
        if uri:
            return uri
    formula = str((celula.get("userEnteredValue") or {}).get("formulaValue") or "")
    m = _RE_HYPERLINK.match(formula.strip())
    if m:
        return m.group(1).strip()
    texto = _texto(celula)
    if texto.startswith("http://") or texto.startswith("https://"):
        return texto
    if "/spreadsheets/d/" in texto or "/file/d/" in texto:
        return texto
    return ""


def _escolher_link(celula: dict | None, drive) -> str:
    chips = _chips(celula)
    if not chips:
        return _link_celula(celula)

    # Preferir nome com "funcional" (via Drive se houver varios chips).
    if drive is not None and len(chips) > 1:
        from status_report.infraestrutura.repositorio_projeto_funcional import (
            PlanilhaProjetoInvalida,
            extrair_id_planilha,
        )

        for uri, _rotulo, _mime in chips:
            try:
                file_id = extrair_id_planilha(uri)
            except PlanilhaProjetoInvalida:
                continue
            try:
                meta = (
                    drive.files()
                    .get(fileId=file_id, fields="name", supportsAllDrives=True)
                    .execute()
                )
                nome = str(meta.get("name") or "").lower()
            except Exception:  # noqa: BLE001
                continue
            if "funcional" in nome:
                return uri

    for uri, _rotulo, mime in chips:
        if uri and (
            (mime or "") == "application/vnd.google-apps.spreadsheet"
            or "/spreadsheets/" in uri
        ):
            return uri

    for uri, rotulo, _mime in chips:
        if uri and "funcional" in (rotulo or "").lower():
            return uri

    return chips[0][0]


def _ler_linhas(sheets, spreadsheet_id: str, intervalo: str) -> list[dict]:
    resposta = (
        sheets.spreadsheets()
        .get(
            spreadsheetId=spreadsheet_id,
            ranges=[intervalo],
            includeGridData=True,
            fields=(
                "sheets(data(rowData(values("
                "formattedValue,hyperlink,userEnteredValue,"
                "textFormatRuns,chipRuns"
                "))))"
            ),
        )
        .execute()
    )
    sheets_data = resposta.get("sheets") or []
    if not sheets_data:
        return []
    data = (sheets_data[0].get("data") or [{}])[0]
    return data.get("rowData") or []


def _parece_cabecalho(id_projeto: str, link: str, coord: str) -> bool:
    blob = f"{id_projeto} {link} {coord}".lower()
    return "id_projeto" in blob or "link_planilha" in blob or blob.strip() == "link"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Importa Projetos_Funcionais (Sheets) -> Postgres"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="So lista o que seria gravado, sem escrever no banco",
    )
    parser.add_argument(
        "--intervalo",
        default=os.getenv("GOOGLE_PROJECTS_INDEX_RANGE", _INTERVALO_PADRAO).strip()
        or _INTERVALO_PADRAO,
        help=f"Intervalo A1 (padrao: {_INTERVALO_PADRAO})",
    )
    args = parser.parse_args()

    config = carregar_configuracoes()
    if not config.postgres_configurado():
        print("ERRO: Postgres nao configurado (POSTGRES_* no .env).")
        return 1

    print("=" * 70)
    print("IMPORTACAO Projetos_Funcionais -> sr_cadastro_projeto_funcional")
    print("=" * 70)
    print(f"Planilha: {config.id_planilha_principal}")
    print(f"Intervalo: {args.intervalo}")
    print(f"Modo: {'DRY-RUN' if args.dry_run else 'GRAVAR'}")
    print()

    servicos = construir_servicos_google(config)
    rows = _ler_linhas(
        servicos.sheets, config.id_planilha_principal, args.intervalo
    )
    if not rows:
        print("Nenhuma linha retornada pela planilha.")
        return 1

    if not args.dry_run:
        garantir_schema(config)

    id_atual = ""
    coord_atual = ""
    ok = 0
    pulados = 0
    erros = 0

    for i, row in enumerate(rows, start=1):
        valores = row.get("values") or []
        col_a = valores[0] if len(valores) > 0 else None
        col_b = valores[1] if len(valores) > 1 else None
        col_c = valores[2] if len(valores) > 2 else None

        id_projeto = _texto(col_a)
        coordenadora = _texto(col_c)
        if id_projeto:
            id_atual = id_projeto
        if coordenadora:
            coord_atual = coordenadora

        link = _escolher_link(col_b, servicos.drive)
        if not id_atual and not link:
            continue
        if _parece_cabecalho(id_atual, link, coord_atual):
            continue
        if not link:
            pulados += 1
            print(f"  [{i:03d}] PULADO (sem link): {id_atual or '(vazio)'}")
            continue

        codigo = extrair_codigo_projeto(id_atual) or ""
        if not codigo:
            # Tenta extrair do nome do chip/texto da celula B
            codigo = extrair_codigo_projeto(_texto(col_b)) or ""
        if not codigo:
            pulados += 1
            print(f"  [{i:03d}] PULADO (sem codigo XXXX-YY): {id_atual!r}")
            continue

        print(
            f"  [{i:03d}] {codigo} | {coord_atual or '-'} | "
            f"{(id_atual or '')[:50]} | {link[:60]}"
        )

        if args.dry_run:
            ok += 1
            continue

        try:
            upsert_projeto_funcional(
                config,
                codigo_projeto=codigo,
                id_projeto=id_atual or f"ID: {codigo}",
                link_planilha=link,
                coordenadora=coord_atual,
                atualizado_por="import_sheets",
                ativo=True,
            )
            ok += 1
        except Exception as e:  # noqa: BLE001
            erros += 1
            print(f"         ERRO: {e}")

    print()
    print("-" * 70)
    print(f"Importados/ok: {ok}")
    print(f"Pulados:       {pulados}")
    print(f"Erros:         {erros}")
    if args.dry_run:
        print("(dry-run: nada foi gravado)")
    else:
        print("Concluido.")
    return 0 if erros == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
