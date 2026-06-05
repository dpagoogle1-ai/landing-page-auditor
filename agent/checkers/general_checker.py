"""
Modo "Información General" — 15 criterios detectados via scraping HTML.
No requiere keywords.

Categorías:
  Analytics     (1-2):  GA4, GTM
  Redes Sociales(3-7):  Botones generales, Instagram, Facebook, LinkedIn, Otra
  Footer        (8-12): Enlaces, correo, teléfono, privacidad, ubicación
  Generales     (13-15): WhatsApp móvil, WhatsApp escritorio, ChatBot
"""
import re
from bs4 import BeautifulSoup

from agent.models import (
    CriterionResult,
    STATUS_BIEN,
    STATUS_OPTIMIZAR,
    STATUS_MAL,
    STATUS_NO_VERIFICABLE,
)

# ── Helpers ───────────────────────────────────────────────────────────────────

def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def _find_footer(soup: BeautifulSoup):
    footer = soup.find("footer")
    if not footer:
        # Fallback: div con id/class que contenga "footer"
        footer = soup.find(
            lambda tag: tag.name in ["div", "section"]
            and any("footer" in (tag.get("id", "") + " ".join(tag.get("class", []))).lower()
                    for _ in [1])
        )
    return footer


def _links_in(element) -> list[str]:
    if not element:
        return []
    return [a.get("href", "").lower() for a in element.find_all("a", href=True)]


def _text_in(element) -> str:
    if not element:
        return ""
    return element.get_text(separator=" ", strip=True).lower()


# ── Analytics ─────────────────────────────────────────────────────────────────

def check_ga4(html: str) -> CriterionResult:
    patterns = [
        r"G-[A-Z0-9]{6,}",          # measurement ID
        r"gtag\(",                    # gtag function
        r"googletagmanager\.com/gtag",
        r"google-analytics\.com/g/collect",
    ]
    found = any(re.search(p, html, re.IGNORECASE) for p in patterns)
    ids = re.findall(r"G-[A-Z0-9]{6,}", html)

    if found:
        detail = f"ID detectado: {ids[0]}" if ids else "Script gtag detectado."
        return CriterionResult(
            criterion_id=1,
            criterion_name="Cuenta con GA4 (Google Analytics 4)",
            status=STATUS_BIEN,
            observation=f"GA4 presente. {detail}",
        )
    return CriterionResult(
        criterion_id=1,
        criterion_name="Cuenta con GA4 (Google Analytics 4)",
        status=STATUS_MAL,
        observation="No se detectó GA4 en el HTML. Verificar que el script esté instalado correctamente.",
    )


def check_gtm(html: str) -> CriterionResult:
    patterns = [
        r"GTM-[A-Z0-9]{4,}",
        r"googletagmanager\.com/gtm\.js",
        r"googletagmanager\.com/ns\.html",
    ]
    found = any(re.search(p, html, re.IGNORECASE) for p in patterns)
    ids = re.findall(r"GTM-[A-Z0-9]{4,}", html)

    if found:
        detail = f"Contenedor: {ids[0]}" if ids else "Script GTM detectado."
        return CriterionResult(
            criterion_id=2,
            criterion_name="Cuenta con GTM (Google Tag Manager)",
            status=STATUS_BIEN,
            observation=f"GTM presente. {detail}",
        )
    return CriterionResult(
        criterion_id=2,
        criterion_name="Cuenta con GTM (Google Tag Manager)",
        status=STATUS_MAL,
        observation="No se detectó GTM en el HTML. Puede estar cargando via plugin — verificar manualmente.",
    )


# ── Redes Sociales ────────────────────────────────────────────────────────────

SOCIAL_DOMAINS = {
    "instagram": "instagram.com",
    "facebook":  "facebook.com",
    "linkedin":  "linkedin.com",
    "twitter":   "twitter.com",
    "x":         "x.com",
    "tiktok":    "tiktok.com",
    "youtube":   "youtube.com",
    "pinterest": "pinterest.com",
}

def _find_social_links(html: str) -> dict[str, list[str]]:
    soup = _soup(html)
    all_hrefs = [a.get("href", "").lower() for a in soup.find_all("a", href=True)]
    found: dict[str, list[str]] = {}
    for name, domain in SOCIAL_DOMAINS.items():
        matches = [h for h in all_hrefs if domain in h]
        if matches:
            found[name] = matches
    return found


def check_social_buttons(html: str) -> CriterionResult:
    found = _find_social_links(html)
    if found:
        names = ", ".join(found.keys())
        return CriterionResult(
            criterion_id=3,
            criterion_name="Botones de redes sociales presentes",
            status=STATUS_BIEN,
            observation=f"Redes detectadas: {names}.",
        )
    return CriterionResult(
        criterion_id=3,
        criterion_name="Botones de redes sociales presentes",
        status=STATUS_MAL,
        observation="No se detectaron links a redes sociales en la página.",
    )


def check_instagram(html: str) -> CriterionResult:
    found = _find_social_links(html)
    if "instagram" in found:
        return CriterionResult(
            criterion_id=4,
            criterion_name="Botón Instagram",
            status=STATUS_BIEN,
            observation=f"Link a Instagram detectado: {found['instagram'][0]}",
        )
    return CriterionResult(
        criterion_id=4,
        criterion_name="Botón Instagram",
        status=STATUS_MAL,
        observation="No se encontró link a Instagram.",
    )


def check_facebook(html: str) -> CriterionResult:
    found = _find_social_links(html)
    if "facebook" in found:
        return CriterionResult(
            criterion_id=5,
            criterion_name="Botón Facebook",
            status=STATUS_BIEN,
            observation=f"Link a Facebook detectado: {found['facebook'][0]}",
        )
    return CriterionResult(
        criterion_id=5,
        criterion_name="Botón Facebook",
        status=STATUS_MAL,
        observation="No se encontró link a Facebook.",
    )


def check_linkedin(html: str) -> CriterionResult:
    found = _find_social_links(html)
    if "linkedin" in found:
        return CriterionResult(
            criterion_id=6,
            criterion_name="Botón LinkedIn",
            status=STATUS_BIEN,
            observation=f"Link a LinkedIn detectado: {found['linkedin'][0]}",
        )
    return CriterionResult(
        criterion_id=6,
        criterion_name="Botón LinkedIn",
        status=STATUS_OPTIMIZAR,
        observation="No se encontró link a LinkedIn. Si no aplica para el cliente, ignorar.",
    )


def check_other_social(html: str) -> CriterionResult:
    found = _find_social_links(html)
    others = {k: v for k, v in found.items() if k not in ("instagram", "facebook", "linkedin")}
    if others:
        names = ", ".join(others.keys())
        return CriterionResult(
            criterion_id=7,
            criterion_name="Otras redes sociales",
            status=STATUS_BIEN,
            observation=f"Otras redes detectadas: {names}.",
        )
    return CriterionResult(
        criterion_id=7,
        criterion_name="Otras redes sociales",
        status=STATUS_OPTIMIZAR,
        observation="No se detectaron otras redes (TikTok, YouTube, X, etc.). Verificar si aplica.",
    )


# ── Footer ────────────────────────────────────────────────────────────────────

def check_footer_links(html: str) -> CriterionResult:
    soup = _soup(html)
    footer = _find_footer(soup)
    if not footer:
        return CriterionResult(
            criterion_id=8,
            criterion_name="Footer: enlaces funcionales a URLs del menú",
            status=STATUS_NO_VERIFICABLE,
            observation="No se detectó elemento footer en el HTML.",
        )
    links = [a for a in footer.find_all("a", href=True) if a.get("href", "#") not in ("#", "")]
    if len(links) >= 3:
        return CriterionResult(
            criterion_id=8,
            criterion_name="Footer: enlaces funcionales a URLs del menú",
            status=STATUS_BIEN,
            observation=f"Footer con {len(links)} enlaces detectados.",
        )
    elif links:
        return CriterionResult(
            criterion_id=8,
            criterion_name="Footer: enlaces funcionales a URLs del menú",
            status=STATUS_OPTIMIZAR,
            observation=f"Footer con pocos enlaces ({len(links)}). Agregar links a secciones importantes.",
        )
    return CriterionResult(
        criterion_id=8,
        criterion_name="Footer: enlaces funcionales a URLs del menú",
        status=STATUS_MAL,
        observation="Footer encontrado pero sin enlaces funcionales.",
    )


def check_footer_email(html: str) -> CriterionResult:
    soup = _soup(html)
    footer = _find_footer(soup)
    if not footer:
        return CriterionResult(
            criterion_id=9,
            criterion_name="Footer: redireccionamiento a correo",
            status=STATUS_NO_VERIFICABLE,
            observation="No se detectó footer.",
        )
    mailto_links = [a for a in footer.find_all("a", href=True) if "mailto:" in a.get("href", "")]
    email_text = re.findall(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", _text_in(footer))

    if mailto_links:
        email = mailto_links[0].get("href", "").replace("mailto:", "")
        return CriterionResult(
            criterion_id=9,
            criterion_name="Footer: redireccionamiento a correo",
            status=STATUS_BIEN,
            observation=f"Link mailto detectado en footer: {email}",
        )
    elif email_text:
        return CriterionResult(
            criterion_id=9,
            criterion_name="Footer: redireccionamiento a correo",
            status=STATUS_OPTIMIZAR,
            observation=f"Correo visible en footer ({email_text[0]}) pero sin link mailto:// para clic directo.",
        )
    return CriterionResult(
        criterion_id=9,
        criterion_name="Footer: redireccionamiento a correo",
        status=STATUS_MAL,
        observation="No se encontró correo electrónico en el footer.",
    )


def check_footer_phone(html: str) -> CriterionResult:
    soup = _soup(html)
    footer = _find_footer(soup)
    if not footer:
        return CriterionResult(
            criterion_id=10,
            criterion_name="Footer: redireccionamiento a número de contacto",
            status=STATUS_NO_VERIFICABLE,
            observation="No se detectó footer.",
        )
    tel_links = [a for a in footer.find_all("a", href=True) if "tel:" in a.get("href", "")]
    phone_text = re.findall(r"[\+]?[(]?[0-9]{2,4}[)]?[-\s\.]?[0-9]{3}[-\s\.]?[0-9]{4,6}", _text_in(footer))

    if tel_links:
        number = tel_links[0].get("href", "").replace("tel:", "")
        return CriterionResult(
            criterion_id=10,
            criterion_name="Footer: redireccionamiento a número de contacto",
            status=STATUS_BIEN,
            observation=f"Link tel: detectado en footer: {number}",
        )
    elif phone_text:
        return CriterionResult(
            criterion_id=10,
            criterion_name="Footer: redireccionamiento a número de contacto",
            status=STATUS_OPTIMIZAR,
            observation=f"Número visible en footer ({phone_text[0]}) pero sin link tel:// para llamada directa.",
        )
    return CriterionResult(
        criterion_id=10,
        criterion_name="Footer: redireccionamiento a número de contacto",
        status=STATUS_OPTIMIZAR,
        observation="No se encontró teléfono en el footer (es opcional según el cliente).",
    )


def check_footer_privacy(html: str) -> CriterionResult:
    soup = _soup(html)
    footer = _find_footer(soup)
    if not footer:
        return CriterionResult(
            criterion_id=11,
            criterion_name="Footer: link a políticas de privacidad",
            status=STATUS_NO_VERIFICABLE,
            observation="No se detectó footer.",
        )
    keywords = ["privacidad", "política", "politica", "privacy", "aviso legal", "términos", "terminos"]
    privacy_links = [
        a for a in footer.find_all("a", href=True)
        if any(kw in (a.get("href", "") + a.get_text()).lower() for kw in keywords)
    ]
    if privacy_links:
        return CriterionResult(
            criterion_id=11,
            criterion_name="Footer: link a políticas de privacidad",
            status=STATUS_BIEN,
            observation=f"Link a políticas detectado: {privacy_links[0].get('href', '')}",
        )
    return CriterionResult(
        criterion_id=11,
        criterion_name="Footer: link a políticas de privacidad",
        status=STATUS_MAL,
        observation="No se encontró link a políticas de privacidad en el footer. Obligatorio para cumplimiento legal.",
    )


def check_footer_location(html: str) -> CriterionResult:
    soup = _soup(html)
    footer = _find_footer(soup)
    if not footer:
        return CriterionResult(
            criterion_id=12,
            criterion_name="Footer: ubicación o mapa (opcional)",
            status=STATUS_NO_VERIFICABLE,
            observation="No se detectó footer.",
        )
    map_links = [
        a for a in footer.find_all("a", href=True)
        if any(kw in a.get("href", "").lower() for kw in ["maps.google", "goo.gl/maps", "maps.app", "waze"])
    ]
    iframes = footer.find_all("iframe", src=re.compile(r"maps\.google|maps\.app", re.I))
    address_kw = ["dirección", "direccion", "address", "calle", "carrera", "avenida", "cra.", "cl."]
    has_address_text = any(kw in _text_in(footer) for kw in address_kw)

    if map_links or iframes:
        return CriterionResult(
            criterion_id=12,
            criterion_name="Footer: ubicación o mapa (opcional)",
            status=STATUS_BIEN,
            observation="Mapa o link de ubicación detectado en footer.",
        )
    elif has_address_text:
        return CriterionResult(
            criterion_id=12,
            criterion_name="Footer: ubicación o mapa (opcional)",
            status=STATUS_OPTIMIZAR,
            observation="Texto de dirección detectado pero sin link/mapa interactivo.",
        )
    return CriterionResult(
        criterion_id=12,
        criterion_name="Footer: ubicación o mapa (opcional)",
        status=STATUS_OPTIMIZAR,
        observation="No se detectó ubicación en footer (es opcional — verificar si aplica al cliente).",
    )


# ── Generales ─────────────────────────────────────────────────────────────────

def check_whatsapp(html: str) -> CriterionResult:
    wa_patterns = [r"wa\.me", r"api\.whatsapp\.com", r"whatsapp\.com/send", r"whatsapp"]
    links = re.findall(r'href=["\']([^"\']*(?:wa\.me|api\.whatsapp|whatsapp)[^"\']*)["\']', html, re.IGNORECASE)
    found = bool(links) or any(re.search(p, html, re.IGNORECASE) for p in wa_patterns)

    if links:
        return CriterionResult(
            criterion_id=13,
            criterion_name="Botones de contacto: WhatsApp y llamada (móvil/escritorio)",
            status=STATUS_BIEN,
            observation=f"WhatsApp detectado ({len(links)} link(s)). Verificar que funcione en móvil y escritorio.",
        )
    elif found:
        return CriterionResult(
            criterion_id=13,
            criterion_name="Botones de contacto: WhatsApp y llamada (móvil/escritorio)",
            status=STATUS_OPTIMIZAR,
            observation="Referencia a WhatsApp detectada en el código pero sin link directo wa.me. Verificar manualmente.",
        )

    # Revisar si al menos hay tel: (botón de llamada)
    tel_links = re.findall(r'href=["\']tel:[^"\']+["\']', html, re.IGNORECASE)
    if tel_links:
        return CriterionResult(
            criterion_id=13,
            criterion_name="Botones de contacto: WhatsApp y llamada (móvil/escritorio)",
            status=STATUS_OPTIMIZAR,
            observation="Se detectó botón de llamada (tel:) pero no WhatsApp. Agregar botón wa.me.",
        )

    return CriterionResult(
        criterion_id=13,
        criterion_name="Botones de contacto: WhatsApp y llamada (móvil/escritorio)",
        status=STATUS_MAL,
        observation="No se detectaron botones de WhatsApp ni llamada en la página.",
    )


def check_whatsapp_desktop(html: str) -> CriterionResult:
    """Verifica que el botón de WhatsApp esté visible también en escritorio (no solo en móvil)."""
    soup = _soup(html)
    wa_links = soup.find_all("a", href=re.compile(r"wa\.me|api\.whatsapp|whatsapp", re.I))

    if not wa_links:
        return CriterionResult(
            criterion_id=14,
            criterion_name="Botón de WhatsApp funcional en escritorio",
            status=STATUS_MAL,
            observation="No se detectó botón de WhatsApp. Agregar link wa.me visible en escritorio.",
        )

    # Revisar si algún link está oculto solo en desktop (hidden-desktop, d-none, hidden-lg, etc.)
    hidden_patterns = re.compile(r"hidden[-_]?(desktop|lg|xl|md)|d-none|desktop[-_]?hidden", re.I)
    all_hidden = all(
        hidden_patterns.search(" ".join(a.get("class", [])))
        for a in wa_links
    )

    if all_hidden:
        return CriterionResult(
            criterion_id=14,
            criterion_name="Botón de WhatsApp funcional en escritorio",
            status=STATUS_OPTIMIZAR,
            observation="WhatsApp detectado pero parece estar oculto en escritorio (clase hidden-desktop). Verificar.",
        )

    return CriterionResult(
        criterion_id=14,
        criterion_name="Botón de WhatsApp funcional en escritorio",
        status=STATUS_BIEN,
        observation=f"Botón de WhatsApp presente ({len(wa_links)} link(s)) — visible en escritorio.",
    )


def check_chatbot(html: str) -> CriterionResult:
    chatbot_patterns = [
        (r"tidio", "Tidio"),
        (r"intercom", "Intercom"),
        (r"zendesk", "Zendesk"),
        (r"crisp\.chat", "Crisp"),
        (r"tawk\.to", "Tawk.to"),
        (r"hubspot.*chat|leadin", "HubSpot Chat"),
        (r"drift\.com", "Drift"),
        (r"freshchat", "Freshchat"),
        (r"livechat", "LiveChat"),
        (r"botpress", "Botpress"),
        (r"manychat", "ManyChat"),
        (r"widget.*chat|chat.*widget", "Chat widget"),
    ]
    for pattern, name in chatbot_patterns:
        if re.search(pattern, html, re.IGNORECASE):
            return CriterionResult(
                criterion_id=15,
                criterion_name="ChatBot (opcional)",
                status=STATUS_BIEN,
                observation=f"ChatBot detectado: {name}.",
            )
    return CriterionResult(
        criterion_id=15,
        criterion_name="ChatBot (opcional)",
        status=STATUS_OPTIMIZAR,
        observation="No se detectó ChatBot. Es opcional — verificar si el cliente lo requiere.",
    )


# ── Entry point ───────────────────────────────────────────────────────────────

def run_general_checks(html: str) -> list[CriterionResult]:
    return [
        check_ga4(html),
        check_gtm(html),
        check_social_buttons(html),
        check_instagram(html),
        check_facebook(html),
        check_linkedin(html),
        check_other_social(html),
        check_footer_links(html),
        check_footer_email(html),
        check_footer_phone(html),
        check_footer_privacy(html),
        check_footer_location(html),
        check_whatsapp(html),
        check_whatsapp_desktop(html),
        check_chatbot(html),
    ]
