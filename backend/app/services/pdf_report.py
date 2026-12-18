"""PDF diagnostic report (ReportLab, fully offline)."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models import DiagnosticSession, Vehicle
from app.schemas import DiagnosticResult

SEV_COLOR = {"low": "#16a34a", "moderate": "#ca8a04", "high": "#ea580c", "critical": "#dc2626"}
NAVY, CYAN = colors.HexColor("#0b1220"), colors.HexColor("#0891b2")


def _p(text, style) -> Paragraph:
    return Paragraph(escape(str(text)), style)


def build_report(vehicle: Vehicle, session: DiagnosticSession) -> bytes:
    r = DiagnosticResult.model_validate(session.result)
    ss = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=ss["BodyText"], fontSize=9.5, leading=13)
    small = ParagraphStyle("small", parent=body, fontSize=8, textColor=colors.HexColor("#475569"))
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12.5, textColor=CYAN, spaceBefore=10, spaceAfter=4)
    title = ParagraphStyle("title", parent=ss["Title"], fontSize=20, textColor=NAVY, alignment=0, spaceAfter=2)

    def bullets(items: list[str]):
        if not items:
            return _p("None.", body)
        return ListFlowable([ListItem(_p(i, body), leftIndent=10) for i in items], bulletType="bullet", start="•", leftIndent=12)

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"AutoSense AI Diagnostic Report #{session.id}", author="AutoSense AI")
    s: list = [_p("AutoSense AI - Diagnostic Report", title),
               _p(f"Report #{session.id} | Generated from session dated {session.created_at:%Y-%m-%d %H:%M} UTC", small), Spacer(1, 6)]

    cap = f"{vehicle.engine_capacity_cc} cc" if vehicle.engine_capacity_cc else "n/a"
    rows = [["Vehicle", f"{vehicle.year} {vehicle.manufacturer} {vehicle.model}"],
            ["Fuel / Transmission", f"{vehicle.fuel_type.title()} / {vehicle.transmission.upper() if vehicle.transmission in ('cvt', 'dct') else vehicle.transmission.title()}"],
            ["Engine capacity", cap], ["Odometer at session", f"{session.odometer_km:,} km"]]
    t = Table([[_p(a, body), _p(b, body)] for a, b in rows], colWidths=[45 * mm, 125 * mm])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                           ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9"))]))
    s += [_p("Vehicle details", h2), t]

    sev = Paragraph(f'Overall severity: <font color="{SEV_COLOR[r.severity]}"><b>{r.severity.upper()}</b></font> '
                    "(rule-based, from reference data and reported symptoms)", body)
    s += [_p("Reported information", h2), _p(f"Symptoms: {session.symptoms or 'None entered'}", body),
          _p(f"Additional observations: {session.observations or 'None'}", body),
          _p("OBD-II codes entered: " + (", ".join(session.codes) or "None"), body), Spacer(1, 4), sev,
          bullets(r.severity_reasons)]

    s.append(_p("Verified findings (local reference dataset)", h2))
    if r.verified_findings:
        for f in r.verified_findings:
            if f.status == "verified":
                s.append(_p(f"{f.code} - {f.title} [{f.system}; typical severity {f.severity}]", body))
            else:
                s.append(_p(f"{f.code} - not in local dataset; no definition provided. {f.note or ''}", body))
    else:
        s.append(_p("No OBD-II codes were entered.", body))
    for m in r.knowledge_matches:
        s.append(_p(f"Matched reference topic: {m.title} - {m.summary}", body))

    s += [_p("Possible causes (general, unconfirmed)", h2), bullets([f"{c.cause}  ({'OBD dataset' if c.source == 'obd_dataset' else 'knowledge base'})" for c in r.possible_causes])]
    s.append(_p("AI-generated hypotheses (UNVERIFIED)", h2))
    if r.ai.status in ("ok", "mock") and (r.ai_hypotheses or r.ai_summary):
        label = "MOCK MODE test output - " if r.ai.mode == "mock" else ""
        s.append(_p(f"{label}Generated locally by {r.ai.model}. These are hypotheses, not findings.", small))
        if r.ai_summary:
            s.append(_p(r.ai_summary, body))
        s.append(bullets([f"{h.cause} - {h.reasoning} (confidence: {h.confidence})" for h in r.ai_hypotheses]))
    else:
        s.append(_p(r.ai.message, body))

    s += [_p("Recommended inspection steps", h2), bullets(r.inspection_steps),
          _p("Safety warnings", h2), bullets(r.safety_warnings or ["No specific safety warnings were triggered. Stop driving if the vehicle feels unsafe."]),
          _p("Uncertainty", h2), _p(r.uncertainty, body), Spacer(1, 10)]
    box = Table([[_p(r.disclaimer, body)]], colWidths=[170 * mm])
    box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#dc2626")), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fef2f2")),
                             ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    s.append(box)

    def footer(c, d):
        c.saveState()
        c.setFont("Helvetica", 7.5)
        c.setFillColor(colors.HexColor("#64748b"))
        c.drawString(18 * mm, 9 * mm, "AutoSense AI - preliminary analysis, not a confirmed mechanical diagnosis.")
        c.drawRightString(A4[0] - 18 * mm, 9 * mm, f"Page {d.page}")
        c.restoreState()

    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
