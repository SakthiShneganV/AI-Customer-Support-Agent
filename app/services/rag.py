"""RAG pipeline: retrieve relevant chunks, build a grounded prompt, call the LLM."""
import logging
from dataclasses import dataclass, field

from langchain_core.prompts import PromptTemplate

from app import config
from app.services import vectorstore
from app.services.embeddings import get_embedder
from app.services.llm import get_llm

logger = logging.getLogger("support_agent")

GROUNDED_SYSTEM = (
    "TASK:GROUNDED\n"
    "You are a polite, concise customer support assistant. Answer ONLY with facts found in the CONTEXT "
    "(knowledge-base excerpts and the customer's account data). Never invent policies, prices, dates, "
    "durations or order details. If the CONTEXT does not contain the answer, reply with exactly: NO_ANSWER\n"
    "Reply in the same language as the customer's question. Cite knowledge-base excerpts like [1] or [2]."
)
NO_INFO_SYSTEM = (
    "TASK:NO_INFO\n"
    "You are a polite customer support assistant. You could not find the answer to the customer's question "
    "in the knowledge base. Say sorry in one or two sentences, do NOT guess an answer, and tell the customer "
    "a human support agent has been notified and will follow up. Reply in the same language as the customer."
)
HANDOFF_SYSTEM = (
    "TASK:HANDOFF\n"
    "You are a polite customer support assistant. The customer asked to talk to a human. Confirm in one or "
    "two sentences that a ticket was created and a human agent will contact them. Reply in the customer's language."
)

USER_TEMPLATE = PromptTemplate.from_template(
    "CONTEXT:\n{context}\n\nACCOUNT DATA:\n{account}\n\nCUSTOMER QUESTION:\n{question}"
)


@dataclass
class RagResult:
    answer: str
    grounded: bool
    sources: list[dict] = field(default_factory=list)


def retrieve(query: str) -> list[vectorstore.Hit]:
    """Return only chunks that are close enough to the question."""
    emb = get_embedder().embed([query])[0]
    hits = vectorstore.search(emb, config.TOP_K)
    return [h for h in hits if h.distance <= config.RELEVANCE_MAX_DISTANCE]


def _format_context(hits: list[vectorstore.Hit]) -> str:
    if not hits:
        return "(none)"
    blocks = []
    for i, h in enumerate(hits, 1):
        loc = f"{h.filename}" + (f", page {h.page}" if h.page else "")
        blocks.append(f"[{i}] ({loc})\n{h.text}")
    return "\n\n".join(blocks)


def answer_with_context(question: str, history: list[dict], hits: list[vectorstore.Hit],
                        account_lines: list[str], account_sources: list[dict]) -> RagResult:
    """Ask the LLM to answer from the context. Returns grounded=False when it says NO_ANSWER."""
    user_msg = USER_TEMPLATE.format(
        context=_format_context(hits),
        account="\n".join(account_lines) if account_lines else "(none)",
        question=question,
    )
    messages = [{"role": "system", "content": GROUNDED_SYSTEM}, *history, {"role": "user", "content": user_msg}]
    answer = get_llm().generate(messages).strip()
    if not answer or answer.upper().startswith("NO_ANSWER"):
        return RagResult(answer="", grounded=False)
    sources = [
        {"title": h.filename + (f" (page {h.page})" if h.page else ""), "snippet": h.text[:260],
         "distance": round(h.distance, 3), "type": "document"}
        for h in hits
    ] + account_sources
    return RagResult(answer=answer, grounded=True, sources=sources)


def notice(kind: str, question: str) -> str:
    """Generate a polite 'no info' / 'human handoff' message in the customer's language."""
    system = NO_INFO_SYSTEM if kind == "no_info" else HANDOFF_SYSTEM
    try:
        return get_llm().generate([{"role": "system", "content": system}, {"role": "user", "content": question}])
    except Exception:
        logger.exception("LLM notice failed; using static text")
        if kind == "no_info":
            return ("I'm sorry, I couldn't find that in our knowledge base. "
                    "A human support agent has been notified and will follow up.")
        return "I've created a ticket and a human support agent will contact you soon."
