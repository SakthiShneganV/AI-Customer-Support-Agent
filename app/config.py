"""Central configuration. Values come from environment variables / .env file."""
import logging
import os

from dotenv import load_dotenv

load_dotenv()
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")  # keep ChromaDB from sending usage data
logger = logging.getLogger("support_agent")


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, default))


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./support_agent.db")
SECRET_KEY = os.getenv("SECRET_KEY", "")
ACCESS_TOKEN_EXPIRE_MINUTES = _int("ACCESS_TOKEN_EXPIRE_MINUTES", 480)
ALGORITHM = "HS256"

if not SECRET_KEY or SECRET_KEY == "change-me":
    logger.warning("SECRET_KEY not set - using an insecure development key. Fix this in .env!")
    SECRET_KEY = "insecure-development-key-please-change-me-0123456789"

# LLM
LLM_BACKEND = os.getenv("LLM_BACKEND", "local")  # local | hf_api | extractive
LLM_MODEL = os.getenv("LLM_MODEL", "Qwen/Qwen2.5-1.5B-Instruct")
HF_API_MODEL = os.getenv("HF_API_MODEL", "Qwen/Qwen2.5-7B-Instruct")
HF_TOKEN = os.getenv("HF_TOKEN", "")
MAX_NEW_TOKENS = _int("MAX_NEW_TOKENS", 350)

# Embeddings / vector store
EMBEDDING_BACKEND = os.getenv("EMBEDDING_BACKEND", "sentence_transformers")  # or "hash" (tests)
EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)
VECTOR_DIR = os.getenv("VECTOR_DIR", "data/vectorstore")
CHUNK_SIZE = _int("CHUNK_SIZE", 800)
CHUNK_OVERLAP = _int("CHUNK_OVERLAP", 120)
TOP_K = _int("TOP_K", 4)
RELEVANCE_MAX_DISTANCE = float(os.getenv("RELEVANCE_MAX_DISTANCE", "0.65"))
MAX_UPLOAD_MB = _int("MAX_UPLOAD_MB", 10)
HISTORY_TURNS = _int("HISTORY_TURNS", 4)

# ChromaDB's telemetry client has a harmless bug that logs scary errors even when telemetry is off.
logging.getLogger("chromadb.telemetry.product.posthog").setLevel(logging.CRITICAL)
