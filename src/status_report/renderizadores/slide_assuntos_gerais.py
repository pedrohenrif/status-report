"""Renderizador do slide Assuntos gerais (texto colado na geracao).

Placeholders no template:

- {{ASSUNTOS_GERAIS}}       -> texto livre colado pela coordenadora
- {{MODELO_ASSUNTOS_GERAIS}} -> marcador do slide-modelo (limpo na geracao)
"""
from __future__ import annotations

from dataclasses import dataclass

from status_report.dominio.modelos import DadosRelatorio


@dataclass(frozen=True)
class RenderizadorAssuntosGerais:
    nome: str = "slide_assuntos_gerais"

    def coletar_substituicoes(self, dados: DadosRelatorio) -> dict[str, str]:
        texto = (dados.cliente.assuntos_gerais or "").strip()
        return {"{{ASSUNTOS_GERAIS}}": texto}
