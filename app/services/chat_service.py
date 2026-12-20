"""Orchestrates one chat turn: classify -> retrieve -> answer -> escalate -> save."""
import json
import logging
import re
import time
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config, models
from app.services import classifier, rag, tickets
from app.services.llm import LLMError

logger = logging.getLogger("support_agent")
GREETING = ("Hello! 👋 I'm your support assistant. Ask me about orders, shipping, returns, billing, "
            "products or your account.")


def _get_conversation(db: Session, user: models.User, conversation_id: Optional[int], first_text: str):
    if conversation_id is None:
        conv = models.Conversation(user_id=user.id, title=first_text[:60])
        db.add(conv)
        db.commit()
        db.refresh(conv)
        return conv
    conv = db.get(models.Conversation, conversation_id)
    if conv is None or conv.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    return conv


def _history(db: Session, conv: models.Conversation) -> list[dict]:
    rows = db.scalars(
        select(models.Message).where(models.Message.conversation_id == conv.id)
        .order_by(models.Message.id.desc()).limit(config.HISTORY_TURNS * 2)
    ).all()
    return [{"role": m.role, "content": m.content} for m in reversed(rows)]


def _retrieval_query(text: str, history: list[dict]) -> str:
    """Short follow-ups ('and for refunds?') borrow the previous user question for better retrieval."""
    if len(text.split()) < 6:
        prev = [m["content"] for m in history if m["role"] == "user"]
        if prev:
            return f"{prev[-1]} {text}"
    return text


def _account_context(db: Session, user: models.User, text: str, category: str):
    """Order-related assistance: look up the customer's OWN orders only."""
    lines, sources = [], []
    codes = classifier.order_codes(text)
    orders = []
    if codes:
        for code in codes:
            o = db.scalar(select(models.Order).where(models.Order.order_code == code,
                                                     models.Order.user_id == user.id))
            if o:
                orders.append(o)
            else:
                lines.append(f"No order with ID {code} exists on this customer's account.")
    elif category == "Order & Shipping":
        orders = db.scalars(select(models.Order).where(models.Order.user_id == user.id)
                            .order_by(models.Order.id.desc()).limit(3)).all()
    for o in orders:
        line = (f"Order {o.order_code}: {o.item}; status {o.status}; total INR {o.total_inr:,.0f}; "
                f"estimated delivery {o.eta or 'not available'}.")
        lines.append(line)
        sources.append({"title": f"Your order {o.order_code}", "snippet": line, "distance": None, "type": "order"})
    return lines, sources


def handle_chat(db: Session, user: models.User, text: str, conversation_id: Optional[int]) -> dict:
    started = time.perf_counter()
    text = text.strip()
    conv = _get_conversation(db, user, conversation_id, text)
    history = _history(db, conv)
    category = classifier.classify(text)

    db.add(models.Message(conversation_id=conv.id, role="user", content=text, category=category))
    db.commit()

    answer, sources, grounded, escalate, kind = "", [], True, False, None

    if classifier.is_smalltalk(text):
        answer, category = GREETING, "General"
    elif classifier.wants_human(text):
        escalate, grounded, kind = True, False, "handoff"
        answer = rag.notice("handoff", text)
    else:
        try:
            hits = rag.retrieve(_retrieval_query(text, history))
            account_lines, account_sources = _account_context(db, user, text, category)
            result = None
            if hits or account_lines:
                result = rag.answer_with_context(text, history, hits, account_lines, account_sources)
            if result and result.grounded:
                answer, sources = result.answer, result.sources
            else:
                escalate, grounded, kind = True, False, "no_info"
                answer = rag.notice("no_info", text)
        except LLMError as exc:
            logger.error("LLM problem: %s", exc)
            raise HTTPException(503, f"The AI model is unavailable: {exc}")

    ticket = None
    if escalate:
        ticket = tickets.open_ticket_for_conversation(db, conv.id)
        if ticket is None:
            reason = "Customer asked for a human agent" if kind == "handoff" else "No answer found in the knowledge base"
            ticket = tickets.create_ticket(
                db, user, subject=text[:100], description=f"{reason}.\n\nCustomer message: {text}",
                category=category, priority=classifier.priority(text, category),
                status="escalated", conversation_id=conv.id)

    latency = int((time.perf_counter() - started) * 1000)
    msg = models.Message(conversation_id=conv.id, role="assistant", content=answer,
                         sources_json=json.dumps(sources), category=category, grounded=grounded,
                         latency_ms=latency)
    db.add(msg)
    if escalate:
        conv.status = "escalated"
    elif conv.status != "escalated":
        conv.status = "resolved"
    db.commit()
    db.refresh(msg)
    return {"conversation_id": conv.id, "message_id": msg.id, "answer": answer, "sources": sources,
            "category": category, "grounded": grounded, "escalated": escalate,
            "ticket_id": ticket.id if ticket else None}
