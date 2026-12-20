"""Streamlit frontend: customer chat + admin dashboard + knowledge-base management."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from api import Api, ApiError  # noqa: E402
from styles import CSS  # noqa: E402

st.set_page_config(page_title="AI Support Agent", page_icon="💬", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)

CATEGORY_ICONS = {"Order & Shipping": "📦", "Billing & Payments": "💳", "Returns & Refunds": "↩️",
                  "Technical Support": "🛠️", "Account & Login": "🔑", "Product Information": "🛍️", "General": "💬"}


def hero(title: str, subtitle: str):
    st.markdown(f'<div class="hero"><h2>{title}</h2><p>{subtitle}</p></div>', unsafe_allow_html=True)


def api() -> Api:
    return Api(st.session_state.get("token"))


def logout(message: str | None = None):
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    if message:
        st.session_state["flash"] = message
    st.rerun()


def guarded(fn, *args, **kwargs):
    """Call the backend; show friendly errors; handle expired sessions."""
    try:
        return fn(*args, **kwargs)
    except ApiError as exc:
        if str(exc) == "SESSION_EXPIRED":
            logout("Your session expired. Please log in again.")
        st.error(str(exc))
        return None


# ------------------------------------------------------------------ login
def login_page():
    hero("💬 AI Customer Support", "Instant, document-grounded answers - with human help when needed.")
    if st.session_state.get("flash"):
        st.info(st.session_state.pop("flash"))
    _, mid, _ = st.columns([1, 1.4, 1])
    with mid:
        tab_login, tab_reg = st.tabs(["Log in", "Create account"])
        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email")
                pw = st.text_input("Password", type="password")
                if st.form_submit_button("Log in", use_container_width=True):
                    try:
                        tok = Api().login(email, pw)
                        st.session_state.update(token=tok["access_token"], role=tok["role"])
                        st.session_state["user"] = Api(tok["access_token"]).me()
                        st.rerun()
                    except ApiError as exc:
                        st.error(str(exc))
        with tab_reg:
            with st.form("reg_form"):
                name = st.text_input("Full name")
                email = st.text_input("Email", key="reg_email")
                pw = st.text_input("Password (min 8 characters)", type="password", key="reg_pw")
                if st.form_submit_button("Create customer account", use_container_width=True):
                    try:
                        Api().register(email, name, pw)
                        st.success("Account created. Switch to the Log in tab.")
                    except ApiError as exc:
                        st.error(str(exc))


# ------------------------------------------------------------------ chat
def load_conversation(conv_id):
    msgs = guarded(api().messages, conv_id)
    if msgs is not None:
        st.session_state["conversation_id"] = conv_id
        st.session_state["chat"] = [
            {"id": m["id"], "role": m["role"], "content": m["content"], "sources": m["sources"],
             "grounded": m["grounded"], "category": m["category"]} for m in msgs]


def render_message(m: dict):
    avatar = "🧑" if m["role"] == "user" else "🤖"
    with st.chat_message(m["role"], avatar=avatar):
        st.markdown(m["content"])
        if m["role"] != "assistant":
            return
        if m.get("grounded") is False:
            st.markdown('<span class="badge warn">Escalated to a human agent</span>', unsafe_allow_html=True)
        if m.get("sources"):
            with st.expander(f"📚 Sources ({len(m['sources'])})"):
                for i, s in enumerate(m["sources"], 1):
                    st.markdown(f"**[{i}] {s['title']}**")
                    st.caption(s["snippet"] + ("…" if len(s["snippet"]) >= 260 else ""))
        if m.get("id"):
            key = f"fb_{m['id']}"
            rating = st.feedback("stars", key=key)
            sent = st.session_state.setdefault("fb_sent", {})
            if rating is not None and sent.get(m["id"]) != rating:
                res = guarded(api().feedback, m["id"], rating + 1)
                if res:
                    sent[m["id"]] = rating
                    st.toast("Thanks for your feedback!" + (" A ticket was opened for review." if res["ticket_id"] else ""))


def chat_page():
    hero("Chat with support", "Ask about orders, shipping, returns, billing, products or your account. Any language works.")
    top1, top2 = st.columns([3, 1])
    convs = guarded(api().conversations) or []
    with top1:
        options = {0: "➕ New conversation", **{c["id"]: f"#{c['id']} · {c['title'][:50]}" for c in convs}}
        current = st.session_state.get("conversation_id") or 0
        pick = st.selectbox("Conversation", list(options), index=list(options).index(current) if current in options else 0,
                            format_func=options.get, label_visibility="collapsed")
        if pick != current:
            if pick == 0:
                st.session_state.update(conversation_id=None, chat=[])
            else:
                load_conversation(pick)
            st.rerun()
    with top2:
        if st.button("Talk to a human", use_container_width=True):
            st.session_state["pending"] = "I want to talk to a human agent"

    st.session_state.setdefault("chat", [])
    for m in st.session_state["chat"]:
        render_message(m)
    if not st.session_state["chat"]:
        st.info("👋 Try: *How many days do I have to return a product?* or *Where is my order ORD-1001?*")

    prompt = st.chat_input("Type your question…") or st.session_state.pop("pending", None)
    if prompt:
        st.session_state["chat"].append({"role": "user", "content": prompt})
        with st.chat_message("user", avatar="🧑"):
            st.markdown(prompt)
        with st.chat_message("assistant", avatar="🤖"):
            with st.spinner("Searching the knowledge base and thinking… (the first answer can be slow while the model loads)"):
                out = guarded(api().chat, prompt, st.session_state.get("conversation_id"))
        if out:
            st.session_state["conversation_id"] = out["conversation_id"]
            st.session_state["chat"].append({
                "id": out["message_id"], "role": "assistant", "content": out["answer"],
                "sources": out["sources"], "grounded": out["grounded"], "category": out["category"]})
            if out["ticket_id"]:
                st.toast(f"Ticket #{out['ticket_id']} created")
        else:
            st.session_state["chat"].pop()
        st.rerun()


# ------------------------------------------------------------------ tickets / orders
def tickets_page():
    hero("🎫 Support tickets", "Track your requests or open a new one.")
    with st.expander("➕ Open a new ticket"):
        with st.form("new_ticket"):
            subject = st.text_input("Subject")
            desc = st.text_area("Describe the problem")
            if st.form_submit_button("Submit ticket"):
                t = guarded(api().create_ticket, subject, desc)
                if t:
                    st.success(f"Ticket #{t['id']} created · category {t['category']} · priority {t['priority']}")
    rows = guarded(api().tickets) or []
    if rows:
        df = pd.DataFrame(rows)[["id", "subject", "category", "priority", "status", "admin_note", "created_at"]]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.caption("You have no tickets yet.")


def orders_page():
    hero("📦 My orders", "Tip: ask the chat assistant 'Where is ORD-1001?' for live status.")
    rows = guarded(api().orders) or []
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.caption("No orders found for your account.")


# ------------------------------------------------------------------ admin
def dashboard_page():
    hero("📊 Admin dashboard", "Conversations, tickets, satisfaction and chatbot performance.")
    s = guarded(api().stats)
    if not s:
        return
    c = st.columns(5)
    c[0].metric("Conversations", s["total_conversations"])
    c[1].metric("Resolved", s["resolved_conversations"])
    c[2].metric("Unresolved", s["unresolved_conversations"])
    c[3].metric("Tickets", s["total_tickets"])
    c[4].metric("Avg rating", f"{s['average_rating']} ⭐" if s["average_rating"] else "–",
                help=f"{s['ratings_count']} ratings")

    left, right = st.columns(2)
    with left:
        st.subheader("Conversations per day")
        st.line_chart(pd.DataFrame(s["conversations_per_day"]).set_index("date"))
        st.subheader("Tickets by status")
        if s["tickets_by_status"]:
            st.bar_chart(pd.Series(s["tickets_by_status"], name="tickets"))
        else:
            st.caption("No tickets yet.")
    with right:
        st.subheader("Rating distribution")
        st.bar_chart(pd.Series(s["rating_distribution"], name="ratings"))
        st.subheader("Tickets by category")
        if s["tickets_by_category"]:
            st.bar_chart(pd.Series(s["tickets_by_category"], name="tickets"))
        else:
            st.caption("No tickets yet.")

    p = s["performance"]
    st.subheader("Chatbot performance")
    m = st.columns(4)
    m[0].metric("Assistant replies", p["assistant_replies"])
    m[1].metric("Avg response time", f"{p['avg_response_ms'] / 1000:.1f}s" if p["avg_response_ms"] else "–")
    m[2].metric("Answered from knowledge", f"{p['answered_from_knowledge_pct']}%" if p["answered_from_knowledge_pct"] is not None else "–")
    m[3].metric("Escalation rate", f"{p['escalation_rate_pct']}%" if p["escalation_rate_pct"] is not None else "–")

    a, b = st.columns(2)
    with a:
        st.subheader("Frequently asked questions")
        if s["frequent_questions"]:
            st.dataframe(pd.DataFrame(s["frequent_questions"]), use_container_width=True, hide_index=True)
        else:
            st.caption("No questions yet.")
    with b:
        st.subheader("Most-used documents")
        if s["top_sources"]:
            st.dataframe(pd.DataFrame(s["top_sources"]), use_container_width=True, hide_index=True)
        else:
            st.caption("No document has been cited yet.")


def admin_tickets_page():
    hero("🎫 Ticket management", "Review, prioritise and resolve customer tickets.")
    status = st.selectbox("Filter by status", ["all", "open", "escalated", "in_progress", "resolved", "closed"])
    rows = guarded(api().tickets, None if status == "all" else status) or []
    if not rows:
        st.caption("No tickets match.")
        return
    df = pd.DataFrame(rows)
    st.dataframe(df[["id", "customer_email", "subject", "category", "priority", "status", "created_at"]],
                 use_container_width=True, hide_index=True)
    pick = st.selectbox("Open ticket", [r["id"] for r in rows], format_func=lambda i: f"#{i}")
    t = next(r for r in rows if r["id"] == pick)
    st.markdown(f"**{t['subject']}** · from {t['customer_email']}")
    st.text(t["description"] or "(no description)")
    with st.form("upd"):
        c1, c2 = st.columns(2)
        statuses = ["open", "escalated", "in_progress", "resolved", "closed"]
        prios = ["low", "medium", "high", "urgent"]
        new_status = c1.selectbox("Status", statuses, index=statuses.index(t["status"]))
        new_prio = c2.selectbox("Priority", prios, index=prios.index(t["priority"]))
        note = st.text_area("Internal / customer-visible note", value=t["admin_note"])
        if st.form_submit_button("Save changes"):
            if guarded(api().update_ticket, pick, status=new_status, priority=new_prio, admin_note=note):
                st.success("Ticket updated.")
                st.rerun()


def knowledge_page():
    hero("📚 Knowledge base", "Upload company documents. They are split, embedded and stored in ChromaDB.")
    files = st.file_uploader("Upload PDF, DOCX or TXT", type=["pdf", "docx", "txt"], accept_multiple_files=True)
    if files and st.button("Process uploaded files", type="primary"):
        for f in files:
            with st.spinner(f"Processing {f.name}… (first time downloads the embedding model)"):
                d = guarded(api().upload_document, f.name, f.getvalue())
            if d:
                st.success(f"{d['filename']}: {d['chunk_count']} chunks stored")
    docs = guarded(api().documents) or []
    st.subheader(f"Documents ({len(docs)})")
    for d in docs:
        c1, c2, c3 = st.columns([5, 2, 1])
        c1.markdown(f"**{d['filename']}**")
        c2.caption(f"{d['chunk_count']} chunks · {d['size_bytes'] // 1024 or 1} KB")
        if c3.button("🗑️", key=f"del_{d['id']}", help="Delete"):
            if guarded(api().delete_document, d["id"]) is None:
                st.rerun()
    if not docs:
        st.caption("No documents yet. Upload some, or run `python scripts/ingest_samples.py`.")
    st.subheader("Test retrieval")
    q = st.text_input("Type a customer question to see which chunks are retrieved")
    if q:
        res = guarded(api().test_retrieval, q)
        if res:
            st.caption(f"Chunks are used only when distance ≤ {res['threshold']} (RELEVANCE_MAX_DISTANCE in .env)")
            for r in res["results"]:
                st.markdown(f"{'✅' if r['used'] else '❌'} **{r['filename']}** (distance {r['distance']})")
                st.caption(r["text"])


# ------------------------------------------------------------------ main
def main():
    if "token" not in st.session_state:
        login_page()
        return
    user = st.session_state.get("user", {})
    is_admin = st.session_state.get("role") == "admin"
    with st.sidebar:
        st.markdown("## 💬 Support Agent")
        st.caption(f"{user.get('full_name', '')} · {'Admin' if is_admin else 'Customer'}")
        pages = (["Chat", "Dashboard", "Tickets", "Knowledge base"] if is_admin
                 else ["Chat", "My tickets", "My orders"])
        page = st.radio("Navigate", pages, label_visibility="collapsed")
        st.divider()
        if st.button("Log out", use_container_width=True):
            logout()
    {"Chat": chat_page, "My tickets": tickets_page, "My orders": orders_page, "Dashboard": dashboard_page,
     "Tickets": admin_tickets_page, "Knowledge base": knowledge_page}[page]()


main()
