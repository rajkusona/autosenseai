"""Pydantic request/response models (API contract)."""
import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Severity = Literal["low", "moderate", "high", "critical"]
FuelType = Literal["petrol", "diesel", "hybrid", "electric", "lpg", "cng"]
Transmission = Literal["manual", "automatic", "cvt", "dct"]

DTC_PATTERN = re.compile(r"^[PBCU][0-3][0-9A-F]{3}$")
MAX_YEAR = datetime.now().year + 1


# ----- vehicles -----
class VehicleIn(BaseModel):
    manufacturer: str = Field(min_length=1, max_length=60)
    model: str = Field(min_length=1, max_length=60)
    year: int = Field(ge=1980, le=MAX_YEAR)
    fuel_type: FuelType
    transmission: Transmission
    engine_capacity_cc: int | None = Field(default=None, ge=50, le=10000)
    odometer_km: int = Field(ge=0, le=3_000_000)
    nickname: str | None = Field(default=None, max_length=60)

    @field_validator("manufacturer", "model")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("must not be blank")
        return v


class VehicleOut(VehicleIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


# ----- OBD-II -----
class ObdCode(BaseModel):
    code: str
    title: str
    system: str
    severity: Severity
    symptoms: list[str]
    causes: list[str]
    inspection: list[str]
    safety: str | None = None


class ObdSearchResult(BaseModel):
    total: int
    items: list[ObdCode]
    source: str


# ----- diagnostics -----
class DiagnosticRequest(BaseModel):
    vehicle_id: int
    symptoms: str = Field(default="", max_length=3000)
    codes: list[str] = Field(default_factory=list, max_length=20)
    observations: str | None = Field(default=None, max_length=3000)
    odometer_km: int | None = Field(default=None, ge=0, le=3_000_000)

    @field_validator("codes")
    @classmethod
    def _codes(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        for raw in v:
            c = raw.strip().upper()
            if not c:
                continue
            if not DTC_PATTERN.match(c):
                raise ValueError(f"'{raw}' is not a valid OBD-II code format (e.g. P0301)")
            if c not in out:
                out.append(c)
        return out

    @field_validator("symptoms")
    @classmethod
    def _sym(cls, v: str) -> str:
        return v.strip()

    def model_post_init(self, _ctx) -> None:
        if not self.symptoms and not self.codes:
            raise ValueError("Provide at least one symptom description or an OBD-II code")


class VerifiedCode(BaseModel):
    code: str
    status: Literal["verified", "not_in_dataset"]
    title: str | None = None
    system: str | None = None
    severity: Severity | None = None
    symptoms: list[str] = []
    causes: list[str] = []
    inspection: list[str] = []
    safety: str | None = None
    note: str | None = None


class KnowledgeMatch(BaseModel):
    id: str
    title: str
    summary: str
    severity: Severity
    causes: list[str]
    inspection: list[str]
    safety: str | None = None
    score: float


class PossibleCause(BaseModel):
    cause: str
    source: Literal["obd_dataset", "knowledge_base"]
    evidence: str


class AiHypothesis(BaseModel):
    cause: str
    reasoning: str
    confidence: Literal["low", "medium", "high"] = "low"


class AiStatus(BaseModel):
    mode: Literal["ollama", "mock"]
    model: str
    status: Literal["ok", "unavailable", "invalid_output", "mock"]
    message: str


class DiagnosticResult(BaseModel):
    severity: Severity
    severity_reasons: list[str]
    verified_findings: list[VerifiedCode]
    knowledge_matches: list[KnowledgeMatch]
    possible_causes: list[PossibleCause]
    ai_hypotheses: list[AiHypothesis]
    ai_summary: str | None = None
    follow_up_questions: list[str] = []
    inspection_steps: list[str]
    safety_warnings: list[str]
    uncertainty: str
    disclaimer: str
    ai: AiStatus


class DiagnosticSessionOut(BaseModel):
    id: int
    vehicle_id: int
    vehicle_label: str
    symptoms: str
    observations: str | None
    codes: list[str]
    severity: Severity
    odometer_km: int
    created_at: datetime
    result: DiagnosticResult


class DiagnosticSessionBrief(BaseModel):
    id: int
    vehicle_id: int
    vehicle_label: str
    symptoms: str
    codes: list[str]
    severity: Severity
    created_at: datetime


# ----- chat -----
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: int | None = None
    vehicle_id: int | None = None

    @field_validator("message")
    @classmethod
    def _m(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("message must not be blank")
        return v


class ChatSource(BaseModel):
    kind: Literal["obd_dataset", "knowledge_base"]
    id: str
    title: str


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    role: Literal["user", "assistant"]
    content: str
    sources: list[ChatSource] = []
    ai_mode: str | None = None
    created_at: datetime


class ChatResponse(BaseModel):
    conversation_id: int
    reply: MessageOut
    ai: AiStatus


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    vehicle_id: int | None
    created_at: datetime


class ConversationDetail(ConversationOut):
    messages: list[MessageOut]


# ----- maintenance / health -----
class ServiceRecordIn(BaseModel):
    task: str = Field(min_length=1, max_length=40)
    service_date: date
    odometer_km: int = Field(ge=0, le=3_000_000)
    notes: str | None = Field(default=None, max_length=300)


class ServiceRecordOut(ServiceRecordIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    vehicle_id: int


class MaintenanceItem(BaseModel):
    task: str
    status: Literal["overdue", "due_soon", "ok", "no_record"]
    detail: str
    last_service: date | None = None
    last_odometer_km: int | None = None
    vehicle_id: int | None = None
    vehicle_label: str | None = None


class RecurringProblem(BaseModel):
    key: str
    label: str
    kind: Literal["code", "topic"]
    occurrences: int
    first_seen: datetime
    last_seen: datetime


class VehicleHealth(BaseModel):
    vehicle_id: int
    vehicle_label: str
    health_score: int
    health_label: Literal["good", "fair", "attention", "poor"]
    score_basis: str
    sessions_total: int
    open_high_severity: int
    recurring: list[RecurringProblem]
    maintenance: list[MaintenanceItem]
    recommendations: list[str]
    last_session_at: datetime | None


# ----- dashboard -----
class DashboardStats(BaseModel):
    vehicles: int
    sessions: int
    high_or_critical: int
    recurring_problems: int
    severity_distribution: dict[str, int]
    trend: list[dict]
    recent: list[DiagnosticSessionBrief]
    reminders: list[MaintenanceItem]
    ai: AiStatus


class ErrorResponse(BaseModel):
    error: str
    detail: str | list | None = None
