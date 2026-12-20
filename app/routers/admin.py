"""Admin dashboard numbers."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.deps import require_admin
from app.services import stats

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/stats")
def dashboard(_: models.User = Depends(require_admin), db: Session = Depends(get_db)):
    return stats.dashboard(db)


@router.get("/ping")
def ping(user: models.User = Depends(require_admin)):
    return {"message": f"Hello admin {user.full_name}"}
