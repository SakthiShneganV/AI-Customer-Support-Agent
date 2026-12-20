"""Create (or promote) an admin account. Usage: python scripts/create_admin.py
The password is typed in the terminal (hidden) and never stored in any file."""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app import models, security  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402

Base.metadata.create_all(bind=engine)

email = input("Admin email: ").strip().lower()
name = input("Admin full name: ").strip() or "Admin"
password = getpass.getpass("Admin password (min 8 chars): ")
if len(password) < 8:
    sys.exit("Password too short.")

with SessionLocal() as db:
    user = db.scalar(select(models.User).where(models.User.email == email))
    if user:
        user.role = "admin"
        user.hashed_password = security.hash_password(password)
        print("Existing user promoted to admin.")
    else:
        db.add(models.User(email=email, full_name=name, role="admin",
                           hashed_password=security.hash_password(password)))
        print("Admin created.")
    db.commit()
