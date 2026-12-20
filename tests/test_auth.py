def register(client, email="a@example.com", password="password123"):
    return client.post("/auth/register", json={"email": email, "full_name": "Asha", "password": password})


def login(client, email="a@example.com", password="password123"):
    return client.post("/auth/login", data={"username": email, "password": password})


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_register_creates_customer(client):
    r = register(client)
    assert r.status_code == 201
    assert r.json()["role"] == "customer"
    assert "password" not in r.json() and "hashed_password" not in r.json()


def test_register_cannot_choose_admin_role(client):
    r = client.post("/auth/register", json={"email": "x@example.com", "full_name": "X",
                                            "password": "password123", "role": "admin"})
    assert r.status_code == 201 and r.json()["role"] == "customer"


def test_duplicate_email_rejected(client):
    register(client)
    assert register(client, email="A@Example.com").status_code == 409


def test_short_password_rejected(client):
    assert register(client, password="short").status_code == 422


def test_login_and_me(client):
    register(client)
    r = login(client)
    assert r.status_code == 200 and r.json()["role"] == "customer"
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert me.status_code == 200 and me.json()["email"] == "a@example.com"


def test_wrong_password(client):
    register(client)
    assert login(client, password="wrongpass1").status_code == 401


def test_me_requires_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_admin_route_blocks_customer_allows_admin(client, make_admin):
    register(client)
    cust = login(client).json()["access_token"]
    assert client.get("/admin/ping", headers={"Authorization": f"Bearer {cust}"}).status_code == 403
    email, pw = make_admin()
    adm = login(client, email, pw).json()["access_token"]
    assert client.get("/admin/ping", headers={"Authorization": f"Bearer {adm}"}).status_code == 200
