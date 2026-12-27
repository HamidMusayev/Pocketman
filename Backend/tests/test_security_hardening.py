"""Regression tests for the security review of December 2026."""

from datetime import date

import httpx
import jwt
import pytest

from app.config import settings
from conftest import TEST_PASSWORD
from mcp_helpers import call_tool, personal_token, rpc

# ----------------------------------------------------- client IP / rate limits


def test_spoofed_forwarded_for_does_not_reset_the_ip_limit(client, register, monkeypatch):
    """Each request claims a new X-Forwarded-For; the per-IP limit must still bite."""
    monkeypatch.setattr(settings, "LOGIN_IP_MAX_ATTEMPTS", 3)
    register()
    codes = []
    for i in range(5):
        r = client.post(
            "/api/auth/login",
            json={"username": f"nobody_{i:02d}", "password": "wrongpass1"},
            headers={"X-Forwarded-For": f"198.51.100.{i}"},
        )
        codes.append(r.status_code)
    assert codes[:3] == [401, 401, 401]
    assert codes[3:] == [429, 429]


def test_real_ip_from_nginx_is_used(client, monkeypatch):
    from app.ratelimit import client_ip
    from starlette.requests import Request

    scope = {
        "type": "http",
        "headers": [(b"x-real-ip", b"203.0.113.7"), (b"x-forwarded-for", b"6.6.6.6")],
        "client": ("10.0.1.5", 1234),
    }
    assert client_ip(Request(scope)) == "203.0.113.7"
    scope["headers"] = [(b"x-forwarded-for", b"6.6.6.6")]
    assert client_ip(Request(scope)) == "10.0.1.5"


def test_limiter_never_forgets_a_live_key_when_full(monkeypatch):
    from app import ratelimit

    now = [1000.0]
    monkeypatch.setattr(ratelimit.time, "monotonic", lambda: now[0])
    lim = ratelimit.SlidingWindowLimiter(max_keys=3)
    for i in range(3):
        lim.hit(f"old:{i}")
    now[0] += ratelimit.LONGEST_WINDOW_SECONDS + 1
    for _ in range(5):
        lim.hit("login:user:victim")
    # spraying new keys drops the stale ones, not the victim's failures
    lim.hit("spray:1")
    lim.hit("spray:2")
    with pytest.raises(Exception) as exc:
        lim.check("login:user:victim", 5, 900)
    assert getattr(exc.value, "status_code", None) == 429
    assert len(lim._hits) <= 3


def test_limiter_stays_bounded():
    from app.ratelimit import SlidingWindowLimiter

    lim = SlidingWindowLimiter(max_keys=10)
    for i in range(100):
        lim.hit(f"k{i}")
    assert len(lim._hits) == 10


# ------------------------------------------------------------- personal tokens


def test_creating_a_personal_token_needs_the_password(client, register):
    user = register()
    missing = client.post("/api/ai-access/tokens", json={"name": "cli"}, headers=user["headers"])
    assert missing.status_code == 422
    wrong = client.post(
        "/api/ai-access/tokens", json={"name": "cli", "password": "notmypass1"}, headers=user["headers"]
    )
    assert wrong.status_code == 401
    ok = client.post(
        "/api/ai-access/tokens", json={"name": "cli", "password": TEST_PASSWORD}, headers=user["headers"]
    )
    assert ok.status_code == 201


def test_password_change_ends_personal_tokens(client, register):
    user = register()
    token = personal_token(client, user["headers"])
    assert rpc(client, token, "tools/list").status_code == 200
    r = client.post(
        "/api/auth/change-password",
        json={"current_password": TEST_PASSWORD, "new_password": "brandnew123"},
        headers=user["headers"],
    )
    assert r.status_code == 200, r.text
    assert rpc(client, token, "tools/list").status_code == 401


# ------------------------------------------------------------------------ JWT


def _forge(payload: dict) -> str:
    from app.security import jwt_secret

    return jwt.encode(payload, jwt_secret(), algorithm="HS256")


def test_tokens_without_expiry_are_refused(client, register):
    register()
    token = _forge({"sub": "1", "ver": 0, "typ": "access"})
    assert client.get("/api/accounts", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_expired_tokens_are_refused(client, register):
    register()
    token = _forge({"sub": "1", "ver": 0, "typ": "access", "exp": 1})
    assert client.get("/api/accounts", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_good_token_still_works(client, register):
    user = register()
    assert client.get("/api/accounts", headers=user["headers"]).status_code == 200


# ------------------------------------------------- client metadata document SSRF


def test_metadata_fetch_connects_to_the_checked_address(monkeypatch):
    """No second DNS lookup: the request goes to the IP that passed the check,
    with the real host name kept for Host and TLS (SNI)."""
    from app.assistant import clients

    lookups = []

    def fake_getaddrinfo(host, port, type=0):
        lookups.append(host)
        return [(2, 1, 6, "", ("93.184.215.14", port))]

    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["host"] = request.headers.get("host")
        seen["sni"] = request.extensions.get("sni_hostname")
        return httpx.Response(200, json={"client_id": "https://app.example.com/meta"})

    real_client = httpx.Client

    def client_factory(**kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_client(**kwargs)

    monkeypatch.setattr(clients.socket, "getaddrinfo", fake_getaddrinfo)
    monkeypatch.setattr(clients.httpx, "Client", client_factory)
    doc = clients.fetch_metadata_document("https://app.example.com/meta")
    assert doc["client_id"] == "https://app.example.com/meta"
    assert lookups == ["app.example.com"]
    assert seen["url"] == "https://93.184.215.14/meta"
    assert seen["host"] == "app.example.com"
    assert seen["sni"] == "app.example.com"


def test_metadata_host_with_any_private_address_is_refused(monkeypatch):
    from app.assistant import clients

    monkeypatch.setattr(
        clients.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(2, 1, 6, "", ("93.184.215.14", port)), (2, 1, 6, "", ("10.0.0.5", port))],
    )
    with pytest.raises(clients.ClientError):
        clients.fetch_metadata_document("https://app.example.com/meta")


# ------------------------------------------------- MCP writes stay per user


def test_mcp_writes_cannot_touch_another_users_rows(client, register):
    alice = register("alice_01")
    bob = register("bobby_02")
    accounts = client.get("/api/accounts", headers=alice["headers"]).json()
    cats = client.get("/api/categories", headers=alice["headers"]).json()
    expense_cat = next(c for c in cats if c["type"] == "expense")
    txn = client.post(
        "/api/transactions",
        json={
            "type": "expense", "amount": "12.50", "description": "Alice lunch",
            "category_id": expense_cat["id"], "account_id": accounts[0]["id"],
            "date": date.today().isoformat(), "tags": [],
        },
        headers=alice["headers"],
    ).json()
    goal = client.post(
        "/api/goals", json={"name": "Alice trip", "target": "500"}, headers=alice["headers"]
    )
    bob_token = personal_token(client, bob["headers"], write=True)

    attempts = [
        ("update_transaction", {"transaction_id": txn["id"], "amount": 1}),
        ("delete_transaction", {"transaction_id": txn["id"]}),
        ("update_transaction", {"transaction_id": txn["id"], "category_id": expense_cat["id"]}),
        ("add_transaction", {"type": "expense", "amount": 5, "description": "x", "category_id": expense_cat["id"]}),
        ("add_transaction", {
            "type": "expense", "amount": 5, "description": "x", "category": "Food", "account_id": accounts[0]["id"],
        }),
        ("confirm_planned", {"item_id": 1}),
    ]
    if goal.status_code in (200, 201):
        attempts.append(("contribute_to_goal", {"goal_id": goal.json()["id"], "amount": 100}))
    for name, args in attempts:
        is_error, _ = call_tool(client, bob_token, name, args)
        assert is_error, (name, args)

    after = client.get("/api/transactions", headers=alice["headers"]).json()
    assert [t["amount"] for t in after if t["id"] == txn["id"]] == [txn["amount"]]
