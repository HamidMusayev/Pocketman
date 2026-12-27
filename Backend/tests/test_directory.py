"""Public endpoints for app directories, account deletion, and the demo account."""

from datetime import date

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.config import settings
from conftest import TEST_PASSWORD


def test_openai_challenge_is_404_until_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "OPENAI_APPS_CHALLENGE", "")
    assert client.get("/.well-known/openai-apps-challenge").status_code == 404


def test_openai_challenge_returns_only_the_token(client, monkeypatch):
    monkeypatch.setattr(settings, "OPENAI_APPS_CHALLENGE", "  tok_123abc \n")
    resp = client.get("/.well-known/openai-apps-challenge")
    assert resp.status_code == 200
    assert resp.text == "tok_123abc"
    assert resp.headers["content-type"].startswith("text/plain")


def test_server_card_lists_every_tool_with_annotations(client):
    resp = client.get("/.well-known/mcp/server-card.json")
    assert resp.status_code == 200
    card = resp.json()
    assert card["serverInfo"]["name"] == "pocketman"
    assert card["authentication"]["required"] is True
    names = {t["name"] for t in card["tools"]}
    assert {"get_summary", "add_transaction", "delete_transaction"} <= names
    assert len(card["tools"]) == 18
    for tool in card["tools"]:
        ann = tool["annotations"]
        assert ann["title"]
        assert isinstance(ann["readOnlyHint"], bool)
        assert isinstance(ann["destructiveHint"], bool)
        assert ann["openWorldHint"] is False
    delete = next(t for t in card["tools"] if t["name"] == "delete_transaction")
    assert delete["annotations"]["destructiveHint"] is True


def test_server_card_off_with_mcp(client, monkeypatch):
    monkeypatch.setattr(settings, "MCP_ENABLED", False)
    assert client.get("/.well-known/mcp/server-card.json").status_code == 404


def test_contact(client, monkeypatch):
    monkeypatch.setattr(settings, "CONTACT_EMAIL", "")
    body = client.get("/api/public/contact").json()
    assert body["email"] is None
    assert body["support_url"].startswith("https://")
    monkeypatch.setattr(settings, "CONTACT_EMAIL", "help@example.com")
    assert client.get("/api/public/contact").json()["email"] == "help@example.com"


def _add_some_data(client, headers):
    accounts = client.get("/api/accounts", headers=headers).json()
    cats = client.get("/api/categories", headers=headers).json()
    food = next(c for c in cats if c["name"] == "Food")
    resp = client.post(
        "/api/transactions",
        headers=headers,
        json={
            "type": "expense", "amount": "12.50", "description": "Lunch", "category_id": food["id"],
            "account_id": accounts[0]["id"], "date": date.today().isoformat(), "tags": ["work"],
        },
    )
    assert resp.status_code == 201, resp.text


def test_delete_account_needs_the_password(client, register):
    alice = register()
    resp = client.post("/api/auth/delete-account", headers=alice["headers"], json={"password": "wrong-pass-123"})
    assert resp.status_code == 401
    assert client.get("/api/auth/me", headers=alice["headers"]).status_code == 200


def test_delete_account_removes_everything_and_only_that_user(client, register, db_path):
    alice = register("alice_01")
    bob = register("bob_0001")
    _add_some_data(client, alice["headers"])
    _add_some_data(client, bob["headers"])
    pat = client.post("/api/ai-access/tokens", headers=alice["headers"], json={"name": "cli", "password": TEST_PASSWORD})
    assert pat.status_code in (200, 201), pat.text

    resp = client.post("/api/auth/delete-account", headers=alice["headers"], json={"password": TEST_PASSWORD})
    assert resp.status_code == 204, resp.text

    assert client.get("/api/auth/me", headers=alice["headers"]).status_code == 401
    assert client.post("/api/auth/login", json={"username": "alice_01", "password": TEST_PASSWORD}).status_code == 401
    # bob is untouched
    assert len(client.get("/api/transactions", headers=bob["headers"]).json()) == 1

    from app.database import Base

    engine = create_engine(f"sqlite:///{db_path}")
    with engine.connect() as conn:
        for table in Base.metadata.sorted_tables:
            if "user_id" in table.c:
                left = conn.execute(select(func.count()).select_from(table).where(table.c.user_id == 1)).scalar()
                assert left == 0, table.name
        links = Base.metadata.tables["transaction_tags"]
        assert conn.execute(select(func.count()).select_from(links)).scalar() == 1  # bob's
    engine.dispose()


def test_demo_account_fill(client, register, db_path):
    from app.demo_account import fill
    from app.models.user import User

    demo = register("reviewer")
    engine = create_engine(f"sqlite:///{db_path}")
    with sessionmaker(bind=engine)() as db:
        user = db.scalars(select(User).where(User.username == "reviewer")).one()
        fill(db, user, today=date(2026, 12, 20))
    engine.dispose()

    h = demo["headers"]
    accounts = client.get("/api/accounts", headers=h).json()
    assert {a["name"] for a in accounts} == {"Cash", "Card", "Savings"}
    report = client.get("/api/stats/monthly-report?year=2026&month=12", headers=h)
    assert report.status_code == 200, report.text
    summary = client.get("/api/stats/summary?period=all", headers=h).json()
    assert float(summary["income"]) > 0 and float(summary["expense"]) > 0
    assert len(client.get("/api/goals", headers=h).json()) == 2
    assert client.get("/api/planned", headers=h).json()
