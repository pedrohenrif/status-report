"""Monta o cronograma resumido (hierarquia) a partir das consultas do ERP."""
from __future__ import annotations

from collections import defaultdict

from status_report.dominio.modelos import (
    CronogramaResumido,
    LinhaCronogramaCabecalho,
    LinhaCronogramaEtapa,
    LinhaCronogramaResumo,
)


def escolher_cabecalho_cronograma(
    cabecalhos: list[LinhaCronogramaCabecalho],
) -> LinhaCronogramaCabecalho | None:
    """Escolhe o cronograma EL ativo (ignora objetivos de inativacao)."""
    if not cabecalhos:
        return None
    vivos = [
        c
        for c in cabecalhos
        if "inativ" not in (c.ds_objetivo or "").lower()
    ]
    candidatos = vivos or cabecalhos
    # Preferir o que tem mais horas previstas/realizadas (cronograma vigente).
    return max(
        candidatos,
        key=lambda c: (c.qt_horas_realizado, c.qt_horas_prevista, c.nr_sequencia),
    )


def _data_exibicao(
    real,
    previsto,
):
    """Prefere data real; cai para prevista (como no Project/Tasy)."""
    return real if real is not None else previsto


def montar_cronograma_resumido(
    cabecalhos: list[LinhaCronogramaCabecalho],
    etapas: list[LinhaCronogramaEtapa],
    *,
    nivel_maximo: int | None = None,
) -> CronogramaResumido | None:
    """Achata a arvore de etapas em linhas ordenadas para o slide.

    ``nivel`` comeca em 1 nas raizes (``nr_seq_superior`` nulo ou apontando
    para etapa inexistente). Se ``nivel_maximo`` for informado, corta a
    profundidade (util para um resumo mais enxuto).
    """
    cabecalho = escolher_cabecalho_cronograma(cabecalhos)
    if cabecalho is None:
        return None

    por_id = {e.nr_sequencia: e for e in etapas}
    filhos: dict[int | None, list[LinhaCronogramaEtapa]] = defaultdict(list)
    for etapa in etapas:
        pai = etapa.nr_seq_superior
        if pai is not None and pai not in por_id:
            pai = None
        filhos[pai].append(etapa)

    for lista in filhos.values():
        lista.sort(key=lambda e: (e.nr_seq_apres, e.nr_sequencia))

    linhas: list[LinhaCronogramaResumo] = []

    def visitar(etapa: LinhaCronogramaEtapa, nivel: int) -> None:
        if nivel_maximo is not None and nivel > nivel_maximo:
            return
        kids = filhos.get(etapa.nr_sequencia, [])
        linhas.append(
            LinhaCronogramaResumo(
                nr_sequencia=etapa.nr_sequencia,
                nome=etapa.ds_atividade,
                nivel=nivel,
                tem_filhos=bool(kids),
                qt_hora_prev=etapa.qt_hora_prev,
                dt_inicio=_data_exibicao(etapa.dt_inicio, etapa.dt_inicio_prev),
                dt_fim=_data_exibicao(etapa.dt_fim, etapa.dt_fim_prev),
                ds_risco=etapa.ds_risco,
            )
        )
        for filho in kids:
            visitar(filho, nivel + 1)

    for raiz in filhos.get(None, []):
        visitar(raiz, 1)

    if not linhas:
        return None

    return CronogramaResumido(cabecalho=cabecalho, linhas=linhas)
