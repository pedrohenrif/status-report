"""Renderiza o slide do Cronograma Resumido ({{MODELO_CRONOGRAMA}}).

Layout (estilo GHR, hierarquia colorida por nivel):
- mini cabecalho do cronograma EL (objetivo, horas, datas);
- tabela Nome | Trabalho | Inicio | Termino com indentacao e cores por nivel.
"""
from __future__ import annotations

from datetime import date, datetime

from status_report.dominio.modelos import CronogramaResumido, LinhaCronogramaResumo
from status_report.infraestrutura.repositorio_tabela_slide import (
    COR_BRANCO,
    COR_CABECALHO,
    COR_TEXTO,
    LayoutTabela,
    PlantaTabela,
    executar_plantas,
)

_TITULO = "cronograma"
_MARGEM = 0.35
_GAP = 0.12
_Y_TOPO_PADRAO = 1.55
_MARGEM_APOS_TITULO = 0.12
_POL = 914400
_MAX_LINHAS_POR_SLIDE = 16

# Fundos por nivel (rgb 0..1) — azuis/cinzas GHR, mais escuro conforme aprofunda.
_FUNDOS_NIVEL: dict[int, dict[str, float]] = {
    1: {"red": 0.78, "green": 0.88, "blue": 0.96},   # azul claro
    2: {"red": 0.86, "green": 0.89, "blue": 0.93},   # cinza azulado
    3: {"red": 0.78, "green": 0.82, "blue": 0.87},
    4: {"red": 0.70, "green": 0.75, "blue": 0.81},
    5: {"red": 0.58, "green": 0.64, "blue": 0.71},
    6: {"red": 0.45, "green": 0.52, "blue": 0.60},
}
_FUNDO_FOLHA = {"red": 1.0, "green": 1.0, "blue": 1.0}
_FUNDO_FOLHA_ZEBRA = {"red": 0.96, "green": 0.97, "blue": 0.98}
_TEXTO_ESCURO_FUNDO = COR_BRANCO

_DIAS_PT = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")


def _fmt_horas(valor: float) -> str:
    n = round(float(valor or 0), 2)
    if n == 0:
        return "0 h"
    if n == int(n):
        return f"{int(n)} h"
    return f"{n:.2f}".replace(".", ",") + " h"


def _fmt_data(dt: datetime | date | None) -> str:
    if dt is None:
        return ""
    dia = _DIAS_PT[dt.weekday()]
    return f"{dia} {dt.strftime('%d/%m/%y')}"


def _fmt_num(valor: float) -> str:
    n = round(float(valor or 0), 2)
    if n == int(n):
        return str(int(n))
    return f"{n:.2f}".replace(".", ",")


def _indentar(nome: str, nivel: int) -> str:
    # Espacos tipograficos leves; Google Slides colapsa pouco em celulas.
    prefixo = "    " * max(0, nivel - 1)
    return f"{prefixo}{nome}"


def _estilo_linha(
    linha: LinhaCronogramaResumo, indice_folha: int
) -> tuple[dict[str, float], bool, dict[str, float]]:
    """Retorna (fundo, negrito, cor_texto)."""
    if linha.tem_filhos:
        fundo = _FUNDOS_NIVEL.get(min(linha.nivel, 6), _FUNDOS_NIVEL[6])
        # Niveis mais escuros usam texto branco
        cor_texto = _TEXTO_ESCURO_FUNDO if linha.nivel >= 5 else COR_TEXTO
        return fundo, True, cor_texto
    fundo = _FUNDO_FOLHA_ZEBRA if indice_folha % 2 else _FUNDO_FOLHA
    return fundo, False, COR_TEXTO


def _page_size(slides, presentation_id: str) -> tuple[float, float]:
    apresentacao = (
        slides.presentations()
        .get(presentationId=presentation_id, fields="pageSize")
        .execute()
    )
    ps = apresentacao.get("pageSize", {})
    largura = ps.get("width", {}).get("magnitude", 9144000) / 914400
    altura = ps.get("height", {}).get("magnitude", 5143500) / 914400
    return largura, altura


def _texto_elemento(elemento: dict) -> str:
    shape = elemento.get("shape")
    if not shape:
        return ""
    partes = [
        b.get("textRun", {}).get("content", "")
        for b in shape.get("text", {}).get("textElements", [])
    ]
    return "".join(partes)


def _fundo_polegadas(elemento: dict) -> float:
    transform = elemento.get("transform", {})
    tamanho = elemento.get("size", {})
    ty = transform.get("translateY", 0)
    altura = tamanho.get("height", {}).get("magnitude", 0)
    sy = transform.get("scaleY", 1) or 1
    return (ty + altura * sy) / _POL


def _analisar_slides(
    slides, presentation_id: str, slide_ids: set[str]
) -> dict[str, dict]:
    apresentacao = (
        slides.presentations()
        .get(
            presentationId=presentation_id,
            fields=(
                "slides(objectId,pageElements(objectId,transform,size,"
                "shape(text(textElements(textRun(content))))))"
            ),
        )
        .execute()
    )
    mapa: dict[str, dict] = {}
    for slide in apresentacao.get("slides", []):
        if slide["objectId"] not in slide_ids:
            continue
        remover: list[str] = []
        fundos_titulo: list[float] = []
        for el in slide.get("pageElements", []):
            if "elementGroup" in el:
                remover.append(el["objectId"])
                continue
            eh_titulo = _TITULO in _texto_elemento(el).strip().lower()
            if eh_titulo:
                fundos_titulo.append(_fundo_polegadas(el))
            else:
                remover.append(el["objectId"])
        y_topo = (
            max(fundos_titulo) + _MARGEM_APOS_TITULO
            if fundos_titulo
            else _Y_TOPO_PADRAO
        )
        mapa[slide["objectId"]] = {"remover": remover, "y_topo": max(y_topo, 1.2)}
    return mapa


def _limpar_elementos(
    slides, presentation_id: str, slide_ids: set[str], analise: dict[str, dict]
) -> None:
    apresentacao = (
        slides.presentations()
        .get(
            presentationId=presentation_id,
            fields="slides(objectId,pageElements(objectId))",
        )
        .execute()
    )
    existentes: set[str] = set()
    for slide in apresentacao.get("slides", []):
        if slide["objectId"] not in slide_ids:
            continue
        for el in slide.get("pageElements", []):
            existentes.add(el["objectId"])

    vistos: set[str] = set()
    requisicoes: list[dict] = []
    for info in analise.values():
        for oid in info["remover"]:
            if oid in existentes and oid not in vistos:
                vistos.add(oid)
                requisicoes.append({"deleteObject": {"objectId": oid}})
    _executar(slides, presentation_id, requisicoes)


def _executar(slides, presentation_id: str, requests: list[dict]) -> None:
    if not requests:
        return
    # Slides API aceita lotes; fatia para evitar payload grande.
    for i in range(0, len(requests), 400):
        slides.presentations().batchUpdate(
            presentationId=presentation_id,
            body={"requests": requests[i : i + 400]},
        ).execute()


def _lotes(linhas: list[LinhaCronogramaResumo]) -> list[list[LinhaCronogramaResumo]]:
    if not linhas:
        return []
    return [
        linhas[i : i + _MAX_LINHAS_POR_SLIDE]
        for i in range(0, len(linhas), _MAX_LINHAS_POR_SLIDE)
    ]


def renderizar_cronograma(
    slides,
    presentation_id: str,
    slide_ids: list[str],
    cronograma: CronogramaResumido,
) -> list[str]:
    """Preenche slides do cronograma. Retorna ids nao usados (para remocao)."""
    if not slide_ids:
        return []

    largura_slide, altura_slide = _page_size(slides, presentation_id)
    lotes = _lotes(cronograma.linhas)
    if not lotes:
        return list(slide_ids)

    usados = slide_ids[: len(lotes)]
    sobra = slide_ids[len(lotes) :]

    analise = _analisar_slides(slides, presentation_id, set(usados))
    _limpar_elementos(slides, presentation_id, set(usados), analise)

    plantas: list[PlantaTabela] = []
    for indice, (slide_id, lote) in enumerate(zip(usados, lotes)):
        info = analise.get(slide_id, {"remover": [], "y_topo": _Y_TOPO_PADRAO})
        y = info["y_topo"]
        largura_util = largura_slide - 2 * _MARGEM

        # Cabecalho so no primeiro slide do cronograma.
        if indice == 0:
            cab = cronograma.cabecalho
            planta_info = PlantaTabela(
                table_object_id=f"tbl_crono_info_{slide_id[-8:]}",
                slide_object_id=slide_id,
                cabecalhos=["Objetivo", "Previsto", "Realizado", "Saldo", "Início", "Término"],
                linhas=[
                    [
                        cab.ds_objetivo or "-",
                        _fmt_num(cab.qt_horas_prevista),
                        _fmt_num(cab.qt_horas_realizado),
                        _fmt_num(cab.qt_saldo),
                        _fmt_data(cab.dt_inicio),
                        _fmt_data(cab.dt_fim_real or cab.dt_fim_previsto),
                    ]
                ],
                larguras_polegadas=[3.4, 0.9, 1.0, 0.9, 1.3, 1.3],
                cor_status=COR_CABECALHO,
                layout=LayoutTabela(
                    x_polegadas=_MARGEM,
                    y_polegadas=y,
                    largura_polegadas=largura_util,
                    altura_slide_polegadas=altura_slide,
                ),
                tamanho_fonte_pt=7.0,
            )
            plantas.append(planta_info)
            y += 0.28 + 0.26 + _GAP

        linhas_txt: list[list[str]] = []
        fundos: list[dict[str, float] | None] = []
        negritos: list[bool] = []
        cores_txt: list[dict[str, float] | None] = []
        folha_idx = 0
        for linha in lote:
            linhas_txt.append(
                [
                    _indentar(linha.nome, linha.nivel),
                    _fmt_horas(linha.qt_hora_prev),
                    _fmt_data(linha.dt_inicio),
                    _fmt_data(linha.dt_fim),
                ]
            )
            if not linha.tem_filhos:
                folha_idx += 1
            fundo, negrito, cor = _estilo_linha(linha, folha_idx)
            fundos.append(fundo)
            negritos.append(negrito)
            cores_txt.append(cor)

        plantas.append(
            PlantaTabela(
                table_object_id=f"tbl_crono_{slide_id[-8:]}_{indice}",
                slide_object_id=slide_id,
                cabecalhos=["Nome", "Trabalho", "Início", "Término"],
                linhas=linhas_txt,
                larguras_polegadas=[5.6, 1.1, 1.4, 1.4],
                cor_status=COR_CABECALHO,
                layout=LayoutTabela(
                    x_polegadas=_MARGEM,
                    y_polegadas=y,
                    largura_polegadas=largura_util,
                    altura_slide_polegadas=altura_slide,
                    margem_inferior_polegadas=0.30,
                ),
                fundos_linha=fundos,
                negrito_linha=negritos,
                cor_texto_linha=cores_txt,
                tamanho_fonte_pt=7.0,
            )
        )

    executar_plantas(slides, presentation_id, plantas)

    return list(sobra)
