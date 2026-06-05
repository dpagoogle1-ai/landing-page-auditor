"""
Formulario — Criterios 19-23
"""
import re
from bs4 import BeautifulSoup
from agent.models import CriterionResult, STATUS_BIEN, STATUS_OPTIMIZAR, STATUS_MAL, STATUS_NO_VERIFICABLE

TYP_KEYWORDS = ["thank", "gracias", "thanks", "confirmacion", "confirmación", "exito", "éxito",
                "success", "registro-exitoso", "enviado", "ty", "gracias"]
PRIVACY_KEYWORDS = ["privacidad", "política", "politica", "privacy", "aviso legal",
                    "términos", "terminos", "terms", "tratamiento de datos"]
CAPTCHA_PATTERNS = ["g-recaptcha", "h-captcha", "cf-turnstile", "recaptcha", "hcaptcha", "captcha"]
CRM_PATTERNS = [
    (r"hubspot|hs-scripts|hsforms|leadin", "HubSpot"),
    (r"salesforce|pardot", "Salesforce"),
    (r"mailchimp|list-manage\.com", "Mailchimp"),
    (r"activecampaign", "ActiveCampaign"),
    (r"pipedrive", "Pipedrive"),
    (r"zoho", "Zoho CRM"),
    (r"klaviyo", "Klaviyo"),
    (r"brevo|sendinblue", "Brevo"),
    (r"wp-json.*cf7|contact-form-7|wpcf7", "Contact Form 7"),
    (r"gravityforms|gform", "Gravity Forms"),
    (r"wpforms", "WPForms"),
    (r"ninja.forms", "Ninja Forms"),
]
SECURITY_PATTERNS = [
    (r"wordfence", "Wordfence"),
    (r"sucuri", "Sucuri"),
    (r"ithemes.security|better.wp.security", "iThemes Security"),
    (r"akismet", "Akismet"),
    (r"jetpack", "Jetpack"),
    (r"cloudflare", "Cloudflare"),
    (r"_wpcf7_ak_js|antispam", "Antispam plugin"),
]


# ── Criterio 19: Thank You Page ───────────────────────────────────────────────

def check_typ(html: str) -> CriterionResult:
    soup = BeautifulSoup(html, "html.parser")
    forms = soup.find_all("form")
    if not forms:
        return CriterionResult(
            criterion_id=19,
            criterion_name="El formulario tiene Thank You Page",
            status=STATUS_NO_VERIFICABLE,
            observation="No se encontró formulario en la página.",
        )
    for form in forms:
        combined = (form.get("action", "") + " " + form.get("onsubmit", "") + " " + form.get("data-redirect", "")).lower()
        hidden_vals = " ".join(inp.get("value", "") for inp in form.find_all("input", {"type": "hidden"})).lower()
        if any(kw in combined + hidden_vals for kw in TYP_KEYWORDS):
            return CriterionResult(
                criterion_id=19,
                criterion_name="El formulario tiene Thank You Page",
                status=STATUS_BIEN,
                observation="Redirección a Thank You Page detectada en el formulario.",
            )
    return CriterionResult(
        criterion_id=19,
        criterion_name="El formulario tiene Thank You Page",
        status=STATUS_OPTIMIZAR,
        observation=f"Formulario encontrado ({len(forms)}) pero no se confirmó TYP automáticamente. Verificar con envío de prueba.",
    )


# ── Criterio 20: TYP con redirección automática al home ───────────────────────

def check_typ_redirect_home(html: str) -> CriterionResult:
    soup = BeautifulSoup(html, "html.parser")

    # Buscar meta refresh
    meta_refresh = soup.find("meta", attrs={"http-equiv": re.compile("refresh", re.I)})
    if meta_refresh:
        content = meta_refresh.get("content", "").lower()
        if "url=" in content:
            return CriterionResult(
                criterion_id=20,
                criterion_name="Thank You Page con redirección automática al home",
                status=STATUS_BIEN,
                observation=f"Meta refresh detectado: '{content[:80]}'. Verificar que redirige al home.",
            )

    # Buscar JS redirect (setTimeout + location)
    scripts = " ".join(s.string or "" for s in soup.find_all("script") if s.string)
    if re.search(r"settimeout.*location|location.*href.*['\"]\/['\"]", scripts, re.IGNORECASE):
        return CriterionResult(
            criterion_id=20,
            criterion_name="Thank You Page con redirección automática al home",
            status=STATUS_BIEN,
            observation="Redirección automática via JavaScript detectada.",
        )

    forms = soup.find_all("form")
    if not forms:
        return CriterionResult(
            criterion_id=20,
            criterion_name="Thank You Page con redirección automática al home",
            status=STATUS_NO_VERIFICABLE,
            observation="Sin formulario en la página. Este criterio aplica en la Thank You Page.",
        )

    return CriterionResult(
        criterion_id=20,
        criterion_name="Thank You Page con redirección automática al home",
        status=STATUS_NO_VERIFICABLE,
        observation="No se detectó redirección automática en el código. Verificar manualmente en la Thank You Page.",
    )


# ── Criterio 21: Políticas de privacidad y CAPTCHA ───────────────────────────

def check_privacy_and_captcha(html: str) -> CriterionResult:
    soup = BeautifulSoup(html, "html.parser")
    full_text = soup.get_text(separator=" ", strip=True).lower()
    html_lower = html.lower()

    has_privacy_text = any(kw in full_text for kw in PRIVACY_KEYWORDS)
    privacy_links = [a.get("href", "") for a in soup.find_all("a")
                     if any(kw in (a.get("href", "") + a.get_text()).lower() for kw in PRIVACY_KEYWORDS)]
    has_privacy = has_privacy_text or bool(privacy_links)
    has_captcha = any(p in html_lower for p in CAPTCHA_PATTERNS)

    if has_privacy and has_captcha:
        return CriterionResult(
            criterion_id=21,
            criterion_name="Formulario con políticas de privacidad y CAPTCHA",
            status=STATUS_BIEN,
            observation=f"Política de privacidad {'('+privacy_links[0]+')' if privacy_links else 'detectada'} y CAPTCHA presentes.",
        )
    elif has_privacy:
        return CriterionResult(
            criterion_id=21,
            criterion_name="Formulario con políticas de privacidad y CAPTCHA",
            status=STATUS_OPTIMIZAR,
            observation="Política de privacidad detectada pero no se encontró CAPTCHA.",
        )
    elif has_captcha:
        return CriterionResult(
            criterion_id=21,
            criterion_name="Formulario con políticas de privacidad y CAPTCHA",
            status=STATUS_MAL,
            observation="CAPTCHA presente pero sin política de privacidad. Obligatorio por ley.",
        )
    return CriterionResult(
        criterion_id=21,
        criterion_name="Formulario con políticas de privacidad y CAPTCHA",
        status=STATUS_MAL,
        observation="No se detectó política de privacidad ni CAPTCHA.",
    )


# ── Criterio 22: Formulario llega a correo o CRM ─────────────────────────────

def check_form_delivery(html: str) -> CriterionResult:
    html_lower = html.lower()
    for pattern, name in CRM_PATTERNS:
        if re.search(pattern, html_lower):
            return CriterionResult(
                criterion_id=22,
                criterion_name="Formulario llega al correo o CRM del cliente",
                status=STATUS_BIEN,
                observation=f"Integración con {name} detectada. Confirmar con prueba de envío.",
            )
    soup = BeautifulSoup(html, "html.parser")
    forms = soup.find_all("form")
    has_action = any(f.get("action", "") not in ("", "#") for f in forms)
    if has_action:
        return CriterionResult(
            criterion_id=22,
            criterion_name="Formulario llega al correo o CRM del cliente",
            status=STATUS_OPTIMIZAR,
            observation="Formulario con acción detectada pero sin CRM identificado. Verificar manualmente.",
        )
    if forms:
        return CriterionResult(
            criterion_id=22,
            criterion_name="Formulario llega al correo o CRM del cliente",
            status=STATUS_NO_VERIFICABLE,
            observation="Formulario encontrado. Realizar prueba de envío para confirmar recepción.",
        )
    return CriterionResult(
        criterion_id=22,
        criterion_name="Formulario llega al correo o CRM del cliente",
        status=STATUS_NO_VERIFICABLE,
        observation="No se encontró formulario en la página.",
    )


# ── Criterio 23: Plugins de seguridad y spam ─────────────────────────────────

def check_security_plugins(html: str) -> CriterionResult:
    html_lower = html.lower()
    found = []
    for pattern, name in SECURITY_PATTERNS:
        if re.search(pattern, html_lower):
            found.append(name)
    if found:
        return CriterionResult(
            criterion_id=23,
            criterion_name="Plugins de seguridad y spam",
            status=STATUS_BIEN,
            observation=f"Plugins detectados: {', '.join(found)}.",
        )
    # Check if it's WordPress at all
    is_wp = "wp-content" in html_lower or "wordpress" in html_lower
    if is_wp:
        return CriterionResult(
            criterion_id=23,
            criterion_name="Plugins de seguridad y spam",
            status=STATUS_MAL,
            observation="Sitio WordPress detectado sin plugins de seguridad visibles. Verificar Wordfence, Sucuri o similar.",
        )
    return CriterionResult(
        criterion_id=23,
        criterion_name="Plugins de seguridad y spam",
        status=STATUS_NO_VERIFICABLE,
        observation="No se identificó plataforma WordPress. Verificar manualmente los plugins de seguridad activos.",
    )


# ── Entry point ───────────────────────────────────────────────────────────────

def run_form_checks(html: str, base_url: str = "") -> list[CriterionResult]:
    return [
        check_typ(html),
        check_typ_redirect_home(html),
        check_privacy_and_captcha(html),
        check_form_delivery(html),
        check_security_plugins(html),
    ]
