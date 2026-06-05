"""
SEO Técnico — Criterios 1-5
"""
import unicodedata
from urllib.parse import urlparse
from bs4 import BeautifulSoup
from agent.models import CriterionResult, STATUS_BIEN, STATUS_OPTIMIZAR, STATUS_MAL, STATUS_NO_VERIFICABLE


def _normalize(text: str) -> str:
    text = text.lower()
    text = unicodedata.normalize("NFD", text)
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def _keyword_in_text(keyword: str, text: str) -> bool:
    return _normalize(keyword) in _normalize(text)


# ── Criterio 1: Woorank ───────────────────────────────────────────────────────

def check_woorank(url: str) -> CriterionResult:
    return CriterionResult(
        criterion_id=1,
        criterion_name="Woorank puntaje (>70)",
        status=STATUS_NO_VERIFICABLE,
        observation=f"Revisar manualmente en woorank.com para: {url}. Debe superar 70 puntos.",
    )


# ── Criterio 2: URL con keyword ───────────────────────────────────────────────

def check_url_slug(url: str, keyword_primary: str) -> CriterionResult:
    if not keyword_primary.strip():
        parsed = urlparse(url)
        return CriterionResult(
            criterion_id=2,
            criterion_name="URL cuenta con keyword del servicio/producto",
            status=STATUS_NO_VERIFICABLE,
            observation=f"No se proporcionó keyword principal. Slug actual: '{parsed.path}'.",
        )
    parsed = urlparse(url)
    slug = parsed.path.lower().replace("-", " ").replace("/", " ")
    if _keyword_in_text(keyword_primary, slug):
        return CriterionResult(
            criterion_id=2,
            criterion_name="URL cuenta con keyword del servicio/producto",
            status=STATUS_BIEN,
            observation=f"El slug '{parsed.path}' contiene la keyword '{keyword_primary}'.",
        )
    return CriterionResult(
        criterion_id=2,
        criterion_name="URL cuenta con keyword del servicio/producto",
        status=STATUS_MAL,
        observation=f"El slug '{parsed.path}' NO contiene la keyword '{keyword_primary}'.",
    )


# ── Criterio 3: Encabezados H secuenciales ────────────────────────────────────

def check_h_sequential(html: str) -> CriterionResult:
    soup = BeautifulSoup(html, "html.parser")
    heading_tags = ["h1", "h2", "h3", "h4", "h5", "h6"]
    found_headings = []
    for tag in soup.find_all(heading_tags):
        found_headings.append(tag.name)

    if not found_headings:
        return CriterionResult(
            criterion_id=3,
            criterion_name="Encabezados H de manera secuencial (H1→H2→H3...)",
            status=STATUS_MAL,
            observation="No se encontraron encabezados H en la página.",
        )

    # Verificar que no haya saltos (ej: H1 directo a H3 sin H2)
    levels_found = sorted(set(int(h[1]) for h in found_headings))
    issues = []
    for i in range(len(levels_found) - 1):
        if levels_found[i + 1] - levels_found[i] > 1:
            issues.append(f"H{levels_found[i]} salta a H{levels_found[i+1]}")

    unique_levels = [f"H{l}" for l in levels_found]

    if issues:
        return CriterionResult(
            criterion_id=3,
            criterion_name="Encabezados H de manera secuencial (H1→H2→H3...)",
            status=STATUS_OPTIMIZAR,
            observation=f"Niveles encontrados: {', '.join(unique_levels)}. Saltos detectados: {', '.join(issues)}.",
        )
    return CriterionResult(
        criterion_id=3,
        criterion_name="Encabezados H de manera secuencial (H1→H2→H3...)",
        status=STATUS_BIEN,
        observation=f"Encabezados en secuencia correcta: {', '.join(unique_levels)}.",
    )


# ── Criterio 4: Solo un H1 ────────────────────────────────────────────────────

def check_single_h1(html: str) -> CriterionResult:
    soup = BeautifulSoup(html, "html.parser")
    h1_tags = soup.find_all("h1")
    if not h1_tags:
        return CriterionResult(
            criterion_id=4,
            criterion_name="Cuenta con solo un encabezado H1",
            status=STATUS_MAL,
            observation="No se encontró ningún H1 en la página.",
        )
    if len(h1_tags) == 1:
        return CriterionResult(
            criterion_id=4,
            criterion_name="Cuenta con solo un encabezado H1",
            status=STATUS_BIEN,
            observation=f"H1 único: '{h1_tags[0].get_text(strip=True)[:100]}'.",
        )
    texts = [t.get_text(strip=True)[:60] for t in h1_tags]
    return CriterionResult(
        criterion_id=4,
        criterion_name="Cuenta con solo un encabezado H1",
        status=STATUS_MAL,
        observation=f"Se encontraron {len(h1_tags)} H1. Solo debe haber uno. Textos: {texts}.",
    )


# ── Criterio 5: No texto en imagen ────────────────────────────────────────────

def check_no_text_in_images(html: str) -> CriterionResult:
    soup = BeautifulSoup(html, "html.parser")

    # Texto visible total de la página
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    visible_text = soup.get_text(separator=" ", strip=True)
    word_count = len(visible_text.split())

    # Imágenes sin alt text (posible texto embebido)
    images = soup.find_all("img")
    imgs_no_alt = [img for img in images if not img.get("alt", "").strip()]
    imgs_suspicious = [
        img for img in images
        if any(kw in (img.get("src", "") + img.get("class", [""])[0] if img.get("class") else "").lower()
               for kw in ["banner", "hero", "header", "slide", "text"])
    ]

    if word_count < 100 and len(images) > 3:
        return CriterionResult(
            criterion_id=5,
            criterion_name="El sitio no tiene contenido (texto) en imagen",
            status=STATUS_MAL,
            observation=f"Muy poco texto visible ({word_count} palabras) con {len(images)} imágenes. Posible texto embebido en imágenes.",
        )
    if imgs_no_alt:
        return CriterionResult(
            criterion_id=5,
            criterion_name="El sitio no tiene contenido (texto) en imagen",
            status=STATUS_OPTIMIZAR,
            observation=f"{len(imgs_no_alt)} imagen(es) sin alt text. Verificar visualmente que no tengan texto embebido.",
        )
    return CriterionResult(
        criterion_id=5,
        criterion_name="El sitio no tiene contenido (texto) en imagen",
        status=STATUS_BIEN,
        observation=f"Texto visible suficiente ({word_count} palabras). Imágenes con alt text presente.",
    )


# ── Entry point ───────────────────────────────────────────────────────────────

def run_seo_checks(url: str, html: str, keyword_primary: str, keywords_secondary: list[str]) -> list[CriterionResult]:
    return [
        check_woorank(url),
        check_url_slug(url, keyword_primary),
        check_h_sequential(html),
        check_single_h1(html),
        check_no_text_in_images(html),
    ]
