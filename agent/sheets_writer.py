"""
Crea un Google Sheet nuevo por sesión de auditoría con resultados formateados.
"""
import os
from datetime import datetime
from urllib.parse import urlparse

import gspread
from google.oauth2.service_account import Credentials

from agent.models import URLAuditResult, STATUS_BIEN, STATUS_OPTIMIZAR, STATUS_MAL

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

CREDENTIALS_PATH = os.path.join(
    os.path.dirname(__file__), "..", "credentials", "google-credentials.json"
)

# Colores por estado (RGB 0-1)
COLOR_GREEN  = {"red": 0.133, "green": 0.545, "blue": 0.133}   # #227722
COLOR_YELLOW = {"red": 0.961, "green": 0.620, "blue": 0.043}   # F59E0B
COLOR_RED    = {"red": 0.937, "green": 0.267, "blue": 0.267}   # EF4444
COLOR_GRAY   = {"red": 0.780, "green": 0.780, "blue": 0.780}
COLOR_HEADER = {"red": 0.145, "green": 0.180, "blue": 0.243}   # #25304E (dark blue)
COLOR_WHITE  = {"red": 1.0,   "green": 1.0,   "blue": 1.0}


def _get_client() -> gspread.Client:
    creds = Credentials.from_service_account_file(CREDENTIALS_PATH, scopes=SCOPES)
    return gspread.authorize(creds)


def _status_color(status: str) -> dict:
    if STATUS_BIEN in status:
        return COLOR_GREEN
    elif STATUS_OPTIMIZAR in status:
        return COLOR_YELLOW
    elif STATUS_MAL in status:
        return COLOR_RED
    else:
        return COLOR_GRAY


def _domain_from_url(url: str) -> str:
    parsed = urlparse(url)
    domain = parsed.netloc.replace("www.", "")
    # Truncar a 31 chars (límite de nombre de hoja en Sheets)
    return domain[:31]


def _col_letter(n: int) -> str:
    """Convierte número de columna (1-based) a letra(s). Ej: 1→A, 27→AA."""
    result = ""
    while n:
        n, remainder = divmod(n - 1, 26)
        result = chr(65 + remainder) + result
    return result


def _build_sheet_requests(sheet_id: int, result: URLAuditResult) -> list[dict]:
    """Construye la lista de batchUpdate requests para formatear la hoja."""
    requests = []

    # ── Anchos de columna ──────────────────────────────────────────────────
    col_widths = [40, 280, 200, 500]  # #, Criterio, Estado, Observación
    for i, width in enumerate(col_widths):
        requests.append({
            "updateDimensionProperties": {
                "range": {
                    "sheetId": sheet_id,
                    "dimension": "COLUMNS",
                    "startIndex": i,
                    "endIndex": i + 1,
                },
                "properties": {"pixelSize": width},
                "fields": "pixelSize",
            }
        })

    # ── Color de fondo por fila de criterio (filas 3..20, índice 0-based = 2..19) ──
    for idx, criterion in enumerate(result.criteria):
        row_index = 2 + idx  # fila 1=header URL, fila 2=header columnas, fila 3+ = criterios
        color = _status_color(criterion.status)
        requests.append({
            "repeatCell": {
                "range": {
                    "sheetId": sheet_id,
                    "startRowIndex": row_index,
                    "endRowIndex": row_index + 1,
                    "startColumnIndex": 2,
                    "endColumnIndex": 3,
                },
                "cell": {
                    "userEnteredFormat": {
                        "backgroundColor": color,
                        "textFormat": {"bold": True, "foregroundColor": COLOR_WHITE},
                    }
                },
                "fields": "userEnteredFormat(backgroundColor,textFormat)",
            }
        })

    # ── Header row format ──────────────────────────────────────────────────
    requests.append({
        "repeatCell": {
            "range": {
                "sheetId": sheet_id,
                "startRowIndex": 1,
                "endRowIndex": 2,
                "startColumnIndex": 0,
                "endColumnIndex": 4,
            },
            "cell": {
                "userEnteredFormat": {
                    "backgroundColor": COLOR_HEADER,
                    "textFormat": {
                        "bold": True,
                        "foregroundColor": COLOR_WHITE,
                        "fontSize": 10,
                    },
                }
            },
            "fields": "userEnteredFormat(backgroundColor,textFormat)",
        }
    })

    # ── Freeze rows ────────────────────────────────────────────────────────
    requests.append({
        "updateSheetProperties": {
            "properties": {
                "sheetId": sheet_id,
                "gridProperties": {"frozenRowCount": 2},
            },
            "fields": "gridProperties.frozenRowCount",
        }
    })

    # ── Wrap text en columna Observación ──────────────────────────────────
    requests.append({
        "repeatCell": {
            "range": {
                "sheetId": sheet_id,
                "startRowIndex": 2,
                "endRowIndex": 2 + len(result.criteria),
                "startColumnIndex": 3,
                "endColumnIndex": 4,
            },
            "cell": {
                "userEnteredFormat": {"wrapStrategy": "WRAP"}
            },
            "fields": "userEnteredFormat.wrapStrategy",
        }
    })

    return requests


def create_audit_sheet(results: list[URLAuditResult], account_name: str) -> str:
    """
    Crea un Google Spreadsheet nuevo con una hoja por URL auditada.
    Retorna la URL del spreadsheet.
    """
    folder_id = os.getenv("GOOGLE_SHEET_FOLDER_ID", "")
    today = datetime.now().strftime("%Y-%m-%d %H:%M")
    spreadsheet_title = f"Auditoría Web ADS — {account_name} — {today}"

    client = _get_client()

    # Crear spreadsheet
    spreadsheet = client.create(spreadsheet_title)

    # Mover a la carpeta de Drive si se configuró
    if folder_id:
        import gspread
        from googleapiclient.discovery import build
        from google.oauth2.service_account import Credentials as SACredentials

        creds = SACredentials.from_service_account_file(CREDENTIALS_PATH, scopes=SCOPES)
        drive_service = build("drive", "v3", credentials=creds)
        file_id = spreadsheet.id

        # Obtener padre actual y agregar nueva carpeta
        file = drive_service.files().get(fileId=file_id, fields="parents").execute()
        previous_parents = ",".join(file.get("parents", []))
        drive_service.files().update(
            fileId=file_id,
            addParents=folder_id,
            removeParents=previous_parents,
            fields="id, parents",
        ).execute()

    all_format_requests = []

    for i, result in enumerate(results):
        sheet_name = _domain_from_url(result.url)

        if i == 0:
            # Renombrar la hoja por defecto (Sheet1)
            ws = spreadsheet.sheet1
            ws.update_title(sheet_name)
        else:
            ws = spreadsheet.add_worksheet(title=sheet_name, rows=50, cols=10)

        # ── Construir filas ────────────────────────────────────────────────
        today_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        rows = [
            # Fila 1: URL y fecha
            [f"URL: {result.url}", "", f"Fecha: {today_str}", ""],
            # Fila 2: Encabezados
            ["#", "Criterio", "Estado", "Observación"],
        ]

        for c in result.criteria:
            rows.append([
                str(c.criterion_id),
                c.criterion_name,
                c.status,
                c.observation,
            ])

        # Fila vacía + resumen
        rows.append(["", "", "", ""])
        rows.append(["RESUMEN", "", "", ""])
        rows.append(["✅ BIEN", str(result.total_bien), "", ""])
        rows.append(["⚠️ OPTIMIZAR", str(result.total_optimizar), "", ""])
        rows.append(["❌ MAL", str(result.total_mal), "", ""])

        # Prioridades
        rows.append(["", "", "", ""])
        rows.append(["TOP PRIORIDADES", "", "", ""])
        for p in result.top_priorities:
            rows.append(["→", p, "", ""])

        ws.update(rows, "A1")

        # Acumular requests de formato
        sheet_id = ws._properties["sheetId"]
        all_format_requests.extend(_build_sheet_requests(sheet_id, result))

    # Aplicar todos los formatos en un solo batch
    if all_format_requests:
        spreadsheet.batch_update({"requests": all_format_requests})

    return spreadsheet.url
