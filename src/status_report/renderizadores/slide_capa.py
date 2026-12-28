"""Renderizador do slide de capa do Status Report.

Placeholders esperados no Slide 1 (capa) do template:

- {{CLIENTE_ID}}    -> identificacao completa (ex.: "131-ID: 0078-25 HONORP - SUPCON")
- {{COORDENADORA}}  -> responsavel pela apresentacao
- {{DATA}}          -> mes/ano da data de referencia (ex.: "Setembro/2026")
- {{DATA_COMPLETA}} -> data completa opcional (ex.: "10/09/2026")
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from status_report.dominio.modelos import DadosRelatorio

_MESES_PT = (
    "Janeiro",
    "Fevereiro",
    "Março",
    "Abril",
    "Maio",
    "Junho",
    "Julho",
    "Agosto",
    "Setembro",
    "Outubro",
    "Novembro",
    "Dezembro",
)


def formatar_mes_capa(data_referencia: date) -> str:
    """Mes/ano da apresentacao, sempre a partir da data escolhida na GUI."""
    return f"{_MESES_PT[data_referencia.month - 1]}/{data_referencia.year}"


@dataclass(frozen=True)
class RenderizadorCapa:
    nome: str = "slide_capa"

    def coletar_substituicoes(self, dados: DadosRelatorio) -> dict[str, str]:
        return {
            "{{CLIENTE_ID}}": dados.cliente.cliente_id_completo,
            "{{COORDENADORA}}": dados.cliente.coordenadora,
            "{{DATA}}": formatar_mes_capa(dados.data_referencia),
            "{{DATA_COMPLETA}}": dados.data_referencia.strftime("%d/%m/%Y"),
        }
