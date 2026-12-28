"""Recursos estaticos empacotados com o aplicativo (logo, imagens)."""
from __future__ import annotations

import sys
from importlib.resources import files
from pathlib import Path

LOGO_PNG = "ghr_logo.png"


def caminho_logo() -> Path | None:
    """Retorna o caminho da logo GHR (PNG) ou None se nao encontrada."""
    candidatos: list[Path] = []

    if getattr(sys, "frozen", False):
        # PyInstaller: pasta temporaria (_MEIPASS) e pasta do .exe
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            base = Path(meipass)
            candidatos.append(base / "status_report" / "recursos" / LOGO_PNG)
            candidatos.append(base / "recursos" / LOGO_PNG)
            candidatos.append(base / LOGO_PNG)
        candidatos.append(Path(sys.executable).resolve().parent / LOGO_PNG)

    try:
        candidatos.append(Path(str(files("status_report.recursos") / LOGO_PNG)))
    except Exception:
        pass
    candidatos.append(Path(__file__).with_name(LOGO_PNG))

    for caminho in candidatos:
        if caminho.exists():
            return caminho
    return None
