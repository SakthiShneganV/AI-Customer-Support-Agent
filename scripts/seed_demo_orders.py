"""Add 3 demo orders to a customer who has already registered (so order tracking can be tried).
Usage: python scripts/seed_demo_orders.py"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app import models  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402

Base.metadata.create_all(bind=engine)
email = input("Customer email (must already be registered): ").strip().lower()
now = datetime.now(timezone.utc)
DEMO = [
    ("ORD-1001", "ShopEase Buds Pro (black)", "Shipped", 2499, (now + timedelta(days=2)).strftime("%d %b %Y"), 3),
    ("ORD-1002", "ShopEase Smartwatch S2", "Processing", 4999, (now + timedelta(days=5)).strftime("%d %b %Y"), 1),
    ("ORD-1003", "ShopEase Home Speaker Mini", "Delivered", 1799, "Delivered", 9),
]
with SessionLocal() as db:
    user = db.scalar(select(models.User).where(models.User.email == email))
    if not user:
        sys.exit("No such user. Register in the app first.")
    for code, item, status, total, eta, days_ago in DEMO:
        if db.scalar(select(models.Order).where(models.Order.order_code == code)):
            print(f"{code} already exists, skipping.")
            continue
        db.add(models.Order(order_code=code, user_id=user.id, item=item, status=status, total_inr=total,
                            eta=eta, placed_at=now - timedelta(days=days_ago)))
        print(f"Added {code}")
    db.commit()
