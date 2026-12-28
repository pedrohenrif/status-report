"""Cria o slide-modelo de Alvos no template do Status Report.

Como o template original e .pptx, o script:
1. Converte para Google Slides (copia),
2. Duplica um slide-modelo existente (PF),
3. Limpa o conteudo e coloca titulo + marcadores de Alvos,
4. Imprime o novo ID para atualizar GOOGLE_TEMPLATE_PRESENTATION_ID.
"""
from __future__ import annotations

import os
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from status_report.configuracao import carregar_configuracoes
from status_report.infraestrutura.autenticacao_google import construir_servicos_google
from status_report.infraestrutura.repositorio_drive import copiar_apresentacao
from status_report.infraestrutura.repositorio_slides_modelo import (
    duplicar_slide,
    indice_do_slide,
    mapear_slides_modelo,
    mover_slides,
)

_POL = 914400
_MARCADOR = "MODELO_ALVOS"


def _meta(drive, file_id: str) -> dict:
    return (
        drive.files()
        .get(fileId=file_id, fields="id,name,mimeType", supportsAllDrives=True)
        .execute()
    )


def _elementos_do_slide(slides, presentation_id: str, slide_id: str) -> list[dict]:
    apresentacao = (
        slides.presentations()
        .get(
            presentationId=presentation_id,
            fields="slides(objectId,pageElements(objectId))",
        )
        .execute()
    )
    for slide in apresentacao.get("slides", []):
        if slide["objectId"] == slide_id:
            return slide.get("pageElements", [])
    return []


def _preparar_conteudo_alvos(slides, presentation_id: str, slide_id: str) -> None:
    """Remove elementos da copia e cria titulo + subtitulo + marcador."""
    elementos = _elementos_do_slide(slides, presentation_id, slide_id)
    requests: list[dict] = [
        {"deleteObject": {"objectId": el["objectId"]}} for el in elementos
    ]

    titulo_id = f"txt_alvos_titulo_{uuid.uuid4().hex[:8]}"
    sub_id = f"txt_alvos_sub_{uuid.uuid4().hex[:8]}"
    marcador_id = f"txt_alvos_marc_{uuid.uuid4().hex[:8]}"

    requests.extend(
        [
            {
                "createShape": {
                    "objectId": titulo_id,
                    "shapeType": "TEXT_BOX",
                    "elementProperties": {
                        "pageObjectId": slide_id,
                        "size": {
                            "width": {"magnitude": 8.5 * _POL, "unit": "EMU"},
                            "height": {"magnitude": 0.55 * _POL, "unit": "EMU"},
                        },
                        "transform": {
                            "scaleX": 1,
                            "scaleY": 1,
                            "translateX": 0.5 * _POL,
                            "translateY": 0.35 * _POL,
                            "unit": "EMU",
                        },
                    },
                }
            },
            {"insertText": {"objectId": titulo_id, "text": "Alvos ({{QTD_ALVOS}})"}},
            {
                "updateTextStyle": {
                    "objectId": titulo_id,
                    "style": {
                        "fontFamily": "Arial",
                        "fontSize": {"magnitude": 22, "unit": "PT"},
                        "bold": True,
                        "foregroundColor": {
                            "opaqueColor": {
                                "rgbColor": {"red": 0.07, "green": 0.33, "blue": 0.61}
                            }
                        },
                    },
                    "textRange": {"type": "ALL"},
                    "fields": "fontFamily,fontSize,bold,foregroundColor",
                }
            },
            {
                "createShape": {
                    "objectId": sub_id,
                    "shapeType": "TEXT_BOX",
                    "elementProperties": {
                        "pageObjectId": slide_id,
                        "size": {
                            "width": {"magnitude": 8.5 * _POL, "unit": "EMU"},
                            "height": {"magnitude": 0.40 * _POL, "unit": "EMU"},
                        },
                        "transform": {
                            "scaleX": 1,
                            "scaleY": 1,
                            "translateX": 0.5 * _POL,
                            "translateY": 0.95 * _POL,
                            "unit": "EMU",
                        },
                    },
                }
            },
            {
                "insertText": {
                    "objectId": sub_id,
                    "text": "Período: {{ALVOS_DT_INICIO}} → {{ALVOS_DT_FINAL}}",
                }
            },
            {
                "updateTextStyle": {
                    "objectId": sub_id,
                    "style": {
                        "fontFamily": "Arial",
                        "fontSize": {"magnitude": 12, "unit": "PT"},
                        "foregroundColor": {
                            "opaqueColor": {
                                "rgbColor": {"red": 0.42, "green": 0.48, "blue": 0.55}
                            }
                        },
                    },
                    "textRange": {"type": "ALL"},
                    "fields": "fontFamily,fontSize,foregroundColor",
                }
            },
            {
                "createShape": {
                    "objectId": marcador_id,
                    "shapeType": "TEXT_BOX",
                    "elementProperties": {
                        "pageObjectId": slide_id,
                        "size": {
                            "width": {"magnitude": 2.2 * _POL, "unit": "EMU"},
                            "height": {"magnitude": 0.28 * _POL, "unit": "EMU"},
                        },
                        "transform": {
                            "scaleX": 1,
                            "scaleY": 1,
                            "translateX": 7.5 * _POL,
                            "translateY": 0.20 * _POL,
                            "unit": "EMU",
                        },
                    },
                }
            },
            {
                "insertText": {
                    "objectId": marcador_id,
                    "text": f"{{{{{_MARCADOR}}}}}",
                }
            },
            {
                "updateTextStyle": {
                    "objectId": marcador_id,
                    "style": {
                        "fontFamily": "Arial",
                        "fontSize": {"magnitude": 8, "unit": "PT"},
                        "foregroundColor": {
                            "opaqueColor": {
                                "rgbColor": {"red": 0.75, "green": 0.78, "blue": 0.82}
                            }
                        },
                    },
                    "textRange": {"type": "ALL"},
                    "fields": "fontFamily,fontSize,foregroundColor",
                }
            },
        ]
    )

    slides.presentations().batchUpdate(
        presentationId=presentation_id, body={"requests": requests}
    ).execute()


def main() -> None:
    # Permite reusar uma copia ja convertida: python preparar_slide_alvos.py <id>
    id_existente = sys.argv[1].strip() if len(sys.argv) > 1 else ""

    config = carregar_configuracoes()
    servicos = construir_servicos_google(config)
    template_id = config.id_apresentacao_modelo
    meta = _meta(servicos.drive, template_id)
    print(f"Template original: {meta.get('name')} ({meta.get('mimeType')})")
    print(f"ID .env: {template_id}")

    if id_existente:
        alvo_id = id_existente
        print(f"Reusando apresentacao: {alvo_id}")
    elif meta.get("mimeType") == "application/vnd.google-apps.presentation":
        alvo_id = template_id
        print("Template ja e Google Slides nativo — editando direto.")
    else:
        print("Convertendo .pptx para Google Slides...")
        alvo_id = copiar_apresentacao(
            servicos.drive,
            template_id,
            f"{meta.get('name', 'Status Report')} — Template (com Alvos)",
            id_pasta_destino=config.id_pasta_saida or None,
        )
        print(f"Nova apresentacao: {alvo_id}")

    modelos = mapear_slides_modelo(servicos.slides, alvo_id)
    if _MARCADOR in modelos:
        print(f"Slide {{{{{_MARCADOR}}}}} ja existe ({modelos[_MARCADOR]}).")
        print(f"URL: https://docs.google.com/presentation/d/{alvo_id}/edit")
        if alvo_id != template_id:
            print(f"\nAtualize o .env:\nGOOGLE_TEMPLATE_PRESENTATION_ID={alvo_id}")
        return

    base = (
        modelos.get("MODELO_PF_EM_ANDAMENTO")
        or modelos.get("MODELO_PF_CONCLUIDOS")
        or modelos.get("MODELO_CRONOGRAMA")
        or modelos.get("MODELO_CONTROLE_HORAS")
    )
    if not base:
        raise SystemExit("Nenhum slide-modelo base encontrado para duplicar.")

    print(f"Duplicando slide base {base}...")
    novo = duplicar_slide(servicos.slides, alvo_id, base)
    idx = indice_do_slide(servicos.slides, alvo_id, base)
    mover_slides(servicos.slides, alvo_id, [novo], idx + 1)
    print(f"Novo slide: {novo} (apos indice {idx})")

    print("Preparando conteudo de Alvos...")
    _preparar_conteudo_alvos(servicos.slides, alvo_id, novo)

    modelos2 = mapear_slides_modelo(servicos.slides, alvo_id)
    if _MARCADOR not in modelos2:
        raise SystemExit("Falha: MODELO_ALVOS nao detectado apos criar o slide.")

    print(f"OK — {{{{{_MARCADOR}}}}} -> {modelos2[_MARCADOR]}")
    print(f"URL: https://docs.google.com/presentation/d/{alvo_id}/edit")
    if alvo_id != template_id:
        print()
        print("Atualize o .env:")
        print(f"GOOGLE_TEMPLATE_PRESENTATION_ID={alvo_id}")


if __name__ == "__main__":
    main()
