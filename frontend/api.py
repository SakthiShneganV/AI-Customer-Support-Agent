"""Thin client for the FastAPI backend."""
import os

import httpx

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")


class ApiError(Exception):
    pass


class Api:
    def __init__(self, token: str | None = None):
        self.headers = {"Authorization": f"Bearer {token}"} if token else {}

    def _request(self, method: str, path: str, timeout: float = 30, **kwargs):
        try:
            r = httpx.request(method, BACKEND_URL + path, headers=self.headers, timeout=timeout, **kwargs)
        except httpx.ConnectError:
            raise ApiError(f"Cannot reach the backend at {BACKEND_URL}. Is it running? (start_backend.bat)")
        except httpx.TimeoutException:
            raise ApiError("The server took too long to answer. The AI model may still be loading - try again.")
        if r.status_code == 401 and path != "/auth/login":
            raise ApiError("SESSION_EXPIRED")
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except ValueError:
                detail = r.text
            if isinstance(detail, list):  # pydantic validation errors
                detail = "; ".join(str(d.get("msg", d)) for d in detail)
            raise ApiError(str(detail))
        return None if r.status_code == 204 else r.json()

    # auth
    def login(self, email, password):
        return self._request("POST", "/auth/login", data={"username": email, "password": password})

    def register(self, email, name, password):
        return self._request("POST", "/auth/register", json={"email": email, "full_name": name, "password": password})

    def me(self):
        return self._request("GET", "/auth/me")

    # chat
    def chat(self, message, conversation_id=None):
        return self._request("POST", "/chat", timeout=600,
                             json={"message": message, "conversation_id": conversation_id})

    def conversations(self):
        return self._request("GET", "/conversations")

    def messages(self, conversation_id):
        return self._request("GET", f"/conversations/{conversation_id}/messages")

    def feedback(self, message_id, rating, comment=""):
        return self._request("POST", "/feedback", json={"message_id": message_id, "rating": rating, "comment": comment})

    # tickets / orders
    def tickets(self, status=None):
        return self._request("GET", "/tickets", params={"status": status} if status else None)

    def create_ticket(self, subject, description):
        return self._request("POST", "/tickets", json={"subject": subject, "description": description})

    def update_ticket(self, ticket_id, **fields):
        return self._request("PATCH", f"/tickets/{ticket_id}", json=fields)

    def orders(self):
        return self._request("GET", "/orders")

    # admin
    def stats(self):
        return self._request("GET", "/admin/stats")

    def documents(self):
        return self._request("GET", "/documents")

    def upload_document(self, filename, data: bytes):
        return self._request("POST", "/documents", timeout=600, files={"file": (filename, data)})

    def delete_document(self, doc_id):
        return self._request("DELETE", f"/documents/{doc_id}")

    def test_retrieval(self, q):
        return self._request("GET", "/documents/search/test", timeout=120, params={"q": q})
