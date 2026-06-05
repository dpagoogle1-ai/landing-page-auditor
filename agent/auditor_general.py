"""
Orquestador para el modo "Información General" — 15 criterios.
"""
from typing import Callable

from agent.models import AuditInput, URLAuditResult, STATUS_MAL, STATUS_OPTIMIZAR
from agent.scraper import scrape_url
from agent.checkers.general_checker import run_general_checks


def _compute_totals(result: URLAuditResult) -> None:
    result.total_bien = sum(1 for c in result.criteria if "✅" in c.status)
    result.total_optimizar = sum(1 for c in result.criteria if "⚠️" in c.status)
    result.total_mal = sum(1 for c in result.criteria if "❌" in c.status)


def _identify_priorities(result: URLAuditResult) -> list[str]:
    mal = [c for c in result.criteria if "❌" in c.status]
    optimizar = [c for c in result.criteria if "⚠️" in c.status]
    priorities = (mal + optimizar)[:3]
    return [f"[{c.criterion_id}] {c.criterion_name}: {c.observation[:120]}" for c in priorities]


async def run_general_audit(
    audit_input: AuditInput,
    progress_callback: Callable[[str], None] | None = None,
) -> URLAuditResult:

    def log(msg: str) -> None:
        if progress_callback:
            progress_callback(msg)

    result = URLAuditResult(
        url=audit_input.url,
        account_name=audit_input.account_name,
    )

    log(f"🌐 Scrapeando {audit_input.url}...")
    try:
        scrape = await scrape_url(audit_input.url)
    except Exception as e:
        log(f"❌ Error al scrapear: {e}")
        raise RuntimeError(f"No se pudo scrapear {audit_input.url}: {e}") from e

    log("✅ Scraping completado")
    log("🔍 Verificando Analytics (GA4, GTM)...")
    log("🔍 Verificando botones de redes sociales...")
    log("🔍 Verificando footer...")
    log("🔍 Verificando botones de contacto y ChatBot...")

    import asyncio
    criteria = await asyncio.get_event_loop().run_in_executor(
        None, run_general_checks, scrape.html_content
    )

    result.criteria = criteria
    _compute_totals(result)
    result.top_priorities = _identify_priorities(result)

    log(f"✅ Auditoría general completada: {result.total_bien}✅ {result.total_optimizar}⚠️ {result.total_mal}❌")

    return result
