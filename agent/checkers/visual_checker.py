"""
UX-UI Visual — Criterios 24-25 (general) + 28-30 (Mobile) + 31-33 (PC)
Dos llamadas a Claude Vision: una por screenshot desktop, una por screenshot mobile.
"""
import base64
import json
import anthropic
from agent.models import CriterionResult, STATUS_BIEN, STATUS_OPTIMIZAR, STATUS_MAL, STATUS_NO_VERIFICABLE

STATUS_MAP = {
    "BIEN": STATUS_BIEN,
    "OPTIMIZAR": STATUS_OPTIMIZAR,
    "MAL": STATUS_MAL,
    "NO_VERIFICABLE": STATUS_NO_VERIFICABLE,
}

def _b64(data: bytes) -> str:
    return base64.standard_b64encode(data).decode("utf-8")

def _parse(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:-1]) if lines[-1].strip() == "```" else "\n".join(lines[1:])
    return json.loads(raw)

def _make_result(cid: int, name: str, data: dict, key: str) -> CriterionResult:
    item = data.get(key, {})
    raw_status = item.get("status", "NO_VERIFICABLE").upper()
    return CriterionResult(
        criterion_id=cid,
        criterion_name=name,
        status=STATUS_MAP.get(raw_status, STATUS_NO_VERIFICABLE),
        observation=item.get("observation", "Sin observación."),
    )


DESKTOP_PROMPT = """Analiza este screenshot de la versión ESCRITORIO (1440px) de una landing page y evalúa los siguientes criterios.

Responde ÚNICAMENTE con este JSON exacto (sin markdown):
{
  "24": {"status": "BIEN|OPTIMIZAR|MAL|NO_VERIFICABLE", "observation": "máx 200 chars"},
  "31": {"status": "BIEN|OPTIMIZAR|MAL|NO_VERIFICABLE", "observation": "máx 200 chars"},
  "32": {"status": "BIEN|OPTIMIZAR|MAL|NO_VERIFICABLE", "observation": "máx 200 chars"},
  "33": {"status": "BIEN|OPTIMIZAR|MAL|NO_VERIFICABLE", "observation": "máx 200 chars"}
}

CRITERIOS:

24. VERSIÓN PC SIN PROBLEMAS DE VISUALIZACIÓN:
- BIEN: Layout correcto, sin elementos rotos, superpuestos o cortados
- OPTIMIZAR: Algún problema menor que no afecta la lectura
- MAL: Elementos rotos, superpuestos o ilegibles en escritorio

31. IMÁGENES NO SE SUPERPONEN CON TEXTO (PC):
- BIEN: Todo el texto es legible, buen contraste sobre imágenes
- OPTIMIZAR: Algún problema menor de contraste o superposición
- MAL: Texto ilegible por superposición con imágenes

32. BOTONES UBICADOS CORRECTAMENTE (PC):
- BIEN: CTAs visibles, bien posicionados, buen contraste
- OPTIMIZAR: Botones presentes pero poco visibles o mal posicionados
- MAL: Botones ausentes, cortados o inaccessibles

33. WEB OPTIMIZADA PARA CONVERSIÓN EN VISTA PC:
- BIEN: Formulario o CTA principal visible sin scroll, diseño enfocado en conversión
- OPTIMIZAR: CTA presente pero no prominente en la vista inicial
- MAL: No hay CTA visible o el diseño no invita a la conversión"""


MOBILE_PROMPT = """Analiza este screenshot de la versión MÓVIL (390px) de una landing page y evalúa los siguientes criterios.

Responde ÚNICAMENTE con este JSON exacto (sin markdown):
{
  "25": {"status": "BIEN|OPTIMIZAR|MAL|NO_VERIFICABLE", "observation": "máx 200 chars"},
  "28": {"status": "BIEN|OPTIMIZAR|MAL|NO_VERIFICABLE", "observation": "máx 200 chars"},
  "29": {"status": "BIEN|OPTIMIZAR|MAL|NO_VERIFICABLE", "observation": "máx 200 chars"},
  "30": {"status": "BIEN|OPTIMIZAR|MAL|NO_VERIFICABLE", "observation": "máx 200 chars"}
}

CRITERIOS:

25. VERSIÓN RESPONSIVE SIN PROBLEMAS DE VISUALIZACIÓN:
- BIEN: Diseño adaptado correctamente a móvil, sin desbordamientos ni elementos rotos
- OPTIMIZAR: Adaptación básica pero con mejoras necesarias
- MAL: Diseño de escritorio sin adaptar, elementos desbordados o ilegibles

28. IMÁGENES NO SE SUPERPONEN CON TEXTO EN MÓVIL:
- BIEN: Todo el texto es legible sobre imágenes en móvil
- OPTIMIZAR: Algún problema menor de contraste en móvil
- MAL: Texto ilegible por superposición con imágenes en móvil

29. BOTONES UBICADOS CORRECTAMENTE EN MÓVIL:
- BIEN: CTAs visibles, tamaño adecuado para toque, bien distribuidos
- OPTIMIZAR: Botones presentes pero pequeños o mal posicionados en móvil
- MAL: Botones ausentes, cortados o muy pequeños para interacción táctil

30. WEB OPTIMIZADA PARA CONVERSIÓN EN VISTA MÓVIL:
- BIEN: Formulario o CTA principal visible sin scroll excesivo, adaptado a móvil
- OPTIMIZAR: CTA presente pero requiere mucho scroll o no es prominente
- MAL: Sin CTA visible en móvil o diseño no enfocado en conversión"""


def _ask_claude(screenshot: bytes, prompt: str) -> dict:
    client = anthropic.Anthropic()
    message = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=1024,
        system="Eres un auditor experto en UX/UI de landing pages. Responde ÚNICAMENTE con JSON válido.",
        messages=[{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": _b64(screenshot)}},
                {"type": "text", "text": prompt},
            ],
        }],
    )
    return _parse(message.content[0].text)


def run_visual_checks(screenshot_desktop: bytes, screenshot_mobile: bytes) -> list[CriterionResult]:
    results = []

    # ── Desktop: criterios 24, 31, 32, 33 ─────────────────────────────────
    try:
        desktop_data = _ask_claude(screenshot_desktop, DESKTOP_PROMPT)
    except Exception as e:
        desktop_data = {}
        for cid in [24, 31, 32, 33]:
            results.append(CriterionResult(
                criterion_id=cid, criterion_name=f"Visual PC (criterio {cid})",
                status=STATUS_NO_VERIFICABLE, observation=f"Error al analizar screenshot PC: {e}",
            ))

    if desktop_data:
        results.append(_make_result(24, "Versión PC sin problemas de visualización", desktop_data, "24"))
        results.append(_make_result(31, "Imágenes no se superponen con texto (PC)", desktop_data, "31"))
        results.append(_make_result(32, "Botones ubicados correctamente (PC)", desktop_data, "32"))
        results.append(_make_result(33, "Web optimizada para conversión en vista PC", desktop_data, "33"))

    # ── Mobile: criterios 25, 28, 29, 30 ──────────────────────────────────
    try:
        mobile_data = _ask_claude(screenshot_mobile, MOBILE_PROMPT)
    except Exception as e:
        mobile_data = {}
        for cid in [25, 28, 29, 30]:
            results.append(CriterionResult(
                criterion_id=cid, criterion_name=f"Visual móvil (criterio {cid})",
                status=STATUS_NO_VERIFICABLE, observation=f"Error al analizar screenshot móvil: {e}",
            ))

    if mobile_data:
        results.append(_make_result(25, "Versión responsive sin problemas de visualización", mobile_data, "25"))
        results.append(_make_result(28, "Imágenes no se superponen con texto (móvil)", mobile_data, "28"))
        results.append(_make_result(29, "Botones ubicados correctamente (móvil)", mobile_data, "29"))
        results.append(_make_result(30, "Web optimizada para conversión en vista móvil", mobile_data, "30"))

    return results
