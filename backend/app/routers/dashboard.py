from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import DiagnosticSession, Vehicle
from app.routers.diagnostics import _brief
from app.schemas import AiStatus, DashboardStats
from app.services.auth import require_user
from app.services.health import maintenance_for, recurring_for
from app.services.llm import get_llm

router = APIRouter(prefix="/api", tags=["dashboard"])


def ai_status() -> AiStatus:
    llm = get_llm()
    ok, msg = llm.health()
    return AiStatus(mode=llm.mode, model=llm.model, status=("mock" if llm.mode == "mock" else "ok") if ok else "unavailable", message=msg)


@router.get("/dashboard", response_model=DashboardStats, dependencies=[Depends(require_user)])
def dashboard(db: Session = Depends(get_db)):
    vehicles = db.scalars(select(Vehicle)).all()
    sessions = db.scalars(select(DiagnosticSession).order_by(DiagnosticSession.created_at.desc(), DiagnosticSession.id.desc())).all()
    dist = Counter(s.severity for s in sessions)
    today = datetime.now(timezone.utc).date()
    days = [today - timedelta(days=i) for i in range(29, -1, -1)]
    total, high = Counter(), Counter()
    for s in sessions:
        d = s.created_at.date()
        total[d] += 1
        if s.severity in ("high", "critical"):
            high[d] += 1
    trend = [{"date": d.isoformat(), "sessions": total[d], "high_or_critical": high[d]} for d in days]
    reminders = [m for v in vehicles for m in maintenance_for(v) if m.status in ("overdue", "due_soon")]
    reminders.sort(key=lambda m: m.status != "overdue")
    recurring = sum(len(recurring_for(v.sessions)) for v in vehicles)
    return DashboardStats(
        vehicles=len(vehicles), sessions=len(sessions), high_or_critical=dist["high"] + dist["critical"],
        recurring_problems=recurring, severity_distribution={k: dist[k] for k in ("low", "moderate", "high", "critical")},
        trend=trend, recent=[_brief(s) for s in sessions[:6]], reminders=reminders[:8], ai=ai_status())


@router.get("/health", tags=["system"])
def health():
    return {"status": "ok", "ai": ai_status().model_dump()}
