from app.services import classifier as c


def test_categories():
    assert c.classify("Where is my order? tracking please") == "Order & Shipping"
    assert c.classify("I want a refund, the item is damaged") == "Returns & Refunds"
    assert c.classify("I forgot my password and can't login") == "Account & Login"
    assert c.classify("my earbuds will not pair over bluetooth") == "Technical Support"
    assert c.classify("blah blah") == "General"


def test_priority():
    assert c.priority("I was charged twice!", "Billing & Payments") == "urgent"
    assert c.priority("I want a refund now", "Returns & Refunds") == "high"
    assert c.priority("What colours does it come in?", "Product Information") == "low"
    assert c.priority("How do I change my address", "Order & Shipping") == "medium"


def test_helpers():
    assert c.is_smalltalk("Hello!") and not c.is_smalltalk("hello where is my order")
    assert c.wants_human("I want to talk to a human agent")
    assert c.wants_human("please connect me with a manager")
    assert not c.wants_human("what does a support agent do")
    assert c.order_codes("status of ord-1001 and ORD-1002 and ord-1001") == ["ORD-1001", "ORD-1002"]
