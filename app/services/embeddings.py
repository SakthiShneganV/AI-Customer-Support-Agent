"""Embedding models. Default: multilingual Sentence-Transformers model from Hugging Face.
'hash' is a tiny offline embedder used only by the automated tests."""
import hashlib
import logging
import re
import threading
from functools import lru_cache

from app import config

logger = logging.getLogger("support_agent")
HASH_DIM = 384
_STOP = set(
    "the a an is are was were do does did i me my to of how what many much can you in on for and or "
    "have has it be am we our your with this that there at as by from if so but not no".split()
)


class HashEmbedder:
    """Bag-of-words hashing embedder (deterministic, no downloads). For tests only."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for text in texts:
            vec = [0.0] * HASH_DIM
            for tok in re.findall(r"\w+", text.lower()):
                if tok in _STOP:
                    continue
                if len(tok) > 3 and tok.endswith("s"):
                    tok = tok[:-1]
                idx = int(hashlib.md5(tok.encode()).hexdigest(), 16) % HASH_DIM
                vec[idx] += 1.0
            norm = sum(v * v for v in vec) ** 0.5
            if norm == 0:
                vec[0], norm = 1.0, 1.0
            out.append([v / norm for v in vec])
        return out


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer  # lazy: heavy import

        logger.info("Loading embedding model %s (first run downloads it)...", model_name)
        self.model = SentenceTransformer(model_name)
        self._lock = threading.Lock()

    def embed(self, texts: list[str]) -> list[list[float]]:
        with self._lock:
            vectors = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return vectors.tolist()


@lru_cache(maxsize=1)
def get_embedder():
    if config.EMBEDDING_BACKEND == "hash":
        return HashEmbedder()
    return SentenceTransformerEmbedder(config.EMBEDDING_MODEL)
