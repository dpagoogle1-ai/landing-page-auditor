"""
Criterios 20-21: Responsive de menú funcional en escritorio y móvil.
Usa BeautifulSoup para detectar estructura de navegación + Claude Vision
para confirmar visualmente si el menú se ve correctamente.
"""
import json
import base64
from pathlib import Path

import anthropic
from bs4 import BeautifulSoup

from agent.models import (
    CriterionResult,
    STATUS_BIEN,
    STATUS_OPTIMIZAR,
    STATUS_MAL,
    STATUS_NO_VERIFICABLE,
)

STATUS_MAP = {
    "BIEN": STATUS_BIEN,
    "OPTIMIZAR": STATUS_OPTIMIZAR,
    "MAL": STATUS_MAL,
    "NO_VERIFICABLE": STATUS_NO_VERIFICABLE,
}


def _has_nav_structure(html: str) -> bool:
    soup = BeautifulSoup(html, "html.parser")
    return bool(
        soup.find("nav")
        or soup.find(id=lambda x: x and "menu" in x.lower() if x else False)
        or soup.find(class_=lambda x: any("menu" in c.lower() or "nav" in c.lower() for c in x) if x else False)
    )


def _bytes_to_b64(data: bytes) -> str:
    return base64.standard_b64encode(data).decode("utf-8")


def _parse_response(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:-1]) if lines[-1].strip() == "```" else "\n".join(lines[1:])
    return json.loads(raw)


def _ask_claude_vision(screenshot: bytes, prompt: str) -> dict:
    client = anthropic.Anthropic()
    message = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=512,
        system=(
            "Eres un auditor experto en UX y diseño web responsive. "
            "Responde ÚNICAMENTE con JSON válido, sin markdown ni texto adicional."
        ),
        messages=[{
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": _bytes_to_b64(screenshot),
                    },
                },
                {"type": "text", "text": prompt},
            ],
        }],
    )
    return _parse_response(message.content[0].text)


DESKTOP_MENU_PROMPT = """Analiza el menú de navegación de esta landing page en vista escritorio (1440px).

Responde ÚNICAMENTE con este JSON:
{
  "status": "BIEN|OPTIMIZAR|MAL|NO_VERIFICABLE",
  "observation": "Descripción de lo que ves en el menú de escritorio (máx 200 caracteres)"
}

Evalúa:
- ¿El menú es visible y está bien posicionado (generalmente en el header)?
- ¿Los items del menú se leen correctamente sin recortes ni superposiciones?
- ¿El menú se ve profesional y funcional?

- BIEN: Menú visible, bien organizado, todos los items legibles
- OPTIMIZAR: Menú visible pero con algún problema menor (items cortados, poco contraste, etc.)
- MAL: Menú roto, superpuesto, ilegible o no visible
- NO_VERIFICABLE: No se puede identificar menú de navegación en la imagen"""


MOBILE_MENU_PROMPT = """Analiza el menú de navegación de esta landing page en vista móvil (390px).

Responde ÚNICAMENTE con este JSON:
{
  "status": "BIEN|OPTIMIZAR|MAL|NO_VERIFICABLE",
  "observation": "Descripción de lo que ves en el menú móvil (máx 200 caracteres)"
}

Evalúa:
- ¿Hay un menú hamburguesa (☰) u otro elemento de navegación móvil visible?
- ¿El menú ocupa correctamente el ancho de la pantalla sin desbordarse?
- ¿Los elementos del menú no se superponen entre sí?

- BIEN: Menú hamburguesa o nav móvil presente y bien implementado
- OPTIMIZAR: Menú presente pero con problemas menores de adaptación
- MAL: Menú del escritorio sin adaptar, roto o completamente ausente en móvil
- NO_VERIFICABLE: No se puede evaluar el menú en esta imagen"""


def check_menu_desktop(screenshot_desktop: bytes, html: str) -> CriterionResult:
    has_nav = _has_nav_structure(html)

    if not has_nav:
        return CriterionResult(
            criterion_id=20,
            criterion_name="Responsive: menú funcional escritorio",
            status=STATUS_OPTIMIZAR,
            observation="No se detectó estructura de navegación en el HTML. Puede ser una landing sin menú (válido para campañas).",
        )

    try:
        data = _ask_claude_vision(screenshot_desktop, DESKTOP_MENU_PROMPT)
        raw_status = data.get("status", "NO_VERIFICABLE").upper()
        status = STATUS_MAP.get(raw_status, STATUS_NO_VERIFICABLE)
        observation = data.get("observation", "Sin observación.")
    except Exception as e:
        status = STATUS_NO_VERIFICABLE
        observation = f"Error al analizar screenshot: {e}"

    return CriterionResult(
        criterion_id=20,
        criterion_name="Responsive: menú funcional escritorio",
        status=status,
        observation=observation,
    )


def check_menu_mobile(screenshot_mobile: bytes, html: str) -> CriterionResult:
    has_nav = _has_nav_structure(html)

    if not has_nav:
        return CriterionResult(
            criterion_id=21,
            criterion_name="Responsive: menú funcional móvil",
            status=STATUS_OPTIMIZAR,
            observation="No se detectó navegación en HTML. Landing sin menú — válido si es página de conversión pura.",
        )

    try:
        data = _ask_claude_vision(screenshot_mobile, MOBILE_MENU_PROMPT)
        raw_status = data.get("status", "NO_VERIFICABLE").upper()
        status = STATUS_MAP.get(raw_status, STATUS_NO_VERIFICABLE)
        observation = data.get("observation", "Sin observación.")
    except Exception as e:
        status = STATUS_NO_VERIFICABLE
        observation = f"Error al analizar screenshot: {e}"

    return CriterionResult(
        criterion_id=21,
        criterion_name="Responsive: menú funcional móvil",
        status=status,
        observation=observation,
    )


def run_responsive_checks(
    screenshot_desktop: bytes,
    screenshot_mobile: bytes,
    html: str,
) -> list[CriterionResult]:
    return [
        check_menu_desktop(screenshot_desktop, html),
        check_menu_mobile(screenshot_mobile, html),
    ]
