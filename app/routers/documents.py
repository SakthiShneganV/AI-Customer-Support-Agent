"""Knowledge-base management (admin only)."""
import logging

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config, models, schemas
from app.database import get_db
from app.deps import require_admin
from app.services import documents as doc_service
from app.services import rag

logger = logging.getLogger("support_agent")
router = APIRouter(prefix="/documents", tags=["knowledge base"])


@router.get("", response_model=list[schemas.DocumentOut])
def list_documents(_: models.User = Depends(require_admin), db: Session = Depends(get_db)):
    return db.scalars(select(models.Document).order_by(models.Document.uploaded_at.desc())).all()


@router.post("", response_model=schemas.DocumentOut, status_code=201)
def upload(file: UploadFile, admin: models.User = Depends(require_admin), db: Session = Depends(get_db)):
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"File is larger than {config.MAX_UPLOAD_MB} MB")
    try:
        return doc_service.ingest(db, file.filename or "upload", data, uploaded_by=admin.id)
    except doc_service.DocumentError as exc:
        raise HTTPException(400, str(exc))


@router.delete("/{doc_id}", status_code=204)
def delete(doc_id: int, _: models.User = Depends(require_admin), db: Session = Depends(get_db)):
    doc = db.get(models.Document, doc_id)
    if doc is None:
        raise HTTPException(404, "Document not found")
    doc_service.remove(db, doc)


@router.get("/search/test")
def test_retrieval(q: str, _: models.User = Depends(require_admin)):
    """Shows raw retrieval results + distances so you can tune RELEVANCE_MAX_DISTANCE."""
    from app.services import vectorstore
    from app.services.embeddings import get_embedder

    hits = vectorstore.search(get_embedder().embed([q])[0], config.TOP_K)
    return {"threshold": config.RELEVANCE_MAX_DISTANCE,
            "results": [{"filename": h.filename, "page": h.page, "distance": round(h.distance, 3),
                         "used": h.distance <= config.RELEVANCE_MAX_DISTANCE, "text": h.text[:300]} for h in hits]}
