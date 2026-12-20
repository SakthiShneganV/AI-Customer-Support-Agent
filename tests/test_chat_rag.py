from app import models


def chat(client, headers, msg, conv=None):
    r = client.post("/chat", json={"message": msg, "conversation_id": conv}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_grounded_answer_has_sources(client, kb, customer):
    h = customer()
    out = chat(client, h, "How many days do I have to return a product?")
    assert out["grounded"] and not out["escalated"]
    assert "30 days" in out["answer"]
    assert out["sources"][0]["title"].startswith("returns_refunds.txt")
    assert out["category"] == "Returns & Refunds"


def test_pdf_and_docx_sources(client, kb, customer):
    h = customer()
    pdf = chat(client, h, "How do I reset my password?")
    assert pdf["sources"][0]["title"].startswith("account_billing_faq.pdf (page 1)")
    docx = chat(client, h, "What is the warranty on the earbuds?")
    assert docx["sources"][0]["title"].startswith("product_guide.docx")


def test_unknown_question_escalates_not_hallucinates(client, kb, customer):
    h = customer()
    out = chat(client, h, "Who won the cricket world cup in 2011?")
    assert not out["grounded"] and out["escalated"] and out["sources"] == []
    assert "don't have" in out["answer"] or "couldn't find" in out["answer"]
    tickets = client.get("/tickets", headers=h).json()
    assert len(tickets) == 1 and tickets[0]["status"] == "escalated"
    # a second unknown question in the same conversation does not create a second ticket
    chat(client, h, "Tell me about quantum chromodynamics lattice theory", out["conversation_id"])
    assert len(client.get("/tickets", headers=h).json()) == 1


def test_empty_knowledge_base_escalates(client, customer):
    out = chat(client, customer(), "How many days do I have to return a product?")
    assert out["escalated"] and not out["grounded"]


def test_human_request_creates_high_priority_ticket(client, kb, customer):
    out = chat(client, customer(), "I want to talk to a human agent, my refund is missing")
    assert out["escalated"] and out["ticket_id"]


def test_smalltalk_no_ticket(client, kb, customer):
    h = customer()
    out = chat(client, h, "hello")
    assert out["grounded"] and not out["escalated"]
    assert client.get("/tickets", headers=h).json() == []


def test_multi_turn_history_and_followup(client, kb, customer):
    h = customer()
    first = chat(client, h, "Is shipping free on my order?")
    second = chat(client, h, "and how long does it take?", first["conversation_id"])
    assert second["conversation_id"] == first["conversation_id"]
    msgs = client.get(f"/conversations/{first['conversation_id']}/messages", headers=h).json()
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]
    assert second["grounded"]  # short follow-up was expanded with the previous question
    convs = client.get("/conversations", headers=h).json()
    assert len(convs) == 1


def test_users_cannot_read_each_others_conversations(client, kb, customer):
    a, b = customer("a@example.com"), customer("b@example.com")
    out = chat(client, a, "Is shipping free?")
    assert client.get(f"/conversations/{out['conversation_id']}/messages", headers=b).status_code == 404
    assert client.post("/chat", json={"message": "hi", "conversation_id": out["conversation_id"]},
                       headers=b).status_code == 404


def test_order_lookup_only_own_orders(client, kb, customer, db_session):
    a, b = customer("a@example.com"), customer("b@example.com")
    ua = db_session.query(models.User).filter_by(email="a@example.com").one()
    db_session.add(models.Order(order_code="ORD-1001", user_id=ua.id, item="Buds Pro", status="Shipped",
                                total_inr=2499, eta="25 Dec 2026"))
    db_session.commit()
    mine = chat(client, a, "Where is my order ORD-1001?")
    assert mine["grounded"] and "Shipped" in mine["answer"]
    assert mine["sources"][-1]["type"] == "order"
    assert client.get("/orders", headers=a).json()[0]["order_code"] == "ORD-1001"
    other = chat(client, b, "Where is my order ORD-1001?")
    assert "Shipped" not in other["answer"] and "Buds" not in other["answer"]  # nothing leaks
    assert "No order" in other["answer"] and all(src["type"] != "order" for src in other["sources"])


def test_feedback_upsert_and_low_rating_ticket(client, kb, customer):
    h = customer()
    out = chat(client, h, "Is shipping free?")
    r = client.post("/feedback", json={"message_id": out["message_id"], "rating": 5}, headers=h)
    assert r.status_code == 200 and r.json()["ticket_id"] is None
    r = client.post("/feedback", json={"message_id": out["message_id"], "rating": 1, "comment": "wrong"}, headers=h)
    assert r.json()["ticket_id"] is not None
    assert client.post("/feedback", json={"message_id": out["message_id"], "rating": 9}, headers=h).status_code == 422
    assert client.post("/feedback", json={"message_id": 9999, "rating": 3}, headers=h).status_code == 404
