"""Maintenance reminders, recurring-problem tracking and vehicle health summaries.

Maintenance intervals here are GENERIC rules of thumb, not manufacturer specifications.
The UI and PDF always tell users to follow their owner's manual.
"""
from collections import defaultdict
from datetime import date, datetime, timezone

from app.models import DiagnosticSession, Vehicle
from app.schemas import MaintenanceItem, RecurringProblem, VehicleHealth
from app.services import knowledge as kb
from app.services.diagnostic_engine import vehicle_label

# task, interval_km, interval_months, applies(vehicle)
_ICE = lambda v: v.fuel_type != "electric"  # noqa: E731
_ALL = lambda v: True  # noqa: E731
GENERIC_TASKS = [
    ("Engine oil & filter", 10000, 12, _ICE),
    ("Tire rotation & pressure check", 10000, 6, _ALL),
    ("Brake pads & rotors inspection", 20000, 12, _ALL),
    ("Brake fluid check", None, 24, _ALL),
    ("Coolant level & condition check", None, 12, _ICE),
    ("Engine air filter", 20000, 24, _ICE),
    ("Cabin air filter", 15000, 12, _ALL),
    ("12V battery test", None, 12, _ALL),
    ("Spark plug inspection", 40000, 48, lambda v: v.fuel_type in ("petrol", "lpg", "cng", "hybrid")),
    ("Transmission fluid inspection", 60000, 48, lambda v: v.transmission != "manual" and v.fuel_type != "electric"),
    ("Battery health & software check (EV/hybrid)", None, 12, lambda v: v.fuel_type in ("electric", "hybrid")),
]
SEV_PENALTY = {"critical": 25, "high": 15, "moderate": 7, "low": 2}
RECENT_DAYS = 90


def _months_between(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + (b.month - a.month) - (1 if b.day < a.day else 0)


def maintenance_for(vehicle: Vehicle, today: date | None = None) -> list[MaintenanceItem]:
    today = today or date.today()
    latest: dict[str, object] = {}
    for rec in vehicle.services:  # newest first
        latest.setdefault(rec.task.lower(), rec)
    items: list[MaintenanceItem] = []
    for task, km_int, mo_int, applies in GENERIC_TASKS:
        if not applies(vehicle):
            continue
        rec = latest.get(task.lower())
        base = dict(task=task, vehicle_id=vehicle.id, vehicle_label=vehicle_label(vehicle))
        interval_txt = " / ".join(filter(None, [f"{km_int:,} km" if km_int else None, f"{mo_int} months"]))
        if rec is None:
            items.append(MaintenanceItem(status="no_record", detail=f"No service logged. Generic guide: every {interval_txt}.", **base))
            continue
        km_since = max(0, vehicle.odometer_km - rec.odometer_km)
        mo_since = max(0, _months_between(rec.service_date, today))
        ratios = [mo_since / mo_int] + ([km_since / km_int] if km_int else [])
        r = max(ratios)
        status = "overdue" if r >= 1 else "due_soon" if r >= 0.85 else "ok"
        detail = f"{km_since:,} km and {mo_since} months since last service (generic guide: {interval_txt})."
        items.append(MaintenanceItem(status=status, detail=detail, last_service=rec.service_date,
                                     last_odometer_km=rec.odometer_km, **base))
    return items


def recurring_for(sessions: list[DiagnosticSession]) -> list[RecurringProblem]:
    groups: dict[tuple[str, str], list[datetime]] = defaultdict(list)
    for s in sessions:
        for c in s.codes:
            groups[("code", c)].append(s.created_at)
        for t in s.topics:
            groups[("topic", t)].append(s.created_at)
    out = []
    for (kind, key), dates in groups.items():
        if len(dates) < 2:
            continue
        if kind == "code":
            e = kb.lookup_code(key)
            label = f"{key}: {e['title']}" if e else f"{key} (not in local dataset)"
        else:
            a = kb.get_article(key)
            label = a["title"] if a else key
        out.append(RecurringProblem(key=key, label=label, kind=kind, occurrences=len(dates),
                                    first_seen=min(dates), last_seen=max(dates)))
    return sorted(out, key=lambda r: (-r.occurrences, r.label))


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def health_for(vehicle: Vehicle) -> VehicleHealth:
    sessions = list(vehicle.sessions)
    now = datetime.now(timezone.utc)
    recent = [s for s in sessions if (now - _aware(s.created_at)).days <= RECENT_DAYS]
    recurring = recurring_for(sessions)
    maint = maintenance_for(vehicle)
    overdue = [m for m in maint if m.status == "overdue"]

    penalty = sum(SEV_PENALTY[s.severity] for s in recent)
    penalty = min(penalty, 60) + min(5 * len(recurring), 15) + min(5 * len(overdue), 15)
    score = max(0, 100 - penalty)
    label = "good" if score >= 80 else "fair" if score >= 60 else "attention" if score >= 40 else "poor"
    high_recent = [s for s in recent if s.severity in ("high", "critical")]

    recs: list[str] = []
    for r in recurring[:3]:
        recs.append(f"'{r.label}' has come up {r.occurrences} times. Repeated issues can point to an underlying cause; mention this history to a technician.")
    for m in overdue[:4]:
        recs.append(f"{m.task} looks overdue by the generic guide. Check your owner's manual for the correct interval.")
    if high_recent:
        recs.append(f"{len(high_recent)} high or critical severity session(s) in the last {RECENT_DAYS} days. Confirm they were inspected by a professional.")
    if not sessions:
        recs.append("No diagnostic sessions yet. Run a diagnosis if you notice any symptoms or warning lights.")
    if not recs:
        recs.append("No concerns found in the recorded data. Keep following the owner's manual service schedule.")

    return VehicleHealth(
        vehicle_id=vehicle.id, vehicle_label=vehicle_label(vehicle), health_score=score, health_label=label,
        score_basis=(f"Indicative score: starts at 100; deducts for diagnostic sessions in the last {RECENT_DAYS} days "
                     "(by severity), recurring problems and overdue maintenance. Not a mechanical assessment."),
        sessions_total=len(sessions), open_high_severity=len(high_recent), recurring=recurring,
        maintenance=maint, recommendations=recs,
        last_session_at=_aware(sessions[0].created_at) if sessions else None)
