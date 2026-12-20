"""Ticket helpers."""
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models

OPEN_STATES = ("open", "in_progress", "escalated")


def create_ticket(db: Session, user: models.User, subject: str, description: str, category: str,
                  priority: str, status: str = "open", conversation_id: Optional[int] = None) -> models.Ticket:
    ticket = models.Ticket(user_id=user.id, conversation_id=conversation_id, subject=subject[:200],
                           description=description, category=category, priority=priority, status=status)
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


def open_ticket_for_conversation(db: Session, conversation_id: int) -> Optional[models.Ticket]:
    return db.scalar(
        select(models.Ticket).where(models.Ticket.conversation_id == conversation_id,
                                    models.Ticket.status.in_(OPEN_STATES))
    )


def to_out(t: models.Ticket) -> dict:
    return {
        "id": t.id, "customer_email": t.user.email, "conversation_id": t.conversation_id,
        "subject": t.subject, "description": t.description, "category": t.category,
        "priority": t.priority, "status": t.status, "admin_note": t.admin_note,
        "created_at": t.created_at, "updated_at": t.updated_at,
    }
