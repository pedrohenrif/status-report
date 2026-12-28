"""Renderizacao do slide de Gestao de Riscos."""
from __future__ import annotations

import re

from status_report.dominio.modelos import GestaoRiscos, ItemRisco
from status_report.infraestrutura.repositorio_slides_pf import (
    calcular_layout_tabela,
    ids_elementos_removiveis,
)
from status_report.infraestrutura.repositorio_tabela_slide import (
    COR_CABECALHO,
    COR_TEXTO,
    LayoutTabela,
    PlantaTabela,
    executar_plantas,
)

_CABECALHOS = [
    "Data",
    "Risco identificado",
    "Consequência/Prejuízo",
    "Criticidade",
    "Medida Preventiva",
    "Responsável",
]
_LARGURAS = [0.85, 2.20, 2.00, 0.95, 2.00, 1.00]
_LIMITE_TEXTO = 90
_COR_GRUPO = {"red": 0.90, "green": 0.93, "blue": 0.96}


def substituicoes_gestao_riscos(dados: GestaoRiscos) -> dict[str, str]:
    return {
        "{{QTD_RISCOS}}": str(dados.total_itens),
        "{{RISCOS_ABA}}": dados.nome_aba,
    }


def renderizar_tabela_gestao_riscos(
    slides,
    presentation_id: str,
    dados: GestaoRiscos,
    slide_id: str,
) -> None:
    slides_info = _obter_estrutura_slides(slides, presentation_id)
    por_id = {info["objectId"]: info for info in slides_info}
    if slide_id not in por_id:
        raise KeyError(f"Slide de Gestao de Riscos '{slide_id}' nao encontrado.")
    info = por_id[slide_id]

    linhas = [_linha_de_item(i) for i in dados.itens]
    negrito = [i.eh_grupo for i in dados.itens]
    fundos = [_COR_GRUPO if i.eh_grupo else None for i in dados.itens]

    planta = PlantaTabela(
        table_object_id="tbl_gestao_riscos",
        slide_object_id=info["objectId"],
        cabecalhos=_CABECALHOS,
        linhas=linhas,
        larguras_polegadas=_LARGURAS,
        cor_status=COR_CABECALHO,
        layout=info["layout"],
        imagens_para_remover=info["elementos_removiveis"],
        fundos_linha=fundos,
        negrito_linha=negrito,
        cor_texto_linha=[COR_TEXTO for _ in dados.itens],
        tamanho_fonte_pt=7.5,
    )

    executar_plantas(slides, presentation_id, [planta])


def _linha_de_item(item: ItemRisco) -> list[str]:
    if item.eh_grupo:
        return [item.risco, "", "", "", "", ""]
    return [
        item.data,
        _limpar(item.risco),
        _limpar(item.consequencia),
        item.criticidade,
        _limpar(item.medida),
        item.responsavel,
    ]


def _limpar(texto: str) -> str:
    normalizado = re.sub(r"\s+", " ", (texto or "").replace("\n", " ")).strip()
    if len(normalizado) > _LIMITE_TEXTO:
        return normalizado[: _LIMITE_TEXTO - 1].rstrip() + "…"
    return normalizado


def _obter_estrutura_slides(slides, presentation_id: str) -> list[dict]:
    apresentacao = (
        slides.presentations()
        .get(
            presentationId=presentation_id,
            fields=(
                "pageSize,"
                "slides(objectId,pageElements(objectId,transform,size,"
                "shape(text(textElements(textRun(content)))),table,image,line,elementGroup))"
            ),
        )
        .execute()
    )
    page_size = apresentacao.get("pageSize", {})
    largura_slide = page_size.get("width", {}).get("magnitude", 9144000) / 914400
    altura_slide = page_size.get("height", {}).get("magnitude", 5143500) / 914400

    estrutura: list[dict] = []
    for slide in apresentacao.get("slides", []):
        elementos = slide.get("pageElements", [])
        layout = LayoutTabela.from_dict(
            calcular_layout_tabela(largura_slide, altura_slide, elementos)
        )
        estrutura.append(
            {
                "objectId": slide["objectId"],
                "elementos_removiveis": ids_elementos_removiveis(elementos),
                "layout": layout,
            }
        )
    return estrutura


def _executar(slides, presentation_id: str, requests: list[dict]) -> None:
    if not requests:
        return
    (
        slides.presentations()
        .batchUpdate(presentationId=presentation_id, body={"requests": requests})
        .execute()
    )
