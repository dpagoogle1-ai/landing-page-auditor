"""
FastAPI app — rutas /audit, /status/{job_id}, /health y sirve el frontend.
Soporta dos modos: "general" y "por_url".
"""
import asyncio
import sys
import os

# Windows necesita ProactorEventLoop para que Playwright pueda lanzar subprocesos
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

load_dotenv()

from agent.auditor import run_audit
from agent.auditor_general import run_general_audit
from agent.models import AuditInput

app = FastAPI(title="Landing Page Auditor", version="2.0.0")

jobs: dict[str, dict[str, Any]] = {}
FRONTEND_DIR = Path(__file__).parent / "frontend"


# ── Modelos ────────────────────────────────────────────────────────────────────

class URLInputGeneral(BaseModel):
    url: str

class URLInputPorURL(BaseModel):
    url: str
    keyword_primary: str
    keywords_secondary: list[str] = []

class AuditRequest(BaseModel):
    mode: Literal["general", "por_url"]
    account_name: str
    urls: list[dict]   # acepta ambos formatos


# ── Background task ────────────────────────────────────────────────────────────

async def run_audit_job(job_id: str, request: AuditRequest) -> None:
    jobs[job_id]["status"] = "processing"
    total = len(request.urls)
    results = []

    for i, url_data in enumerate(request.urls):
        url_label = url_data.get("url", "")
        jobs[job_id]["current_url"] = url_label
        jobs[job_id]["progress"] = f"{i}/{total} URLs procesadas"

        def progress_callback(msg: str, _url=url_label) -> None:
            jobs[job_id].setdefault("logs", []).append(f"[{_url}] {msg}")

        try:
            audit_input = AuditInput(
                url=url_data["url"],
                keyword_primary=url_data.get("keyword_primary", ""),
                keywords_secondary=url_data.get("keywords_secondary", []),
                account_name=request.account_name,
            )

            if request.mode == "general":
                result = await run_general_audit(audit_input, progress_callback=progress_callback)
            else:
                result = await run_audit(audit_input, progress_callback=progress_callback)

            results.append(result)
            progress_callback(f"✅ URL {i+1}/{total} completada")

        except Exception as e:
            progress_callback(f"❌ Error: {e}")
            jobs[job_id].setdefault("errors", []).append(str(e))

    jobs[job_id]["progress"] = f"{total}/{total} URLs procesadas"
    jobs[job_id]["status"] = "completed"
    jobs[job_id]["results_summary"] = [
        {
            "url": r.url,
            "total_bien": r.total_bien,
            "total_optimizar": r.total_optimizar,
            "total_mal": r.total_mal,
            "top_priorities": r.top_priorities,
            "criteria": [
                {
                    "id": c.criterion_id,
                    "name": c.criterion_name,
                    "status": c.status,
                    "observation": c.observation,
                }
                for c in r.criteria
            ],
        }
        for r in results
    ]


# ── Rutas ──────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


@app.post("/audit")
async def start_audit(request: AuditRequest, background_tasks: BackgroundTasks):
    if not request.urls:
        return JSONResponse(status_code=400, content={"error": "Debes incluir al menos una URL."})

    job_id = f"audit_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"

    jobs[job_id] = {
        "job_id": job_id,
        "mode": request.mode,
        "status": "queued",
        "progress": f"0/{len(request.urls)} URLs procesadas",
        "total_urls": len(request.urls),
        "logs": [],
        "errors": [],
        "results_summary": [],
        "current_url": "",
    }

    background_tasks.add_task(run_audit_job, job_id, request)

    return {
        "job_id": job_id,
        "status": "processing",
        "mode": request.mode,
        "total_urls": len(request.urls),
        "message": f"Auditoría iniciada en modo '{request.mode}'.",
    }


@app.get("/status/{job_id}")
async def get_status(job_id: str):
    if job_id not in jobs:
        return JSONResponse(status_code=404, content={"error": "Job no encontrado."})
    return jobs[job_id]


@app.get("/")
async def serve_frontend():
    index = FRONTEND_DIR / "index.html"
    if index.exists():
        return FileResponse(str(index))
    return JSONResponse(status_code=404, content={"error": "Frontend no encontrado."})
