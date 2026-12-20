"""Numbers for the admin dashboard."""
import json
import re
from collections import Counter
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models


def _norm(q: str) -> str:
    return re.sub(r"[^\w\s]", "", q.lower()).strip()


def dashboard(db: Session) -> dict:
    total_conv = db.scalar(select(func.count(models.Conversation.id))) or 0
    resolved = db.scalar(select(func.count(models.Conversation.id)).where(models.Conversation.status == "resolved")) or 0

    ticket_rows = db.execute(select(models.Ticket.status, func.count()).group_by(models.Ticket.status)).all()
    tickets_by_status = {s: c for s, c in ticket_rows}
    prio_rows = db.execute(select(models.Ticket.priority, func.count()).group_by(models.Ticket.priority)).all()
    cat_rows = db.execute(select(models.Ticket.category, func.count()).group_by(models.Ticket.category)).all()

    ratings = db.execute(select(models.Feedback.rating, func.count()).group_by(models.Feedback.rating)).all()
    rating_dist = {r: c for r, c in ratings}
    rated = sum(rating_dist.values())
    avg_rating = round(sum(r * c for r, c in rating_dist.items()) / rated, 2) if rated else None

    ai_msgs = db.scalars(select(models.Message).where(models.Message.role == "assistant")
                         .order_by(models.Message.id.desc()).limit(2000)).all()
    latencies = [m.latency_ms for m in ai_msgs if m.latency_ms is not None]
    graded = [m for m in ai_msgs if m.grounded is not None]
    grounded_rate = round(100 * sum(1 for m in graded if m.grounded) / len(graded), 1) if graded else None
    src_counter = Counter()
    for m in ai_msgs:
        for s in json.loads(m.sources_json or "[]"):
            if s.get("type") == "document":
                src_counter[s["title"].split(" (page")[0]] += 1

    user_msgs = db.scalars(select(models.Message.content).where(models.Message.role == "user")
                           .order_by(models.Message.id.desc()).limit(2000)).all()
    faq = Counter(_norm(q) for q in user_msgs if len(_norm(q).split()) >= 3)

    since = date.today() - timedelta(days=13)
    per_day = Counter(c.created_at.date() for c in db.scalars(select(models.Conversation)).all()
                      if c.created_at.date() >= since)
    daily = [{"date": (since + timedelta(days=i)).isoformat(), "conversations": per_day.get(since + timedelta(days=i), 0)}
             for i in range(14)]

    return {
        "total_conversations": total_conv,
        "resolved_conversations": resolved,
        "unresolved_conversations": total_conv - resolved,
        "total_tickets": sum(tickets_by_status.values()),
        "tickets_by_status": tickets_by_status,
        "tickets_by_priority": {p: c for p, c in prio_rows},
        "tickets_by_category": {k: c for k, c in cat_rows},
        "average_rating": avg_rating,
        "ratings_count": rated,
        "rating_distribution": {str(i): rating_dist.get(i, 0) for i in range(1, 6)},
        "frequent_questions": [{"question": q, "count": c} for q, c in faq.most_common(8)],
        "top_sources": [{"document": d, "times_used": c} for d, c in src_counter.most_common(5)],
        "performance": {
            "assistant_replies": len(ai_msgs),
            "avg_response_ms": int(sum(latencies) / len(latencies)) if latencies else None,
            "answered_from_knowledge_pct": grounded_rate,
            "escalation_rate_pct": round(100 - grounded_rate, 1) if grounded_rate is not None else None,
        },
        "conversations_per_day": daily,
    }
