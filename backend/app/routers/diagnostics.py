import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import DiagnosticSession
from app.routers.vehicles import get_vehicle_or_404
from app.schemas import DiagnosticRequest, DiagnosticSessionBrief, DiagnosticSessionOut
from app.services.diagnostic_engine import analyze, vehicle_label
from app.services.pdf_report import build_report

log = logging.getLogger("autosense.diagnostics")
router = APIRouter(prefix="/api/diagnostics", tags=["diagnostics"])


def _out(s: DiagnosticSession) -> DiagnosticSessionOut:
    return DiagnosticSessionOut(id=s.id, vehicle_id=s.vehicle_id, vehicle_label=vehicle_label(s.vehicle), symptoms=s.symptoms,
                                observations=s.observations, codes=s.codes, severity=s.severity, odometer_km=s.odometer_km,
                                created_at=s.created_at, result=s.result)


def _brief(s: DiagnosticSession) -> DiagnosticSessionBrief:
    return DiagnosticSessionBrief(id=s.id, vehicle_id=s.vehicle_id, vehicle_label=vehicle_label(s.vehicle), symptoms=s.symptoms,
                                  codes=s.codes, severity=s.severity, created_at=s.created_at)


@router.post("/analyze", response_model=DiagnosticSessionOut, status_code=201)
def analyze_endpoint(body: DiagnosticRequest, db: Session = Depends(get_db)):
    vehicle = get_vehicle_or_404(db, body.vehicle_id)
    result = analyze(vehicle, body)
    odometer = body.odometer_km if body.odometer_km is not None else vehicle.odometer_km
    if body.odometer_km is not None and body.odometer_km > vehicle.odometer_km:
        vehicle.odometer_km = body.odometer_km
    s = DiagnosticSession(vehicle_id=vehicle.id, symptoms=body.symptoms, observations=body.observations, codes=body.codes,
                          topics=[m.id for m in result.knowledge_matches[:1]], severity=result.severity, odometer_km=odometer,
                          result=result.model_dump(mode="json"), created_at=datetime.now(timezone.utc))
    db.add(s)
    db.commit()
    log.info("Diagnostic session %s saved (vehicle=%s severity=%s ai=%s)", s.id, vehicle.id, s.severity, result.ai.status)
    return _out(s)


@router.get("", response_model=list[DiagnosticSessionBrief])
def history(vehicle_id: int | None = None, severity: str | None = Query(None, pattern="^(low|moderate|high|critical)$"),
            limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    q = select(DiagnosticSession).order_by(DiagnosticSession.created_at.desc(), DiagnosticSession.id.desc()).limit(limit)
    if vehicle_id:
        q = q.where(DiagnosticSession.vehicle_id == vehicle_id)
    if severity:
        q = q.where(DiagnosticSession.severity == severity)
    return [_brief(s) for s in db.scalars(q)]


def _get(db: Session, session_id: int) -> DiagnosticSession:
    s = db.get(DiagnosticSession, session_id)
    if s is None:
        raise HTTPException(404, "Diagnostic session not found")
    return s


@router.get("/{session_id}", response_model=DiagnosticSessionOut)
def get_session(session_id: int, db: Session = Depends(get_db)):
    return _out(_get(db, session_id))


@router.delete("/{session_id}", status_code=204)
def delete_session(session_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, session_id))
    db.commit()
    return Response(status_code=204)


@router.get("/{session_id}/report")
def report(session_id: int, db: Session = Depends(get_db)):
    s = _get(db, session_id)
    pdf = build_report(s.vehicle, s)
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="autosense-report-{s.id}.pdf"'})
