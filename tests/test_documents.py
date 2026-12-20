import io

import pytest

from app.services import documents, vectorstore
from app.services.embeddings import get_embedder
from tests.conftest import SAMPLES


def test_extract_all_sample_types():
    for p in SAMPLES.iterdir():
        pages = documents.extract_pages(p.name, p.read_bytes())
        assert any(text.strip() for _, text in pages), p.name


def test_pdf_has_page_numbers():
    pages = documents.extract_pages("x.pdf", (SAMPLES / "account_billing_faq.pdf").read_bytes())
    assert [n for n, _ in pages] == [1, 2]


def test_rejects_bad_files():
    with pytest.raises(documents.DocumentError):
        documents.extract_pages("virus.exe", b"abc")
    with pytest.raises(documents.DocumentError):
        documents.extract_pages("empty.txt", b"")
    with pytest.raises(documents.DocumentError):
        documents.extract_pages("broken.pdf", b"not a pdf")


def test_chunks_are_bounded():
    chunks = documents.split_pages([(None, "word " * 2000)])
    assert len(chunks) > 5 and all(len(c["text"]) <= 800 for c in chunks)


def test_ingest_and_retrieve(kb):
    emb = get_embedder().embed(["How many days do I have to return a product?"])[0]
    hits = vectorstore.search(emb, 3)
    assert hits[0].filename == "returns_refunds.txt"


def test_reupload_replaces_not_duplicates(kb):
    before = vectorstore.count()
    documents.ingest(kb, "returns_refunds.txt", (SAMPLES / "returns_refunds.txt").read_bytes())
    assert vectorstore.count() == before


def test_upload_endpoint_admin_only(client, admin_headers, customer):
    files = {"file": ("note.txt", io.BytesIO(b"Our office is open 9 to 5 on weekdays."), "text/plain")}
    assert client.post("/documents", files=files, headers=customer()).status_code == 403
    files = {"file": ("note.txt", io.BytesIO(b"Our office is open 9 to 5 on weekdays."), "text/plain")}
    r = client.post("/documents", files=files, headers=admin_headers)
    assert r.status_code == 201 and r.json()["chunk_count"] == 1
    assert len(client.get("/documents", headers=admin_headers).json()) == 1
    bad = client.post("/documents", files={"file": ("a.exe", io.BytesIO(b"x"), "application/octet-stream")},
                      headers=admin_headers)
    assert bad.status_code == 400
    assert client.delete(f"/documents/{r.json()['id']}", headers=admin_headers).status_code == 204
    assert vectorstore.count() == 0
