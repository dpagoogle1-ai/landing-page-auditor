"""
Estructura Landing — Criterios 6-18
Criterios 6 y 7 via HTML. Criterios 8-18 via Claude (una sola llamada).
"""
import json
from pathlib import Path
from urllib.parse import urlparse

import anthropic
from bs4 import BeautifulSoup

from agent.models import CriterionResult, STATUS_BIEN, STATUS_OPTIMIZAR, STATUS_MAL, STATUS_NO_VERIFICABLE

PROMPT_PATH = Path(__file__).parent.parent.parent / "prompts" / "content_analysis.txt"

STATUS_MAP = {
    "BIEN": STATUS_BIEN,
    "OPTIMIZAR": STATUS_OPTIMIZAR,
    "MAL": STATUS_MAL,
    "NO_VERIFICABLE": STATUS_NO_VERIFICABLE,
}

CLAUDE_CRITERIA = {
    8:  "La URL tiene banner/carrusel con imágenes y texto fuera de la imagen",
    9:  "La URL tiene secciones que describan el producto/servicio",
    10: "La URL tiene Sección Beneficios y/o diferenciales",
    11: "La URL tiene Sección Testimonios",
    12: "La URL tiene Sección datos de confianza",
    13: "La URL tiene Sección preguntas frecuentes (mínimo 5)",
    14: "La URL tiene Sección formulario",
    15: "La URL tiene botones de redireccionamiento a formularios (CTAs)",
    16: "La URL tiene buena ortografía en todos los textos",
    17: "La URL tiene sección de blog acorde al producto o servicio",
    18: "La comunicación de la URL está adaptada al objetivo (ventas, leads, informativa, etc.)",
}


def _extract_visible_text(html: str, max_chars: int = 15_000) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "head"]):
        tag.decompose()
    return soup.get_text(separator="\n", strip=True)[:max_chars]


def _word_count(html: str) -> int:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "head"]):
        tag.decompose()
    return len(soup.get_text(separator=" ", strip=True).split())


def _parse_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:-1]) if lines[-1].strip() == "```" else "\n".join(lines[1:])
    return json.loads(raw)


# ── Criterio 6: URL a ≤3 clics del home ──────────────────────────────────────

def check_url_accessibility(html: str, url: str) -> CriterionResult:
    soup = BeautifulSoup(html, "html.parser")
    domain = urlparse(url).netloc.replace("www.", "")
    path = urlparse(url).path

    # Buscar en nav principal y footer
    nav_elements = soup.find_all(["nav", "header"])
    footer = soup.find("footer")
    all_search = nav_elements + ([footer] if footer else [])

    for element in all_search:
        links = element.find_all("a", href=True) if element else []
        for link in links:
            href = link.get("href", "")
            if path in href or url in href:
                return CriterionResult(
                    criterion_id=6,
                    criterion_name="URL importante a ≤3 clics del home",
                    status=STATUS_BIEN,
                    observation="URL encontrada en menú de navegación principal o footer (accesible en 1-2 clics).",
                )

    # Buscar en cualquier link de la página
    all_links = soup.find_all("a", href=True)
    found = any(path in a.get("href", "") for a in all_links if path != "/")

    if found:
        return CriterionResult(
            criterion_id=6,
            criterion_name="URL importante a ≤3 clics del home",
            status=STATUS_OPTIMIZAR,
            observation="URL enlazada en la página pero no en la navegación principal. Verificar profundidad de clics.",
        )
    return CriterionResult(
        criterion_id=6,
        criterion_name="URL importante a ≤3 clics del home",
        status=STATUS_NO_VERIFICABLE,
        observation="No se pudo verificar automáticamente. Confirmar manualmente que la URL está a ≤3 clics del home.",
    )


# ── Criterio 7: Contenido robusto 600+ palabras ───────────────────────────────

def check_word_count(html: str) -> CriterionResult:
    count = _word_count(html)
    if count >= 600:
        return CriterionResult(
            criterion_id=7,
            criterion_name="Contenido robusto (mínimo 600 palabras)",
            status=STATUS_BIEN,
            observation=f"La página tiene {count} palabras de contenido visible.",
        )
    elif count >= 300:
        return CriterionResult(
            criterion_id=7,
            criterion_name="Contenido robusto (mínimo 600 palabras)",
            status=STATUS_OPTIMIZAR,
            observation=f"La página tiene {count} palabras. Se recomiendan mínimo 600 para SEO y relevancia.",
        )
    return CriterionResult(
        criterion_id=7,
        criterion_name="Contenido robusto (mínimo 600 palabras)",
        status=STATUS_MAL,
        observation=f"La página tiene solo {count} palabras. Necesita más contenido de texto (mínimo 600).",
    )


# ── Criterios 8-18: Claude ────────────────────────────────────────────────────

def run_claude_content_checks(html: str) -> list[CriterionResult]:
    visible_text = _extract_visible_text(html)
    prompt_template = (PROMPT_PATH).read_text(encoding="utf-8")
    prompt = prompt_template.replace("{{PAGE_TEXT}}", visible_text)

    client = anthropic.Anthropic()
    message = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=2048,
        system=(
            "Eres un auditor experto en landing pages para campañas de pauta digital. "
            "Responde ÚNICAMENTE con un JSON válido, sin texto adicional ni markdown."
        ),
        messages=[{"role": "user", "content": prompt}],
    )

    raw = message.content[0].text
    try:
        data = _parse_json(raw)
    except Exception as e:
        return [
            CriterionResult(
                criterion_id=cid, criterion_name=name,
                status=STATUS_NO_VERIFICABLE,
                observation=f"Error al parsear respuesta de Claude: {e}",
            )
            for cid, name in CLAUDE_CRITERIA.items()
        ]

    results = []
    for cid, name in CLAUDE_CRITERIA.items():
        item = data.get(str(cid), {})
        raw_status = item.get("status", "NO_VERIFICABLE").upper()
        status = STATUS_MAP.get(raw_status, STATUS_NO_VERIFICABLE)
        observation = item.get("observation", "Sin observación.")
        results.append(CriterionResult(criterion_id=cid, criterion_name=name, status=status, observation=observation))
    return results


# ── Entry point ───────────────────────────────────────────────────────────────

def run_content_checks(html: str, url: str = "") -> list[CriterionResult]:
    html_checks = [
        check_url_accessibility(html, url),
        check_word_count(html),
    ]
    claude_checks = run_claude_content_checks(html)
    return html_checks + claude_checks
