"""Cria o slide-modelo de Equipes e Papeis no template do Status Report."""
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
_MARCADOR = "MODELO_EQUIPES_PAPEIS"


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


def _preparar_conteudo(slides, presentation_id: str, slide_id: str) -> None:
    elementos = _elementos_do_slide(slides, presentation_id, slide_id)
    requests: list[dict] = [
        {"deleteObject": {"objectId": el["objectId"]}} for el in elementos
    ]
    titulo_id = f"txt_eq_titulo_{uuid.uuid4().hex[:8]}"
    sub_id = f"txt_eq_sub_{uuid.uuid4().hex[:8]}"
    marcador_id = f"txt_eq_marc_{uuid.uuid4().hex[:8]}"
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
            {
                "insertText": {
                    "objectId": titulo_id,
                    "text": "Equipes e papéis ({{QTD_EQUIPES}})",
                }
            },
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
                    "text": "Referência: {{EQUIPES_DATA}}",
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
                            "width": {"magnitude": 3.0 * _POL, "unit": "EMU"},
                            "height": {"magnitude": 0.28 * _POL, "unit": "EMU"},
                        },
                        "transform": {
                            "scaleX": 1,
                            "scaleY": 1,
                            "translateX": 6.8 * _POL,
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
    id_existente = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    config = carregar_configuracoes()
    servicos = construir_servicos_google(config)
    template_id = config.id_apresentacao_modelo
    meta = _meta(servicos.drive, template_id)
    print(f"Template: {meta.get('name')} ({meta.get('mimeType')})")

    if id_existente:
        alvo_id = id_existente
    elif meta.get("mimeType") == "application/vnd.google-apps.presentation":
        alvo_id = template_id
        print("Editando template Google Slides direto.")
    else:
        alvo_id = copiar_apresentacao(
            servicos.drive,
            template_id,
            f"{meta.get('name', 'Status Report')} — Template (com Equipes)",
            id_pasta_destino=config.id_pasta_saida or None,
        )
        print(f"Nova apresentacao: {alvo_id}")

    modelos = mapear_slides_modelo(servicos.slides, alvo_id)
    if _MARCADOR in modelos:
        print(f"Slide {{{{{_MARCADOR}}}}} ja existe ({modelos[_MARCADOR]}).")
        print(f"URL: https://docs.google.com/presentation/d/{alvo_id}/edit")
        return

    base = (
        modelos.get("MODELO_ACOES_SEMANAIS")
        or modelos.get("MODELO_GESTAO_RISCOS")
        or modelos.get("MODELO_ALVOS")
        or modelos.get("MODELO_PF_EM_ANDAMENTO")
    )
    if not base:
        raise SystemExit("Nenhum slide-modelo base para duplicar.")

    novo = duplicar_slide(servicos.slides, alvo_id, base)
    idx = indice_do_slide(servicos.slides, alvo_id, base)
    mover_slides(servicos.slides, alvo_id, [novo], idx + 1)
    _preparar_conteudo(servicos.slides, alvo_id, novo)

    modelos2 = mapear_slides_modelo(servicos.slides, alvo_id)
    if _MARCADOR not in modelos2:
        raise SystemExit("Falha: MODELO_EQUIPES_PAPEIS nao detectado.")

    print(f"OK — {{{{{_MARCADOR}}}}} -> {modelos2[_MARCADOR]}")
    print(f"URL: https://docs.google.com/presentation/d/{alvo_id}/edit")
    if alvo_id != template_id:
        print(f"\nAtualize o .env:\nGOOGLE_TEMPLATE_PRESENTATION_ID={alvo_id}")


if __name__ == "__main__":
    main()
