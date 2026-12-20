"""Load the sample knowledge-base documents in data/sample_docs into the vector database.
The first run downloads the embedding model (~470 MB). Usage: python scripts/ingest_samples.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.services import documents  # noqa: E402

Base.metadata.create_all(bind=engine)
with SessionLocal() as db:
    for path in sorted((ROOT / "data" / "sample_docs").iterdir()):
        if path.suffix.lower() in documents.ALLOWED_EXTENSIONS:
            doc = documents.ingest(db, path.name, path.read_bytes())
            print(f"Ingested {doc.filename}: {doc.chunk_count} chunks")
