# AI Customer Support Agent (LLM + RAG + Hugging Face)

A complete, working support system: customers chat with an AI that answers **only from your uploaded
documents** (with source references), tickets are created and escalated automatically, and admins get a
dashboard and a knowledge-base manager.

| Layer | Technology |
|---|---|
| Frontend | Streamlit (sidebar navigation, chat UI, charts) |
| Backend | FastAPI + JWT auth (customer / admin roles) |
| LLM | Hugging Face model: local `Qwen2.5-1.5B-Instruct` (default) or Hugging Face Inference API |
| Embeddings | Sentence-Transformers `paraphrase-multilingual-MiniLM-L12-v2` (50+ languages) |
| RAG | LangChain (text splitter + prompt templates), ChromaDB vector store |
| Database | SQLite (users, conversations, tickets, feedback, documents, orders) |

## How the RAG pipeline works
1. Admin uploads PDF / DOCX / TXT -> text extracted (PDF keeps page numbers)
2. Text split into ~800-character chunks (120 overlap)
3. Each chunk embedded with Sentence-Transformers -> stored in ChromaDB
4. Customer asks a question -> question embedded -> top 4 chunks retrieved
5. Chunks farther than `RELEVANCE_MAX_DISTANCE` are discarded (this is the anti-hallucination gate)
6. LLM gets ONLY the relevant chunks (+ the customer's own order data if an order ID is mentioned)
   with strict rules: answer from context, cite [1], reply in the customer's language, else say `NO_ANSWER`
7. No relevant chunk, or `NO_ANSWER` -> the bot says it doesn't know, and a ticket is created with status `escalated`
8. Answer is shown with expandable **Sources** (file, page, snippet)

Other behaviour: multi-turn history (last 4 turns, short follow-ups reuse the previous question for retrieval),
auto category + priority for tickets, "Talk to a human" button, star ratings (1-2 stars auto-opens a ticket),
order lookup restricted to the logged-in customer's own orders.

## Setup on Windows 11 + VS Code
1. Install **Python 3.10-3.12** from python.org (tick *Add python.exe to PATH*).
2. Unzip, open the folder in VS Code (File > Open Folder), open a terminal (Ctrl+`) -> PowerShell.
3. `python -m venv .venv`
4. `.venv\Scripts\Activate.ps1`  (if blocked: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`)
5. `pip install -r requirements.txt`   (large: PyTorch etc. - allow 5-15 minutes)
6. `copy .env.example .env`
7. `python scripts/generate_secret.py` -> paste the output after `SECRET_KEY=` in `.env`
8. `python -m pytest -q` -> expect **32 passed** (uses a tiny fake embedder, no downloads)
9. `python scripts/create_admin.py` -> type your admin email + password (hidden)
10. `python scripts/ingest_samples.py` -> loads the 4 sample documents (first run downloads the ~470 MB embedding model)
11. Terminal 1: double-click `start_backend.bat` (or `uvicorn app.main:app --port 8000`)
12. Terminal 2: double-click `start_frontend.bat` (or `streamlit run frontend/streamlit_app.py`) -> http://localhost:8501

The **first chat answer downloads the LLM (~3 GB) and loads it**, so expect a few minutes once. After that,
answers take a few seconds to tens of seconds on CPU.

### Try it
- Create a customer account (Create account tab), log in, ask: *How many days do I have to return a product?*
- Ask in Tamil/Hindi/Spanish - retrieval is multilingual and the bot answers in your language.
- Ask something not in the documents (*Who won the 2011 cricket world cup?*) -> "I don't have that" + ticket.
- Demo orders: `python scripts/seed_demo_orders.py` (enter your customer's email), then ask *Where is ORD-1001?*
- Log in as admin: Dashboard, Tickets, Knowledge base (upload, delete, **Test retrieval**).

## Choosing the LLM (`.env`)
| `LLM_BACKEND` | What it does | Notes |
|---|---|---|
| `local` (default) | Runs `LLM_MODEL` on your PC | No key, private. Needs ~4-7 GB free RAM for the 1.5B model. Too heavy? set `LLM_MODEL=Qwen/Qwen2.5-0.5B-Instruct` (faster, weaker). |
| `hf_api` | Hugging Face Inference API | Put your token in `.env` as `HF_TOKEN=...` yourself (never paste it in chat or commit `.env`). Set `HF_API_MODEL`. |
| `extractive` | No AI, quotes the best passage | For quick checks of the pipeline. |

## Tuning accuracy
- **`RELEVANCE_MAX_DISTANCE`** (default 0.65): lower = stricter (more "I don't know"), higher = more lenient.
  Use Admin > Knowledge base > **Test retrieval**: type real customer questions, see each chunk's distance
  and whether it was used, then adjust the value in `.env` and restart the backend.
- `CHUNK_SIZE`, `CHUNK_OVERLAP`, `TOP_K` also in `.env`.

## Project layout
```
app/            FastAPI backend (routers/ = endpoints, services/ = RAG, LLM, tickets, stats)
frontend/       Streamlit app (streamlit_app.py, api.py, styles.py)
scripts/        create_admin, ingest_samples, seed_demo_orders, generate_secret
data/sample_docs/  4 sample documents (TXT, DOCX, PDF) for the fictional shop "ShopEase"
tests/          32 automated tests
```

## Troubleshooting
- *"Cannot reach the backend"* -> start the backend first.
- *503 "AI model is unavailable"* -> read the message; usually the model is still downloading or `HF_TOKEN` is missing.
- *Scanned/image-only PDF* -> rejected with a clear message (OCR is not included).
- Switching the embedding model later? Delete `data/vectorstore` and re-upload documents (vectors are model-specific).
- To use PostgreSQL: `pip install psycopg2-binary` and set `DATABASE_URL=postgresql://user:pass@localhost/dbname`.

## Known limitations
- Ticket category/priority use keyword rules (English). Other languages are classed as "General".
- Local CPU model answers can be slow, and small models sometimes ignore the "cite sources" instruction;
  the **Sources** panel is always built from the retrieved chunks, independent of the model's wording.
- Customer-facing ticket notes are shown in the ticket table; there is no email/WhatsApp notification.
