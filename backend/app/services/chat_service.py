"""AI Mechanic Assistant: conversation memory + retrieval-grounded prompting."""
import json
import logging
from collections.abc import Iterator
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Conversation, Message, Vehicle
from app.schemas import ChatRequest, ChatSource
from app.services import knowledge as kb
from app.services.diagnostic_engine import vehicle_label
from app.services.llm import LlmUnavailable, get_llm

log = logging.getLogger("autosense.chat")

SYSTEM_PROMPT = (
    "You are the AutoSense AI Mechanic Assistant. You help drivers understand vehicle problems in plain language.\n"
    "Rules you must follow:\n"
    "1. Facts about OBD-II codes may ONLY come from the 'VERIFIED REFERENCE' section below. If a code is not listed there, say you "
    "do not have a verified definition for it and suggest checking manufacturer information or a technician. Never invent a code meaning.\n"
    "2. Do NOT invent manufacturer specifications, torque values, part numbers, service intervals, capacities or prices. "
    "If asked, say they vary by vehicle and point to the owner's manual or a technician.\n"
    "3. Anything not in the verified reference is general knowledge: label it as general guidance, not verified.\n"
    "4. Never state a confirmed diagnosis. Use language like 'could be', 'commonly caused by'. Explain uncertainty briefly.\n"
    "5. For brakes, steering, fuel leaks, overheating, oil pressure, airbags or smoke, give a clear safety warning and recommend professional inspection.\n"
    "6. Use the conversation history for follow-up questions. Ask one or two clarifying questions when helpful.\n"
    "7. Keep answers concise and well organised (short paragraphs or bullets)."
)

FALLBACK_INTRO = ("The local AI model is currently unavailable, so I can't generate a conversational answer. "
                  "Here is verified reference information that matches your question:")


@dataclass
class Prepared:
    conversation: Conversation
    llm_messages: list[dict]
    sources: list[ChatSource]
    fallback_text: str
    fresh: bool = False
    reference_found: bool = field(default=False)


def _reference(message: str, previous_user: str | None) -> tuple[str, list[ChatSource], str]:
    parts: list[str] = []
    sources: list[ChatSource] = []
    fb: list[str] = []
    for code in kb.extract_codes(message + " " + (previous_user or "")):
        e = kb.lookup_code(code)
        if e:
            parts.append(f"OBD-II {code}: {e['title']} (system: {e['system']}). Common symptoms: {'; '.join(e['symptoms']) or 'n/a'}. "
                         f"Common causes: {'; '.join(e['causes']) or 'n/a'}. Inspection: {'; '.join(e['inspection'])}.")
            sources.append(ChatSource(kind="obd_dataset", id=code, title=e["title"]))
            fb.append(f"**{code}** - {e['title']}\n  - Common causes: {'; '.join(e['causes'])}\n  - Suggested inspection: {'; '.join(e['inspection'])}")
        elif code in kb.extract_codes(message):
            parts.append(f"OBD-II {code}: NOT IN LOCAL DATASET. No verified definition available.")
            fb.append(f"**{code}** - not in the local dataset, so no verified definition is available.")
    query = message if len(kb.tokenize(message)) >= 4 or not previous_user else f"{previous_user} {message}"
    for a, _ in kb.search_kb(query, limit=2):
        parts.append(f"Article '{a['title']}': {a['summary']} Common causes: {'; '.join(a['causes'])}. "
                     f"Inspection: {'; '.join(a['inspection'])}. Safety: {a.get('safety') or 'none noted'}.")
        sources.append(ChatSource(kind="knowledge_base", id=a["id"], title=a["title"]))
        fb.append(f"**{a['title']}** - {a['summary']}\n  - Common causes: {'; '.join(a['causes'])}\n  - Suggested inspection: {'; '.join(a['inspection'])}"
                  + (f"\n  - Safety: {a['safety']}" if a.get("safety") else ""))
    text = "\n".join(f"- {p}" for p in parts) if parts else "No matching verified reference was found for this question."
    fallback = (FALLBACK_INTRO + "\n\n" + "\n\n".join(fb)) if fb else (
        "The local AI model is currently unavailable and no verified reference matches your question. "
        "Please start Ollama (see the README) or consult a qualified technician.")
    return text, sources, fallback


def prepare(db: Session, req: ChatRequest) -> Prepared:
    s = get_settings()
    fresh = False
    if req.vehicle_id and db.get(Vehicle, req.vehicle_id) is None:
        raise LookupError("Vehicle not found")
    if req.conversation_id:
        conv = db.get(Conversation, req.conversation_id)
        if conv is None:
            raise LookupError("Conversation not found")
    else:
        conv = Conversation(vehicle_id=req.vehicle_id, title=req.message[:60])
        db.add(conv)
        db.flush()
        fresh = True
    vehicle_id = req.vehicle_id or conv.vehicle_id
    if req.vehicle_id and conv.vehicle_id != req.vehicle_id:
        conv.vehicle_id = req.vehicle_id
    vehicle = db.get(Vehicle, vehicle_id) if vehicle_id else None
    if req.vehicle_id and vehicle is None:
        raise LookupError("Vehicle not found")

    history = list(conv.messages)[-s.chat_history_window:]
    prev_user = next((m.content for m in reversed(history) if m.role == "user"), None)
    ref_text, sources, fallback = _reference(req.message, prev_user)

    system = SYSTEM_PROMPT + "\n\nVERIFIED REFERENCE (local curated data):\n" + ref_text
    if vehicle:
        system += (f"\n\nUSER VEHICLE: {vehicle_label(vehicle)}, {vehicle.fuel_type}, {vehicle.transmission}, "
                   f"{vehicle.engine_capacity_cc or 'n/a'} cc, {vehicle.odometer_km:,} km.")
    msgs = [{"role": "system", "content": system}]
    msgs += [{"role": m.role, "content": m.content} for m in history]
    msgs.append({"role": "user", "content": req.message})

    db.add(Message(conversation_id=conv.id, role="user", content=req.message))
    db.commit()
    return Prepared(conv, msgs, sources, fallback, fresh, bool(sources))


def save_reply(db: Session, conv_id: int, text: str, mode: str, sources: list[ChatSource]) -> Message:
    m = Message(conversation_id=conv_id, role="assistant", content=text, ai_mode=mode,
                sources=[s.model_dump() for s in sources])
    db.add(m)
    db.commit()
    db.refresh(m)
    return m


def reply(db: Session, req: ChatRequest) -> tuple[Prepared, Message, dict]:
    p = prepare(db, req)
    llm = get_llm()
    try:
        out = llm.chat(p.llm_messages)
        text, mode, status, msg = out.text.strip(), llm.mode, "mock" if llm.mode == "mock" else "ok", "Generated locally."
    except LlmUnavailable as e:
        log.warning("LLM unavailable in chat: %s", e)
        text, mode, status, msg = p.fallback_text, "fallback", "unavailable", str(e)
    m = save_reply(db, p.conversation.id, text, mode, p.sources)
    return p, m, {"mode": llm.mode, "model": llm.model, "status": status, "message": msg}


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def stream_reply(p: Prepared) -> Iterator[str]:
    """Server-sent events: meta -> token* -> done. Opens its own DB session (request session may be closed)."""
    from app.database import SessionLocal
    llm = get_llm()
    yield sse("meta", {"conversation_id": p.conversation.id, "sources": [s.model_dump() for s in p.sources],
                       "ai": {"mode": llm.mode, "model": llm.model}})
    chunks: list[str] = []
    status, msg, mode = "mock" if llm.mode == "mock" else "ok", "Generated locally.", llm.mode
    try:
        for tok in llm.stream(p.llm_messages):
            chunks.append(tok)
            yield sse("token", {"t": tok})
    except LlmUnavailable as e:
        log.warning("LLM unavailable while streaming: %s", e)
        if not chunks:
            chunks, status, msg, mode = [p.fallback_text], "unavailable", str(e), "fallback"
            yield sse("token", {"t": p.fallback_text})
        else:
            status, msg = "interrupted", "The AI response was interrupted."
    with SessionLocal() as db:
        m = save_reply(db, p.conversation.id, "".join(chunks).strip(), mode, p.sources)
        yield sse("done", {"message_id": m.id, "status": status, "message": msg})
