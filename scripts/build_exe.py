# -*- coding: utf-8 -*-
"""Gera o .exe do Gerador de Status Report (PyInstaller).

Uso (na raiz do projeto):
    poetry run python scripts/build_exe.py

Saida:
    dist/GeradorStatusReport/GeradorStatusReport.exe

Para a coordenadora testar, envie a pasta dist/GeradorStatusReport inteira,
junto com .env, credentials/ e a pasta do Instant Client (se usar Oracle).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
NOME = "GeradorStatusReport"
LOGO = RAIZ / "src" / "status_report" / "recursos" / "ghr_logo.png"
ENTRY = RAIZ / "src" / "status_report" / "gui.py"
DIST = RAIZ / "dist" / NOME


def _garantir_pyinstaller() -> None:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("Instalando PyInstaller...")
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "pyinstaller"]
        )


def _gerar_ico() -> Path | None:
    """Tenta gerar .ico a partir do PNG (melhor para o icone do .exe no Windows)."""
    if not LOGO.exists():
        return None
    ico = RAIZ / "src" / "status_report" / "recursos" / "ghr_logo.ico"
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        print("Pillow nao encontrado — o .exe usara o PNG como icone.")
        return LOGO if LOGO.exists() else None

    img = Image.open(LOGO).convert("RGBA")
    tamanhos = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    img.save(ico, format="ICO", sizes=tamanhos)
    print(f"Icone gerado: {ico}")
    return ico


def main() -> None:
    _garantir_pyinstaller()
    icone = _gerar_ico()

    # No Windows o separador de --add-data e ';'
    add_data = f"{LOGO.parent}{';'}status_report/recursos"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--name",
        NOME,
        "--paths",
        str(RAIZ / "src"),
        "--add-data",
        add_data,
        "--collect-submodules",
        "status_report",
        "--hidden-import",
        "oracledb",
        "--hidden-import",
        "psycopg",
        "--hidden-import",
        "psycopg_binary",
        "--hidden-import",
        "googleapiclient",
        "--hidden-import",
        "google.auth",
        "--add-data",
        f"{RAIZ / 'sql'}{';'}sql",
        str(ENTRY),
    ]
    if icone is not None:
        cmd.extend(["--icon", str(icone)])

    print("Rodando:", " ".join(cmd))
    subprocess.check_call(cmd, cwd=str(RAIZ))

    # Copia arquivos de apoio ao lado do exe (se existirem)
    for origem, destino_nome in (
        (RAIZ / ".env", ".env"),
        (RAIZ / ".env", "env"),  # copia visivel — alguns zips/explorers escondem ".env"
        (RAIZ / ".env.example", ".env.example"),
    ):
        if origem.exists():
            shutil.copy2(origem, DIST / destino_nome)
            print(f"Copiado {origem.name} -> {DIST / destino_nome}")

    # Lembrete visivel para quem recebe o pacote
    leia = DIST / "LEIA-ME.txt"
    leia.write_text(
        "\n".join(
            [
                "Gerador de Status Report — GHR",
                "",
                "1. Extraia a PASTA INTEIRA (nao abra o .exe de dentro do zip).",
                "2. Confira se existem nesta pasta:",
                "   - GeradorStatusReport.exe",
                "   - _internal\\",
                "   - .env  (ou o arquivo 'env')",
                "   - credentials\\",
                "   - instantclient_...\\  (Oracle / Controle de Horas)",
                "3. Conecte a VPN da GHR e abra o GeradorStatusReport.exe.",
                "",
                "Se aparecer erro de GOOGLE_SERVICE_ACCOUNT_FILE, o .env nao esta",
                "nesta pasta — baixe/extraia o pacote completo de novo.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(f"Gerado {leia.name}")

    cred = RAIZ / "credentials"
    if cred.is_dir():
        destino = DIST / "credentials"
        if destino.exists():
            shutil.rmtree(destino)
        shutil.copytree(cred, destino)
        print(f"Copiada pasta credentials/ -> {destino}")

    # Instant Client (Oracle) — DLLs nativas; PyInstaller nao empacota isso sozinho.
    for candidato in sorted(RAIZ.glob("instantclient*")):
        if candidato.is_dir():
            destino = DIST / candidato.name
            if destino.exists():
                shutil.rmtree(destino)
            shutil.copytree(candidato, destino)
            print(f"Copiada pasta {candidato.name}/ -> {destino}")
            break

    print()
    print("=" * 60)
    print(f"EXE pronto: {DIST / (NOME + '.exe')}")
    print()
    print("IMPORTANTE: abra o .exe em DIST, nao em build\\")
    print(f"  CORRETO : {DIST / (NOME + '.exe')}")
    print(f"  ERRADO  : {RAIZ / 'build' / NOME / (NOME + '.exe')}")
    print()
    print("Envie a PASTA INTEIRA (nao so o .exe):")
    print(f"  {DIST}")
    print()
    print("O pacote deve incluir:")
    print("  - GeradorStatusReport.exe")
    print("  - _internal\\          (obrigatorio — DLLs do Python)")
    print("  - .env")
    print("  - credentials\\")
    print("  - instantclient*/      (Oracle)")
    print()
    print("Se der erro de python310.dll com o caminho em OneDrive/acentos,")
    print("copie a pasta dist\\GeradorStatusReport para C:\\GHR\\GeradorStatusReport")
    print("e rode o .exe de la.")
    print("=" * 60)


if __name__ == "__main__":
    main()
