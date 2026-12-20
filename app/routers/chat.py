"""Chat, conversation history and feedback endpoints."""
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.deps import get_current_user
from app.services import chat_service, classifier, tickets

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=schemas.ChatOut)
def chat(data: schemas.ChatIn, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    return chat_service.handle_chat(db, user, data.message, data.conversation_id)


@router.get("/conversations", response_model=list[schemas.ConversationOut])
def list_conversations(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(models.Conversation).where(models.Conversation.user_id == user.id)
                      .order_by(models.Conversation.updated_at.desc()).limit(50)).all()


@router.get("/conversations/{conversation_id}/messages", response_model=list[schemas.MessageOut])
def conversation_messages(conversation_id: int, user: models.User = Depends(get_current_user),
                          db: Session = Depends(get_db)):
    conv = db.get(models.Conversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    rows = db.scalars(select(models.Message).where(models.Message.conversation_id == conv.id)
                      .order_by(models.Message.id)).all()
    return [{"id": m.id, "role": m.role, "content": m.content, "sources": json.loads(m.sources_json or "[]"),
             "category": m.category, "grounded": m.grounded, "created_at": m.created_at} for m in rows]


@router.post("/feedback")
def feedback(data: schemas.FeedbackIn, user: models.User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    msg = db.get(models.Message, data.message_id)
    conv = db.get(models.Conversation, msg.conversation_id) if msg else None
    if msg is None or msg.role != "assistant" or conv.user_id != user.id:
        raise HTTPException(404, "Message not found")
    fb = db.scalar(select(models.Feedback).where(models.Feedback.message_id == msg.id,
                                                  models.Feedback.user_id == user.id))
    if fb:
        fb.rating, fb.comment = data.rating, data.comment
    else:
        db.add(models.Feedback(message_id=msg.id, user_id=user.id, rating=data.rating, comment=data.comment))
    db.commit()

    ticket_id = None
    if data.rating <= 2 and tickets.open_ticket_for_conversation(db, conv.id) is None:
        category = msg.category or "General"
        t = tickets.create_ticket(
            db, user, subject=f"Low rating: {conv.title}"[:100],
            description=f"Customer rated an answer {data.rating}/5. Comment: {data.comment or '-'}",
            category=category, priority="medium", status="escalated", conversation_id=conv.id)
        conv.status = "escalated"
        db.commit()
        ticket_id = t.id
    return {"ok": True, "ticket_id": ticket_id}
