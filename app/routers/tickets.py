"""Support tickets. Customers see only their own; admins see and manage all."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.deps import get_current_user, require_admin
from app.services import classifier, tickets

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.get("", response_model=list[schemas.TicketOut])
def list_tickets(status: Optional[str] = None, user: models.User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    q = select(models.Ticket).order_by(models.Ticket.id.desc())
    if user.role != "admin":
        q = q.where(models.Ticket.user_id == user.id)
    if status:
        q = q.where(models.Ticket.status == status)
    return [tickets.to_out(t) for t in db.scalars(q.limit(300)).all()]


@router.post("", response_model=schemas.TicketOut, status_code=201)
def create(data: schemas.TicketCreate, user: models.User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    if data.conversation_id is not None:
        conv = db.get(models.Conversation, data.conversation_id)
        if conv is None or conv.user_id != user.id:
            raise HTTPException(404, "Conversation not found")
    text = f"{data.subject}\n{data.description}"
    category = classifier.classify(text)
    t = tickets.create_ticket(db, user, data.subject, data.description, category,
                              classifier.priority(text, category), "open", data.conversation_id)
    return tickets.to_out(t)


@router.patch("/{ticket_id}", response_model=schemas.TicketOut)
def update(ticket_id: int, data: schemas.TicketUpdate, _: models.User = Depends(require_admin),
           db: Session = Depends(get_db)):
    t = db.get(models.Ticket, ticket_id)
    if t is None:
        raise HTTPException(404, "Ticket not found")
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(t, field, value)
    db.commit()
    db.refresh(t)
    return tickets.to_out(t)
