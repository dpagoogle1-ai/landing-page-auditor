"""
UX-UI velocidad — Criterios 26-27
PageSpeed: móvil >70, PC >90
"""
import os
import httpx
from agent.models import CriterionResult, STATUS_BIEN, STATUS_OPTIMIZAR, STATUS_MAL, STATUS_NO_VERIFICABLE

PAGESPEED_API = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
TIMEOUT_SECONDS = 60


def _get_api_key() -> str | None:
    return os.getenv("GOOGLE_API_KEY")


def _score_to_status(score: float, threshold: int) -> str:
    if score >= threshold:
        return STATUS_BIEN
    elif score >= threshold * 0.7:
        return STATUS_OPTIMIZAR
    return STATUS_MAL


def _score_label(score: float, threshold: int) -> str:
    if score >= threshold:
        return "✓ Cumple el umbral"
    return f"✗ Por debajo del umbral ({threshold})"


async def _fetch_pagespeed(url: str, strategy: str) -> dict:
    params = {"url": url, "strategy": strategy}
    key = _get_api_key()
    if key:
        params["key"] = key
    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
        response = await client.get(PAGESPEED_API, params=params)
        response.raise_for_status()
        return response.json()


def _extract_metrics(data: dict) -> dict:
    try:
        lighthouse = data.get("lighthouseResult", {})
        score = round(lighthouse.get("categories", {}).get("performance", {}).get("score", 0) * 100)
        audits = lighthouse.get("audits", {})
        return {
            "score": score,
            "lcp": audits.get("largest-contentful-paint", {}).get("displayValue", "N/A"),
            "fcp": audits.get("first-contentful-paint", {}).get("displayValue", "N/A"),
            "tbt": audits.get("total-blocking-time", {}).get("displayValue", "N/A"),
            "cls": audits.get("cumulative-layout-shift", {}).get("displayValue", "N/A"),
        }
    except Exception:
        return {"score": 0, "lcp": "N/A", "fcp": "N/A", "tbt": "N/A", "cls": "N/A"}


async def check_mobile_speed(url: str) -> CriterionResult:
    """Criterio 26 — Velocidad móvil >70"""
    try:
        data = await _fetch_pagespeed(url, "mobile")
        m = _extract_metrics(data)
        score = m["score"]
        status = _score_to_status(score, 70)
        label = _score_label(score, 70)
        return CriterionResult(
            criterion_id=26,
            criterion_name="Velocidad web móvil (PageSpeed >70)",
            status=status,
            observation=f"Score móvil: {score}/100 — {label}. LCP: {m['lcp']} | FCP: {m['fcp']} | TBT: {m['tbt']} | CLS: {m['cls']}.",
        )
    except Exception as e:
        return CriterionResult(
            criterion_id=26,
            criterion_name="Velocidad web móvil (PageSpeed >70)",
            status=STATUS_NO_VERIFICABLE,
            observation=f"No se pudo consultar PageSpeed móvil: {e}",
        )


async def check_desktop_speed(url: str) -> CriterionResult:
    """Criterio 27 — Velocidad PC >90"""
    try:
        data = await _fetch_pagespeed(url, "desktop")
        m = _extract_metrics(data)
        score = m["score"]
        status = _score_to_status(score, 90)
        label = _score_label(score, 90)
        return CriterionResult(
            criterion_id=27,
            criterion_name="Velocidad web PC (PageSpeed >90)",
            status=status,
            observation=f"Score PC: {score}/100 — {label}. LCP: {m['lcp']} | FCP: {m['fcp']} | TBT: {m['tbt']} | CLS: {m['cls']}.",
        )
    except Exception as e:
        return CriterionResult(
            criterion_id=27,
            criterion_name="Velocidad web PC (PageSpeed >90)",
            status=STATUS_NO_VERIFICABLE,
            observation=f"No se pudo consultar PageSpeed PC: {e}",
        )


async def run_performance_checks(url: str) -> list[CriterionResult]:
    import asyncio
    mobile, desktop = await asyncio.gather(check_mobile_speed(url), check_desktop_speed(url))
    return [mobile, desktop]
