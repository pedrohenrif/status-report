"""Renderizacao do slide de Acoes Semanais."""
from __future__ import annotations

import re

from status_report.dominio.modelos import AcoesSemanais, ItemAcaoSemanal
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

_CABECALHOS = ["Descrição", "Responsável", "Status", "Desfecho"]
_LARGURAS = [4.40, 1.30, 1.30, 2.00]
_LIMITE_TEXTO = 120


def substituicoes_acoes_semanais(dados: AcoesSemanais) -> dict[str, str]:
    data_fmt = (
        dados.data_aba.strftime("%d/%m/%Y") if dados.data_aba else dados.nome_aba
    )
    return {
        "{{QTD_ACOES}}": str(dados.total_itens),
        "{{ACOES_ABA}}": dados.nome_aba,
        "{{ACOES_DATA}}": data_fmt,
        "{{ACOES_CLIENTE}}": dados.cliente_projeto,
    }


def renderizar_tabela_acoes_semanais(
    slides,
    presentation_id: str,
    dados: AcoesSemanais,
    slide_id: str,
) -> None:
    slides_info = _obter_estrutura_slides(slides, presentation_id)
    por_id = {info["objectId"]: info for info in slides_info}
    if slide_id not in por_id:
        raise KeyError(f"Slide de Acoes Semanais '{slide_id}' nao encontrado.")
    info = por_id[slide_id]

    planta = PlantaTabela(
        table_object_id="tbl_acoes_semanais",
        slide_object_id=info["objectId"],
        cabecalhos=_CABECALHOS,
        linhas=[_linha_de_item(i) for i in dados.itens],
        larguras_polegadas=_LARGURAS,
        cor_status=COR_CABECALHO,
        layout=info["layout"],
        imagens_para_remover=info["elementos_removiveis"],
        cor_texto_linha=[COR_TEXTO for _ in dados.itens],
        tamanho_fonte_pt=8.0,
    )

    executar_plantas(slides, presentation_id, [planta])


def _linha_de_item(item: ItemAcaoSemanal) -> list[str]:
    return [
        _limpar(item.descricao),
        item.responsavel,
        item.status,
        _limpar(item.desfecho),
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
