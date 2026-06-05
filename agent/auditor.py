"""
Orquestador — modo "Por URL" — 33 criterios exactos del checklist.
"""
import asyncio
from typing import Callable

from agent.models import AuditInput, URLAuditResult, STATUS_MAL, STATUS_OPTIMIZAR, CriterionResult, STATUS_NO_VERIFICABLE
from agent.scraper import scrape_url
from agent.checkers.seo_checker import run_seo_checks
from agent.checkers.content_checker import run_content_checks
from agent.checkers.form_checker import run_form_checks
from agent.checkers.performance_checker import run_performance_checks
from agent.checkers.visual_checker import run_visual_checks


def _compute_totals(result: URLAuditResult) -> None:
    result.total_bien = sum(1 for c in result.criteria if "✅" in c.status)
    result.total_optimizar = sum(1 for c in result.criteria if "⚠️" in c.status)
    result.total_mal = sum(1 for c in result.criteria if "❌" in c.status)


def _identify_priorities(result: URLAuditResult) -> list[str]:
    mal = [c for c in result.criteria if "❌" in c.status]
    optimizar = [c for c in result.criteria if "⚠️" in c.status]
    return [f"[{c.criterion_id}] {c.criterion_name}: {c.observation[:120]}" for c in (mal + optimizar)[:3]]


def _safe_list(val, fallback: list[tuple[int, str]]) -> list:
    if isinstance(val, Exception):
        return [
            CriterionResult(criterion_id=cid, criterion_name=name,
                            status=STATUS_NO_VERIFICABLE, observation=f"Error en checker: {val}")
            for cid, name in fallback
        ]
    return val


async def run_audit(
    audit_input: AuditInput,
    progress_callback: Callable[[str], None] | None = None,
) -> URLAuditResult:

    def log(msg: str) -> None:
        if progress_callback:
            progress_callback(msg)

    result = URLAuditResult(url=audit_input.url, account_name=audit_input.account_name)

    # ── Scraping ───────────────────────────────────────────────────────────
    log(f"🌐 Scrapeando {audit_input.url}...")
    try:
        scrape = await scrape_url(audit_input.url)
    except Exception as e:
        log(f"❌ Error al scrapear: {e}")
        raise RuntimeError(f"No se pudo scrapear {audit_input.url}: {e}") from e
    log("✅ Scraping completado")

    # ── Checkers en paralelo ───────────────────────────────────────────────
    log("🔍 Criterios 1-5: SEO técnico...")
    log("🔍 Criterios 6-18: Estructura landing (Claude + HTML)...")
    log("🔍 Criterios 19-23: Formulario...")
    log("🔍 Criterios 24-25 + 28-33: Visual con Claude Vision...")
    log("🔍 Criterios 26-27: PageSpeed móvil y PC...")

    loop = asyncio.get_event_loop()

    seo_task = loop.run_in_executor(
        None, run_seo_checks,
        audit_input.url, scrape.html_content,
        audit_input.keyword_primary, audit_input.keywords_secondary,
    )
    content_task = loop.run_in_executor(
        None, run_content_checks, scrape.html_content, audit_input.url,
    )
    form_task = loop.run_in_executor(
        None, run_form_checks, scrape.html_content, audit_input.url,
    )
    visual_task = loop.run_in_executor(
        None, run_visual_checks,
        scrape.screenshot_desktop, scrape.screenshot_mobile,
    )
    performance_task = run_performance_checks(audit_input.url)

    (
        seo_results,
        content_results,
        form_results,
        performance_results,
        visual_results,
    ) = await asyncio.gather(
        seo_task, content_task, form_task, performance_task, visual_task,
        return_exceptions=True,
    )

    # ── Manejo de errores ──────────────────────────────────────────────────
    seo_results = _safe_list(seo_results, [
        (1,"Woorank"),(2,"URL keyword"),(3,"H secuencial"),(4,"Solo H1"),(5,"No texto en imagen"),
    ])
    content_results = _safe_list(content_results, [
        (6,"URL ≤3 clics"),(7,"600 palabras"),(8,"Banner"),(9,"Secciones producto"),
        (10,"Beneficios"),(11,"Testimonios"),(12,"Datos confianza"),(13,"FAQ"),
        (14,"Formulario"),(15,"CTAs"),(16,"Ortografía"),(17,"Blog"),(18,"Comunicación objetivo"),
    ])
    form_results = _safe_list(form_results, [
        (19,"TYP"),(20,"TYP redirección home"),(21,"Políticas+CAPTCHA"),
        (22,"Formulario correo/CRM"),(23,"Plugins seguridad"),
    ])
    performance_results = _safe_list(performance_results, [
        (26,"Velocidad móvil"),(27,"Velocidad PC"),
    ])
    visual_results = _safe_list(visual_results, [
        (24,"Visual PC"),(25,"Responsive"),(28,"Imágenes móvil"),
        (29,"Botones móvil"),(30,"Conversión móvil"),
        (31,"Imágenes PC"),(32,"Botones PC"),(33,"Conversión PC"),
    ])

    # ── Consolidar y ordenar 1-33 ──────────────────────────────────────────
    result.criteria = seo_results + content_results + form_results + performance_results + visual_results
    result.criteria.sort(key=lambda c: c.criterion_id)

    _compute_totals(result)
    result.top_priorities = _identify_priorities(result)

    log(f"✅ Completado: {result.total_bien}✅ {result.total_optimizar}⚠️ {result.total_mal}❌")
    return result
