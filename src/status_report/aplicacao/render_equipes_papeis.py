"""Renderizacao do(s) slide(s) de Equipes e Papeis (max. 2)."""
from __future__ import annotations

import re

from status_report.dominio.modelos import EquipesPapeis, ItemEquipePapel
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

_CABECALHOS = ["Papel / Processo", "Dono do Processo", "Key User"]
_LARGURAS = [3.60, 2.70, 2.70]
_LIMITE_TEXTO = 90
_MAX_LINHAS_POR_SLIDE = 21
_MAX_SLIDES = 2


def substituicoes_equipes_papeis(dados: EquipesPapeis) -> dict[str, str]:
    data_fmt = (
        dados.data_referencia.strftime("%d/%m/%Y")
        if dados.data_referencia
        else dados.nome_aba
    )
    return {
        "{{QTD_EQUIPES}}": str(dados.total_itens),
        "{{EQUIPES_DATA}}": data_fmt,
        "{{EQUIPES_ABA}}": dados.nome_aba,
    }


def renderizar_tabelas_equipes_papeis(
    slides,
    presentation_id: str,
    dados: EquipesPapeis,
    slide_ids: list[str],
) -> list[str]:
    """Preenche ate 2 slides; retorna ids sobrando para remocao."""
    slides_info = _obter_estrutura_slides(slides, presentation_id)
    por_id = {info["objectId"]: info for info in slides_info}

    lotes = _particionar(dados.itens)
    usados: list[str] = []
    for slide_id, lote in zip(slide_ids, lotes):
        if slide_id not in por_id:
            raise KeyError(f"Slide de Equipes e Papeis '{slide_id}' nao encontrado.")
        info = por_id[slide_id]
        planta = PlantaTabela(
            table_object_id=f"tbl_equipes_{slide_id[-8:]}",
            slide_object_id=info["objectId"],
            cabecalhos=_CABECALHOS,
            linhas=[_linha_de_item(i) for i in lote],
            larguras_polegadas=_LARGURAS,
            cor_status=COR_CABECALHO,
            layout=info["layout"],
            imagens_para_remover=info["elementos_removiveis"],
            cor_texto_linha=[COR_TEXTO for _ in lote],
            tamanho_fonte_pt=8.0,
        )
        executar_plantas(slides, presentation_id, [planta])
        usados.append(slide_id)

    return [sid for sid in slide_ids if sid not in usados]


def _particionar(itens: list[ItemEquipePapel]) -> list[list[ItemEquipePapel]]:
    if not itens:
        return [[]]
    lotes: list[list[ItemEquipePapel]] = []
    for i in range(0, len(itens), _MAX_LINHAS_POR_SLIDE):
        lotes.append(itens[i : i + _MAX_LINHAS_POR_SLIDE])
        if len(lotes) >= _MAX_SLIDES:
            break
    return lotes


def _linha_de_item(item: ItemEquipePapel) -> list[str]:
    return [
        _limpar(item.papel),
        _limpar(item.dono),
        _limpar(item.key_user),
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
