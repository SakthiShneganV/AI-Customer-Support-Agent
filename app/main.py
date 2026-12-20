"""FastAPI application entry point."""
import logging

from fastapi import FastAPI

from app import config
from app.database import Base, engine
from app.routers import admin, auth, chat, documents, orders, tickets

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI Customer Support Agent", version="1.0.0")
for r in (auth.router, chat.router, tickets.router, documents.router, orders.router, admin.router):
    app.include_router(r)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "llm_backend": config.LLM_BACKEND, "embedding_backend": config.EMBEDDING_BACKEND}
