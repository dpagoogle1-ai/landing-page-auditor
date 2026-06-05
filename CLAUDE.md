# Landing Page Auditor

Agente local de auditoría automatizada de landing pages. Toma URLs con keywords,
corre 18 criterios de evaluación usando Playwright + Claude API + PageSpeed,
y genera un Google Sheet nuevo con los resultados.

## Comandos

- `uvicorn main:app --reload --port 8000` — Iniciar servidor de desarrollo
- `python -m pytest` — Correr tests
- `playwright install chromium` — Instalar browser (una sola vez)
- `venv\Scripts\activate` — Activar entorno virtual (Windows)

## Tech Stack

Python 3.11 + FastAPI + Playwright + Claude API (anthropic SDK) + gspread + HTML/Alpine.js/Tailwind CDN

## Arquitectura

### Directorios clave
- `agent/` — Lógica del agente: scraper, checkers, sheets writer
- `agent/checkers/` — Un archivo por grupo de criterios (seo, content, form, performance, visual)
- `prompts/` — Prompts de Claude en archivos .txt separados (NO hardcodear en el código)
- `frontend/index.html` — Dashboard completo en un solo archivo
- `credentials/` — google-credentials.json (NUNCA commitear)

### Flujo de datos
```
POST /audit (FastAPI)
  → BackgroundTask: auditor.run_audit()
    → scraper.scrape_url() → HTML + screenshots
    → checkers/* en paralelo con asyncio.gather()
    → sheets_writer.create_audit_sheet() → URL del sheet
  → GET /status/{job_id} retorna progreso y sheet_url final
```

### Patrones clave
- Los checkers son funciones puras: reciben datos, retornan lista de CriterionResult
- Claude siempre responde en JSON estructurado — usar system prompt con instrucción explícita
- PageSpeed API no requiere auth para uso básico — llamar directo con httpx
- Screenshots se guardan temporalmente en output/screenshots/ y se eliminan después del análisis

## Reglas No Negociables

1. NUNCA inventar datos — si un criterio no se puede verificar, retornar status "[NO VERIFICABLE - razón]"
2. Los 18 criterios deben estar SIEMPRE presentes en el output, sin excepción
3. Las API keys van en .env y se cargan con python-dotenv — nunca hardcodear
4. El archivo google-credentials.json NUNCA se commitea al repo
5. Cada checker es independiente — no debe importar de otro checker, solo de scraper.py
6. Los prompts de Claude van en archivos .txt en prompts/ — no como strings en el código Python
7. El frontend hace polling cada 3 segundos — no usar WebSockets, mantenerlo simple

## Variables de Entorno

| Variable | Descripción |
|----------|-------------|
| `ANTHROPIC_API_KEY` | API key de Claude (console.anthropic.com) |
| `GOOGLE_SHEET_FOLDER_ID` | ID de la carpeta de Drive donde crear los sheets |
