"""Rule-based helpers: query category, priority, small talk, human-request and order-code detection.
(English keywords; other languages fall back to 'General'.)"""
import re

CATEGORY_KEYWORDS = {
    "Order & Shipping": ["order", "shipping", "delivery", "deliver", "track", "tracking", "shipped",
                         "courier", "dispatch", "arrive", "package", "parcel", "address"],
    "Billing & Payments": ["payment", "billing", "invoice", "charge", "charged", "card", "upi", "bill",
                           "transaction", "coupon", "gst", "cod", "pay"],
    "Returns & Refunds": ["return", "refund", "replace", "replacement", "exchange", "cancel",
                          "money back", "damaged", "defective", "wrong item"],
    "Technical Support": ["not working", "error", "bug", "crash", "bluetooth", "pair", "pairing",
                          "battery", "connect", "firmware", "setup", "install", "app"],
    "Account & Login": ["password", "login", "log in", "sign in", "account", "otp", "username",
                        "profile", "verify", "forgot"],
    "Product Information": ["product", "spec", "specs", "feature", "model", "colour", "color", "size",
                            "warranty", "compatible", "stock", "earbuds", "watch", "speaker", "price"],
}
URGENT_WORDS = ["fraud", "unauthorized", "unauthorised", "hacked", "stolen", "scam",
                "charged twice", "double charged", "security breach"]
HIGH_WORDS = ["refund", "not received", "never arrived", "damaged", "defective", "broken", "wrong item",
              "cancel", "urgent", "asap", "immediately", "angry", "worst", "terrible", "unacceptable",
              "complaint", "missing"]

_SMALLTALK = re.compile(
    r"^\s*(hi+|hello+|hey+|hola|vanakkam|namaste|good\s+(morning|afternoon|evening)|thanks?( you)?|"
    r"thank u|ok(ay)?|bye|goodbye)[\s!.?]*$", re.I)
_HUMAN = re.compile(
    r"(talk|speak|connect|transfer|chat)\s+(me\s+)?(to|with)\s+(a|an|the|your)?\s*"
    r"(human|person|agent|representative|someone|manager|supervisor)|human agent|real person|live agent", re.I)
_ORDER = re.compile(r"\bORD-\d{3,8}\b", re.I)


def _has(text: str, kw: str) -> bool:
    return re.search(rf"\b{re.escape(kw)}\b", text) is not None


def classify(text: str) -> str:
    t = text.lower()
    best, best_score = "General", 0
    for cat, words in CATEGORY_KEYWORDS.items():
        score = sum(1 for w in words if _has(t, w))
        if score > best_score:
            best, best_score = cat, score
    return best


def priority(text: str, category: str) -> str:
    t = text.lower()
    if any(w in t for w in URGENT_WORDS):
        return "urgent"
    if any(w in t for w in HIGH_WORDS):
        return "high"
    if category in ("General", "Product Information"):
        return "low"
    return "medium"


def is_smalltalk(text: str) -> bool:
    return bool(_SMALLTALK.match(text))


def wants_human(text: str) -> bool:
    return bool(_HUMAN.search(text))


def order_codes(text: str) -> list[str]:
    return list(dict.fromkeys(m.upper() for m in _ORDER.findall(text)))
