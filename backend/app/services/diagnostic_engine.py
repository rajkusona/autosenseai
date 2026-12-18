"""Diagnostic analysis pipeline.

1. Look up submitted OBD-II codes in the local dataset (verified; unknown codes are never guessed).
2. Retrieve matching troubleshooting articles from the local knowledge base.
3. Derive severity, safety warnings and inspection steps deterministically from (1) and (2).
4. Ask the local LLM ONLY for clearly labelled, unverified hypotheses over the retrieved context.
5. Sanitize the LLM output (cap confidence, strip unsupported OBD codes) and attach uncertainty text.
"""
import json
import logging
import re

from app.models import Vehicle
from app.schemas import (AiHypothesis, AiStatus, DiagnosticRequest, DiagnosticResult, KnowledgeMatch,
                         PossibleCause, VerifiedCode)
from app.services import knowledge as kb
from app.services.llm import LlmUnavailable, get_llm

log = logging.getLogger("autosense.diagnostics")

SEV_ORDER = {"low": 0, "moderate": 1, "high": 2, "critical": 3}
DISCLAIMER = ("This is a preliminary, automated analysis and NOT a confirmed mechanical diagnosis. "
              "Verified items come from a local reference dataset; AI hypotheses are unverified. "
              "Have a qualified technician inspect the vehicle before repairing or replacing parts.")

RED_FLAGS: list[tuple[re.Pattern, str, str]] = [
    (re.compile(r"\b(no|lost|lose|losing|failed|failing|without)\s+(brakes?|braking)\b|brake\s+(failure|fail)|brakes?\s+(not working|gone|fail)|pedal\s+(goes|sinks?|to)\s+(to\s+)?the\s+floor", re.I),
     "critical", "Reported loss or reduction of braking ability."),
    (re.compile(r"\b(fire|flames?|burning smell|smoke from (the )?(engine|hood|bonnet))\b", re.I),
     "critical", "Reported fire, flames, burning smell or engine-bay smoke."),
    (re.compile(r"\b(steering)\s+(lock(ed|s)?|failure|gone|lost)|lost\s+steering", re.I),
     "critical", "Reported loss of steering control."),
    (re.compile(r"overheat|temperature (gauge )?(is )?(in the )?red|boiling|steam", re.I),
     "critical", "Reported overheating or steam."),
    (re.compile(r"\bfuel\s+(leak|leaking|smell|odou?r)|smell(s)?\s+(of\s+)?(fuel|gas|petrol)", re.I),
     "high", "Fuel leak or fuel smell reported (fire risk)."),
    (re.compile(r"oil\s+(pressure\s+)?(light|warning)|low oil pressure", re.I),
     "critical", "Oil pressure warning reported."),
    (re.compile(r"flashing\s+(check\s+engine|engine|mil)|(check engine|mil)\s+light\s+(is\s+)?(flashing|blinking)", re.I),
     "high", "Flashing check-engine light indicates active misfire."),
    (re.compile(r"\bstall(s|ed|ing)?\b.*\b(driving|highway|traffic|moving)\b|\b(while driving|on the highway)\b.*\bstall", re.I),
     "high", "Stalling while driving reported."),
    (re.compile(r"\b(airbag|srs)\b", re.I), "high", "Airbag/SRS warning reported."),
]


def _max_sev(a: str, b: str) -> str:
    return a if SEV_ORDER[a] >= SEV_ORDER[b] else b


def _dedupe(items: list[str], limit: int | None = None) -> list[str]:
    seen, out = set(), []
    for i in items:
        k = i.strip().lower()
        if i.strip() and k not in seen:
            seen.add(k)
            out.append(i.strip())
    return out[:limit] if limit else out


def vehicle_label(v: Vehicle) -> str:
    return f"{v.year} {v.manufacturer} {v.model}"


def _build_prompt(vehicle: Vehicle, req: DiagnosticRequest, findings: list[VerifiedCode],
                  matches: list[KnowledgeMatch], odometer: int) -> list[dict]:
    ctx = {
        "vehicle": {"label": vehicle_label(vehicle), "fuel_type": vehicle.fuel_type, "transmission": vehicle.transmission,
                    "engine_capacity_cc": vehicle.engine_capacity_cc, "odometer_km": odometer},
        "reported_symptoms": req.symptoms or None,
        "additional_observations": req.observations,
        "verified_obd_codes": [
            {"code": f.code, "definition": f.title, "system": f.system} if f.status == "verified"
            else {"code": f.code, "definition": "NOT IN LOCAL DATASET - meaning unknown"} for f in findings],
        "verified_reference_articles": [{"title": m.title, "summary": m.summary, "common_causes": m.causes[:5]} for m in matches],
    }
    system = (
        "You are the reasoning module of AutoSense AI, an automotive diagnostic ASSISTANT. "
        "You produce PRELIMINARY hypotheses only; you never confirm a diagnosis.\n"
        "Rules:\n"
        "- Use only the provided context. Do NOT invent OBD-II code meanings, part numbers, torque values, "
        "service intervals or manufacturer specifications.\n"
        "- If a code is marked NOT IN LOCAL DATASET, do not state what it means.\n"
        "- Hypotheses must be plausible given the symptoms/codes and clearly uncertain. Never use words like 'confirmed' or 'definitely'.\n"
        "- Prefer simple, commonly seen causes first. Keep each reasoning to one or two sentences.\n"
        "- Respond with ONE JSON object only, with keys: "
        '"summary" (2-3 sentence plain-language overview that states it is preliminary), '
        '"hypotheses" (array of at most 4 objects with "cause", "reasoning", "confidence" in low|medium|high), '
        '"follow_up_questions" (array of at most 3 short questions that would help narrow the cause).'
    )
    return [{"role": "system", "content": system},
            {"role": "user", "content": "Context (JSON):\n" + json.dumps(ctx, ensure_ascii=False)}]


def _clean_text(text: str, allowed_codes: set[str]) -> str | None:
    """Return text, or None if it references OBD codes the user never supplied (possible invented definitions)."""
    if any(c not in allowed_codes for c in kb.extract_codes(text)):
        return None
    return text.strip()


def _parse_llm(raw: str, allowed_codes: set[str]) -> tuple[str | None, list[AiHypothesis], list[str]] | None:
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            return None
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        if not m:
            return None
        try:
            data = json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
    summary = data.get("summary")
    summary = _clean_text(str(summary), allowed_codes) if summary else None
    hyps: list[AiHypothesis] = []
    for h in (data.get("hypotheses") or [])[:4]:
        if not isinstance(h, dict) or not h.get("cause"):
            continue
        cause = _clean_text(str(h["cause"])[:200], allowed_codes)
        reasoning = _clean_text(str(h.get("reasoning", ""))[:400], allowed_codes)
        if cause is None or reasoning is None:
            continue
        conf = str(h.get("confidence", "low")).lower()
        conf = "medium" if conf == "high" else conf  # AI output is never presented as high-confidence
        hyps.append(AiHypothesis(cause=cause, reasoning=reasoning, confidence=conf if conf in ("low", "medium") else "low"))
    qs = [str(q)[:160] for q in (data.get("follow_up_questions") or [])[:3] if q]
    return summary, hyps, qs


def analyze(vehicle: Vehicle, req: DiagnosticRequest) -> DiagnosticResult:
    odometer = req.odometer_km if req.odometer_km is not None else vehicle.odometer_km
    text = " ".join(filter(None, [req.symptoms, req.observations]))

    # 1. verified OBD lookups
    findings: list[VerifiedCode] = []
    for code in req.codes:
        entry = kb.lookup_code(code)
        if entry:
            findings.append(VerifiedCode(status="verified", **{k: entry.get(k) for k in
                            ("code", "title", "system", "severity", "symptoms", "causes", "inspection", "safety")}))
        else:
            findings.append(VerifiedCode(code=code, status="not_in_dataset", note=(
                "This code is not in the local OBD-II dataset (it may be manufacturer-specific). "
                "No definition is provided rather than guessing; consult the manufacturer's service information or a technician.")))

    # 2. knowledge retrieval (text + verified code context)
    query = text + " " + " ".join(f"{f.title} {f.system}" for f in findings if f.status == "verified")
    matches = [KnowledgeMatch(id=a["id"], title=a["title"], summary=a["summary"], severity=a["severity"],
                              causes=a["causes"], inspection=a["inspection"], safety=a.get("safety") or None, score=s)
               for a, s in kb.search_kb(query, limit=3)]

    # 3. deterministic severity / safety / steps
    severity, reasons = "low", []
    for f in findings:
        if f.status == "verified":
            severity = _max_sev(severity, f.severity)
            if f.severity in ("high", "critical"):
                reasons.append(f"{f.code} is rated {f.severity} in the reference dataset.")
    for m in matches[:2]:
        if SEV_ORDER[m.severity] >= 2:
            severity = _max_sev(severity, m.severity)
            reasons.append(f"Symptoms match '{m.title}' (typical severity: {m.severity}).")
    for pat, sev, why in RED_FLAGS:
        if pat.search(text):
            severity = _max_sev(severity, sev)
            reasons.append(why)
    if any(f.status == "not_in_dataset" for f in findings) and SEV_ORDER[severity] < 1:
        severity = "moderate"
        reasons.append("An unrecognized code was entered; severity cannot be assessed confidently.")
    if not reasons:
        reasons.append("No high-risk indicators found in the submitted information.")

    causes: list[PossibleCause] = []
    for f in findings:
        for c in f.causes:
            causes.append(PossibleCause(cause=c, source="obd_dataset", evidence=f"Listed as a common cause for {f.code}: {f.title}"))
    for m in matches:
        for c in m.causes[:4]:
            causes.append(PossibleCause(cause=c, source="knowledge_base", evidence=f"Commonly associated with: {m.title}"))
    seen, uniq_causes = set(), []
    for c in causes:
        if c.cause.lower() not in seen:
            seen.add(c.cause.lower())
            uniq_causes.append(c)

    warnings = _dedupe([f.safety for f in findings if f.safety] + [m.safety for m in matches if m.safety])
    for pat, sev, why in RED_FLAGS:
        if sev == "critical" and pat.search(text):
            warnings.append(f"{why} Do not continue driving until the vehicle has been checked by a professional.")
    warnings = _dedupe(warnings)
    steps = _dedupe([s for f in findings for s in f.inspection] + [s for m in matches for s in m.inspection], limit=10)
    if SEV_ORDER[severity] >= 2:
        steps.append("Arrange a professional inspection soon; do not rely on this analysis alone.")
    elif not steps:
        steps.append("Note when the issue occurs (cold/hot, speed, load) and have a technician scan the vehicle.")

    # 4. LLM hypotheses (clearly separated, unverified)
    llm = get_llm()
    summary, hyps, qs = None, [], []
    ai = AiStatus(mode=llm.mode, model=llm.model, status="ok", message="AI hypotheses generated locally and are unverified.")
    try:
        reply = llm.chat(_build_prompt(vehicle, req, findings, matches, odometer), json_mode=True)
        parsed = _parse_llm(reply.text, set(req.codes))
        if parsed is None:
            ai.status, ai.message = "invalid_output", "The local model returned output that could not be parsed; showing verified information only."
            log.warning("LLM returned unparseable output")
        else:
            summary, hyps, qs = parsed
            if llm.mode == "mock":
                ai.status, ai.message = "mock", "MOCK MODE: canned test output, not a real AI analysis."
    except LlmUnavailable as e:
        ai.status = "unavailable"
        ai.message = f"Local AI is unavailable ({e}). Showing verified reference information only."
        log.warning("LLM unavailable during diagnostics: %s", e)

    # 5. uncertainty
    unc = ["Many different faults can produce the same symptoms, so the causes above are possibilities, not findings."]
    if not findings:
        unc.append("No OBD-II codes were provided, which makes the analysis less specific. Scanning the vehicle is recommended.")
    if not matches and not any(f.status == "verified" for f in findings):
        unc.append("No matching reference information was found locally, so no verified causes can be offered.")
    if any(f.status == "not_in_dataset" for f in findings):
        unc.append("At least one entered code is not in the local dataset and was not interpreted.")
    if ai.status != "ok":
        unc.append("AI-generated hypotheses are unavailable or not real AI output in this run.")
    if vehicle.fuel_type == "electric" and any(w in text.lower() for w in ("spark", "oil", "exhaust")):
        unc.append("This is an electric vehicle; some reference items for combustion engines may not apply.")
    if SEV_ORDER[severity] >= 2:
        unc.append("Given the potential severity, professional inspection is strongly recommended.")
    else:
        unc.append("If symptoms persist or worsen, seek professional inspection.")

    return DiagnosticResult(
        severity=severity, severity_reasons=_dedupe(reasons), verified_findings=findings, knowledge_matches=matches,
        possible_causes=uniq_causes[:12], ai_hypotheses=hyps, ai_summary=summary, follow_up_questions=qs,
        inspection_steps=steps, safety_warnings=warnings, uncertainty=" ".join(unc), disclaimer=DISCLAIMER, ai=ai)
