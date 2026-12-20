"""Document ingestion: extract text (PDF/DOCX/TXT) -> chunk -> embed -> store in ChromaDB."""
import io
import logging
import os

from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config, models
from app.services import vectorstore
from app.services.embeddings import get_embedder

logger = logging.getLogger("support_agent")
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class DocumentError(ValueError):
    """Raised for problems the uploader can fix (bad type, empty file, ...)."""


def extract_pages(filename: str, data: bytes) -> list[tuple[int | None, str]]:
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentError(f"Unsupported file type '{ext}'. Use PDF, DOCX or TXT.")
    if not data:
        raise DocumentError("The file is empty.")
    try:
        if ext == ".txt":
            return [(None, data.decode("utf-8", errors="replace"))]
        if ext == ".docx":
            from docx import Document as DocxDocument

            doc = DocxDocument(io.BytesIO(data))
            parts = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    parts.append(" | ".join(cell.text.strip() for cell in row.cells))
            return [(None, "\n".join(parts))]
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise DocumentError("Password-protected PDFs are not supported.")
        return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    except DocumentError:
        raise
    except Exception as exc:  # corrupt files etc.
        logger.exception("Could not read %s", filename)
        raise DocumentError(f"Could not read the file ({type(exc).__name__}). Is it corrupted?") from exc


def split_pages(pages: list[tuple[int | None, str]]) -> list[dict]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE, chunk_overlap=config.CHUNK_OVERLAP
    )
    chunks = []
    for page, text in pages:
        for piece in splitter.split_text(text.strip()):
            if piece.strip():
                chunks.append({"text": piece.strip(), "page": page})
    return chunks


def ingest(db: Session, filename: str, data: bytes, uploaded_by: int | None = None) -> models.Document:
    filename = os.path.basename(filename)
    chunks = split_pages(extract_pages(filename, data))
    if not chunks:
        raise DocumentError("No readable text found (scanned/image-only PDFs need OCR, which is not included).")

    existing = db.scalar(select(models.Document).where(models.Document.filename == filename))
    if existing:  # re-upload replaces the old version
        vectorstore.delete_document(existing.id)
        db.delete(existing)
        db.flush()

    embeddings = get_embedder().embed([c["text"] for c in chunks])
    doc = models.Document(
        filename=filename,
        file_type=os.path.splitext(filename)[1].lower().lstrip("."),
        size_bytes=len(data),
        chunk_count=len(chunks),
        uploaded_by=uploaded_by,
    )
    db.add(doc)
    db.flush()  # get doc.id
    try:
        vectorstore.add_chunks(doc.id, filename, chunks, embeddings)
    except Exception:
        db.rollback()
        raise
    db.commit()
    db.refresh(doc)
    logger.info("Ingested %s: %d chunks", filename, len(chunks))
    return doc


def remove(db: Session, doc: models.Document) -> None:
    vectorstore.delete_document(doc.id)
    db.delete(doc)
    db.commit()
