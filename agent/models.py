"""
Dataclasses compartidas entre todos los módulos del agente.
"""
from dataclasses import dataclass, field


STATUS_BIEN = "✅ BIEN"
STATUS_OPTIMIZAR = "⚠️ NECESITA OPTIMIZACIÓN"
STATUS_MAL = "❌ MAL"
STATUS_NO_VERIFICABLE = "[NO VERIFICABLE]"


@dataclass
class CriterionResult:
    criterion_id: int
    criterion_name: str
    status: str  # STATUS_* constants
    observation: str


@dataclass
class AuditInput:
    url: str
    keyword_primary: str
    keywords_secondary: list[str]
    account_name: str


@dataclass
class URLAuditResult:
    url: str
    account_name: str
    criteria: list[CriterionResult] = field(default_factory=list)
    total_bien: int = 0
    total_optimizar: int = 0
    total_mal: int = 0
    top_priorities: list[str] = field(default_factory=list)
    sheet_url: str = ""
