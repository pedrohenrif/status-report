"""Testa se o cronograma retorna dados (sem filtro ie_estrutura = 'EL').

Uso:
    poetry run python scripts/testar_cronograma.py [nr_seq_proj] [nr_seq_cliente]
    poetry run python scripts/testar_cronograma.py 2498
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

from status_report.aplicacao.agregacao_cronograma import (
    escolher_cabecalho_cronograma,
    montar_cronograma_resumido,
)
from status_report.configuracao import carregar_configuracoes
from status_report.infraestrutura.repositorio_oracle import (
    consultar_cronograma_cabecalho,
    consultar_cronograma_etapas,
)


def main() -> int:
    nr_seq_proj = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    nr_seq_cliente = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    if not nr_seq_proj:
        print("Uso: python scripts/testar_cronograma.py <nr_seq_proj> [nr_seq_cliente]")
        return 1

    config = carregar_configuracoes()
    print(f"Projeto #{nr_seq_proj} | cliente #{nr_seq_cliente or 'qualquer'}")
    print("-" * 60)

    cabecalhos = consultar_cronograma_cabecalho(config, nr_seq_cliente, nr_seq_proj)
    print(f"Cabecalhos encontrados: {len(cabecalhos)}")
    for c in cabecalhos:
        print(
            f"  seq={c.nr_sequencia} | prev={c.qt_horas_prevista} | "
            f"real={c.qt_horas_realizado} | {c.ds_objetivo[:60]}"
        )

    cab = escolher_cabecalho_cronograma(cabecalhos)
    if cab is None:
        print("\nNenhum cabecalho escolhido — sem dados.")
        return 2

    print(f"\nEscolhido: seq={cab.nr_sequencia} ({cab.ds_objetivo})")
    etapas = consultar_cronograma_etapas(config, cab.nr_sequencia)
    print(f"Etapas brutas: {len(etapas)}")

    crono = montar_cronograma_resumido(cabecalhos, etapas)
    if crono is None:
        print("Agregacao vazia (sem linhas para o slide).")
        return 3

    print(f"Linhas no slide: {len(crono.linhas)}")
    for linha in crono.linhas[:25]:
        indent = "  " * max(0, linha.nivel - 1)
        print(
            f"  {indent}[n{linha.nivel}] {linha.nome[:70]} | "
            f"{linha.qt_hora_prev}h"
        )
    if len(crono.linhas) > 25:
        print(f"  ... (+{len(crono.linhas) - 25} linhas)")
    print("\nOK — retornou dados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
