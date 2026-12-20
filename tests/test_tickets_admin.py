def test_ticket_lifecycle(client, admin_headers, customer):
    h = customer()
    r = client.post("/tickets", json={"subject": "Refund not received", "description": "Item returned 10 days ago"}, headers=h)
    assert r.status_code == 201
    t = r.json()
    assert t["category"] == "Returns & Refunds" and t["priority"] == "high" and t["status"] == "open"
    # customer cannot update; admin can
    assert client.patch(f"/tickets/{t['id']}", json={"status": "resolved"}, headers=h).status_code == 403
    r = client.patch(f"/tickets/{t['id']}", json={"status": "in_progress", "admin_note": "Checking with bank"},
                     headers=admin_headers)
    assert r.json()["status"] == "in_progress" and r.json()["admin_note"] == "Checking with bank"
    assert client.patch(f"/tickets/{t['id']}", json={"status": "bogus"}, headers=admin_headers).status_code == 422
    assert client.patch("/tickets/999", json={"status": "closed"}, headers=admin_headers).status_code == 404


def test_ticket_visibility(client, admin_headers, customer):
    a, b = customer("a@example.com"), customer("b@example.com")
    client.post("/tickets", json={"subject": "Problem A"}, headers=a)
    client.post("/tickets", json={"subject": "Problem B"}, headers=b)
    assert [t["subject"] for t in client.get("/tickets", headers=a).json()] == ["Problem A"]
    assert len(client.get("/tickets", headers=admin_headers).json()) == 2
    assert len(client.get("/tickets?status=closed", headers=admin_headers).json()) == 0


def test_dashboard_stats(client, kb, admin_headers, customer):
    h = customer()
    ok = client.post("/chat", json={"message": "How many days do I have to return a product?"}, headers=h).json()
    client.post("/chat", json={"message": "Who won the cricket world cup in 2011?"}, headers=h)
    client.post("/feedback", json={"message_id": ok["message_id"], "rating": 4}, headers=h)
    assert client.get("/admin/stats", headers=h).status_code == 403
    s = client.get("/admin/stats", headers=admin_headers).json()
    assert s["total_conversations"] == 2
    assert s["resolved_conversations"] == 1 and s["unresolved_conversations"] == 1
    assert s["total_tickets"] == 1 and s["average_rating"] == 4.0
    assert s["performance"]["answered_from_knowledge_pct"] == 50.0
    assert s["top_sources"][0]["document"] == "returns_refunds.txt"
    assert len(s["conversations_per_day"]) == 14
    assert s["frequent_questions"][0]["count"] == 1
