"""ChromaDB wrapper (persistent, cosine distance)."""
import threading
from dataclasses import dataclass
from typing import Optional

import chromadb
from chromadb.config import Settings

from app import config

_client = None
_lock = threading.Lock()
COLLECTION = "knowledge_base"


@dataclass
class Hit:
    text: str
    filename: str
    page: Optional[int]
    doc_id: int
    distance: float


def _collection():
    global _client
    with _lock:
        if _client is None:
            _client = chromadb.PersistentClient(
                path=config.VECTOR_DIR, settings=Settings(anonymized_telemetry=False)
            )
        return _client.get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})


def add_chunks(doc_id: int, filename: str, chunks: list[dict], embeddings: list[list[float]]) -> None:
    col = _collection()
    col.add(
        ids=[f"{doc_id}-{i}" for i in range(len(chunks))],
        documents=[c["text"] for c in chunks],
        embeddings=embeddings,
        metadatas=[{"doc_id": doc_id, "filename": filename, "page": c["page"] or 0} for c in chunks],
    )


def delete_document(doc_id: int) -> None:
    _collection().delete(where={"doc_id": doc_id})


def count() -> int:
    return _collection().count()


def search(query_embedding: list[float], k: int) -> list[Hit]:
    col = _collection()
    n = col.count()
    if n == 0:
        return []
    res = col.query(query_embeddings=[query_embedding], n_results=min(k, n))
    hits = []
    for text, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        hits.append(
            Hit(text=text, filename=meta["filename"], page=meta["page"] or None,
                doc_id=meta["doc_id"], distance=float(dist))
        )
    return hits


def reset() -> None:
    """Delete everything in the knowledge base (used by tests)."""
    col = _collection()
    existing = col.get()["ids"]
    if existing:
        col.delete(ids=existing)
