import os
import tempfile

# Test configuration MUST be set before the app is imported.
os.environ["EMBEDDING_BACKEND"] = "hash"
os.environ["LLM_BACKEND"] = "extractive"
os.environ["VECTOR_DIR"] = tempfile.mkdtemp(prefix="vec_")
os.environ["RELEVANCE_MAX_DISTANCE"] = "0.88"
os.environ["DATABASE_URL"] = "sqlite://"

from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app import models, security  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services import documents, vectorstore  # noqa: E402

SAMPLES = Path(__file__).resolve().parent.parent / "data" / "sample_docs"


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, autoflush=False)()
    vectorstore.reset()
    yield session
    session.close()
    vectorstore.reset()


@pytest.fixture()
def client(db_session):
    def _override():
        yield db_session

    app.dependency_overrides[get_db] = _override
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def make_admin(db_session):
    def _make(email="boss@example.com", password="adminpass123"):
        db_session.add(models.User(email=email, full_name="Boss", role="admin",
                                   hashed_password=security.hash_password(password)))
        db_session.commit()
        return email, password
    return _make


def _login(client, email, password):
    r = client.post("/auth/login", data={"username": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def admin_headers(client, make_admin):
    return _login(client, *make_admin())


@pytest.fixture()
def customer(client):
    def _make(email="cust@example.com", password="password123"):
        client.post("/auth/register", json={"email": email, "full_name": "Cust", "password": password})
        return _login(client, email, password)
    return _make


@pytest.fixture()
def kb(db_session):
    """Knowledge base loaded with the 4 sample documents."""
    for p in sorted(SAMPLES.iterdir()):
        documents.ingest(db_session, p.name, p.read_bytes())
    return db_session
