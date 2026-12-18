from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Conversation
from app.schemas import AiStatus, ChatRequest, ChatResponse, ConversationDetail, ConversationOut, MessageOut
from app.services import chat_service

router = APIRouter(prefix="/api", tags=["assistant"])


def _prepare(db: Session, body: ChatRequest):
    try:
        return chat_service.prepare(db, body)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, db: Session = Depends(get_db)):
    try:
        p, msg, ai = chat_service.reply(db, body)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    return ChatResponse(conversation_id=p.conversation.id, reply=MessageOut.model_validate(msg), ai=AiStatus(**ai))


@router.post("/chat/stream")
def chat_stream(body: ChatRequest, db: Session = Depends(get_db)):
    p = _prepare(db, body)
    return StreamingResponse(chat_service.stream_reply(p), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/conversations", response_model=list[ConversationOut])
def conversations(db: Session = Depends(get_db)):
    return db.scalars(select(Conversation).order_by(Conversation.id.desc()).limit(50)).all()


@router.get("/conversations/{cid}", response_model=ConversationDetail)
def conversation(cid: int, db: Session = Depends(get_db)):
    c = db.get(Conversation, cid)
    if c is None:
        raise HTTPException(404, "Conversation not found")
    return c


@router.delete("/conversations/{cid}", status_code=204)
def delete_conversation(cid: int, db: Session = Depends(get_db)):
    c = db.get(Conversation, cid)
    if c is None:
        raise HTTPException(404, "Conversation not found")
    db.delete(c)
    db.commit()
    return Response(status_code=204)
