"""The /mcp endpoint: bearer auth, tool listing by scope, tools acting as the user."""

from datetime import date, timedelta

from mcp_helpers import call_tool, initialize, personal_token, rpc, tool_names

WRITE_TOOLS = {
    "add_transaction", "add_transfer", "update_transaction", "delete_transaction",
    "confirm_planned", "postpone_planned", "contribute_to_goal",
}


def test_without_token_points_clients_to_oauth(client):
    resp = rpc(client, None, "tools/list")
    assert resp.status_code == 401
    challenge = resp.headers["www-authenticate"]
    assert challenge.startswith("Bearer ")
    assert 'resource_metadata="http://testserver/.well-known/oauth-protected-resource/mcp"' in challenge


def test_bad_token_is_refused(client):
    resp = rpc(client, "pm_pat_not-a-real-token", "tools/list")
    assert resp.status_code == 401
    assert 'error="invalid_token"' in resp.headers["www-authenticate"]


def test_jwt_from_the_web_app_is_not_an_mcp_token(client, register):
    user = register()
    assert rpc(client, user["token"], "tools/list").status_code == 401


def test_initialize_and_list_tools(client, register):
    token = personal_token(client, register()["headers"])
    resp = initialize(client, token)
    assert resp.status_code == 200, resp.text
    result = resp.json()["result"]
    assert result["serverInfo"]["name"] == "pocketman"
    assert "personal finance" in result["instructions"]

    names = tool_names(client, token)
    assert WRITE_TOOLS <= names
    assert {"get_summary", "search_transactions", "list_accounts", "get_budget_status"} <= names

    tools = {t["name"]: t for t in rpc(client, token, "tools/list").json()["result"]["tools"]}
    for name, tool in tools.items():
        hints = tool["annotations"]
        assert hints["title"], name
        assert hints["readOnlyHint"] is (name not in WRITE_TOOLS), name
        assert isinstance(hints["destructiveHint"], bool) and isinstance(hints["openWorldHint"], bool)
    assert tools["delete_transaction"]["annotations"]["destructiveHint"] is True


def test_read_only_token_sees_no_write_tools(client, register):
    token = personal_token(client, register()["headers"], write=False)
    names = tool_names(client, token)
    assert names and not (names & WRITE_TOOLS)
    is_error, message = call_tool(client, token, "add_transaction", {
        "type": "expense", "amount": 5, "description": "x", "category": "Food",
    })
    assert is_error
    assert "read-only" in str(message)


def test_add_and_find_expense_by_category_name(client, register):
    user = register()
    token = personal_token(client, user["headers"])
    is_error, result = call_tool(client, token, "add_transaction", {
        "type": "expense", "amount": 12.5, "description": "Lunch", "category": "food",
        "tags": ["#Work"], "note": "with team",
    })
    assert not is_error, result
    txn = result["transaction"]
    assert result["planned"] is False
    assert txn["amount"] == 12.5 and txn["category_name"] == "Food" and txn["tags"] == ["work"]

    # the web app sees the same row
    listed = client.get("/api/transactions", headers=user["headers"]).json()
    assert [t["id"] for t in listed] == [txn["id"]]

    is_error, found = call_tool(client, token, "search_transactions", {"search": "lunch"})
    assert not is_error
    assert found["total"] == 1 and found["items"][0]["description"] == "Lunch"

    is_error, summary = call_tool(client, token, "get_summary")
    assert not is_error and summary["expense"] == 12.5


def test_unknown_category_name_lists_the_choices(client, register):
    token = personal_token(client, register()["headers"])
    is_error, message = call_tool(client, token, "add_transaction", {
        "type": "expense", "amount": 3, "description": "x", "category": "Spaceships",
    })
    assert is_error and "Spaceships" in message and "Food" in message


def test_future_date_becomes_a_planned_item(client, register):
    user = register()
    token = personal_token(client, user["headers"])
    when = (date.today() + timedelta(days=10)).isoformat()
    is_error, result = call_tool(client, token, "add_transaction", {
        "type": "expense", "amount": 40, "description": "Dentist", "category": "Healthcare", "date": when,
    })
    assert not is_error, result
    assert result["planned"] is True
    assert client.get("/api/transactions", headers=user["headers"]).json() == []
    planned = client.get("/api/planned", headers=user["headers"]).json()
    assert [p["description"] for p in planned] == ["Dentist"]

    is_error, item = call_tool(client, token, "confirm_planned", {"item_id": planned[0]["id"], "amount": 45})
    assert not is_error, item
    txns = client.get("/api/transactions", headers=user["headers"]).json()
    assert txns[0]["amount"] == 45


def test_update_and_delete_transaction(client, register):
    user = register()
    token = personal_token(client, user["headers"])
    _, created = call_tool(client, token, "add_transaction", {
        "type": "expense", "amount": 9, "description": "Taxi", "category": "Food",
    })
    txn_id = created["transaction"]["id"]

    is_error, updated = call_tool(client, token, "update_transaction", {
        "transaction_id": txn_id, "category": "Transport", "amount": 11,
    })
    assert not is_error, updated
    assert updated["transaction"]["category_name"] == "Transport"
    assert updated["transaction"]["amount"] == 11

    is_error, _ = call_tool(client, token, "delete_transaction", {"transaction_id": txn_id})
    assert not is_error
    assert client.get("/api/transactions", headers=user["headers"]).json() == []


def test_transfer_between_accounts(client, register):
    user = register()
    client.post("/api/accounts", json={"name": "Savings", "type": "savings", "icon": "bank"}, headers=user["headers"])
    token = personal_token(client, user["headers"])
    is_error, result = call_tool(client, token, "add_transfer", {
        "amount": 100, "from_account": "Main", "to_account": "Savings",
    })
    assert not is_error, result
    assert result["transaction"]["type"] == "transfer"
    assert result["transaction"]["transfer_account_name"] == "Savings"


def test_users_only_see_their_own_data(client, register):
    alice = register("alice_01")
    bob = register("bob_0001")
    alice_token = personal_token(client, alice["headers"])
    bob_token = personal_token(client, bob["headers"])
    _, created = call_tool(client, alice_token, "add_transaction", {
        "type": "expense", "amount": 7, "description": "Coffee", "category": "Food",
    })

    _, found = call_tool(client, bob_token, "search_transactions")
    assert found["total"] == 0
    is_error, message = call_tool(client, bob_token, "delete_transaction", {
        "transaction_id": created["transaction"]["id"],
    })
    assert is_error and "not found" in message.lower()
    assert len(client.get("/api/transactions", headers=alice["headers"]).json()) == 1


def test_validation_errors_come_back_as_tool_errors(client, register):
    token = personal_token(client, register()["headers"])
    is_error, message = call_tool(client, token, "postpone_planned", {"item_id": 999, "date": "2030-01-01"})
    assert is_error and "not found" in message.lower()


def test_read_tools_return_data(client, register):
    token = personal_token(client, register()["headers"])
    for name in (
        "list_accounts", "list_categories", "list_tags", "list_goals", "list_planned",
        "get_forecast", "get_monthly_report", "get_budget_status", "get_category_breakdown",
    ):
        is_error, result = call_tool(client, token, name)
        assert not is_error, (name, result)
        assert isinstance(result, dict), name
    _, accounts = call_tool(client, token, "list_accounts")
    assert accounts["items"][0]["name"] == "Main"


def test_revoked_and_expired_tokens_stop_working(client, register, db_path):
    user = register()
    token = personal_token(client, user["headers"])
    assert rpc(client, token, "tools/list").status_code == 200

    token_id = client.get("/api/ai-access", headers=user["headers"]).json()["tokens"][0]["id"]
    assert client.delete(f"/api/ai-access/tokens/{token_id}", headers=user["headers"]).status_code == 204
    assert rpc(client, token, "tools/list").status_code == 401

    # an expired one
    from sqlalchemy import create_engine, text

    token2 = personal_token(client, user["headers"], name="old")
    engine = create_engine(f"sqlite:///{db_path}")
    with engine.begin() as c:
        c.execute(text("UPDATE api_tokens SET expires_at = '2000-01-01 00:00:00' WHERE name = 'old'"))
    engine.dispose()
    assert rpc(client, token2, "tools/list").status_code == 401


def test_personal_tokens_survive_sign_out_everywhere(client, register):
    user = register()
    token = personal_token(client, user["headers"])
    client.post("/api/auth/logout-all", headers=user["headers"])
    assert rpc(client, token, "tools/list").status_code == 200


def test_mcp_can_be_turned_off(client, register, monkeypatch):
    from app.config import settings

    token = personal_token(client, register()["headers"])
    monkeypatch.setattr(settings, "MCP_ENABLED", False)
    assert rpc(client, token, "tools/list").status_code == 404
    assert client.get("/.well-known/oauth-authorization-server").status_code == 404


def test_ai_access_page_data(client, register):
    user = register()
    personal_token(client, user["headers"], write=False, name="Claude Code")
    data = client.get(
        "/api/ai-access", headers={**user["headers"], "X-Forwarded-Proto": "https", "Host": "pm.example.com"}
    ).json()
    assert data["enabled"] is True
    assert data["mcp_url"] == "https://pm.example.com/mcp"
    assert [(t["name"], t["scopes"]) for t in data["tokens"]] == [("Claude Code", ["read"])]
    assert "token" not in data["tokens"][0]
    assert data["connections"] == []


def test_tokens_are_stored_hashed(client, register, db_path):
    from sqlalchemy import create_engine, text

    token = personal_token(client, register()["headers"])
    engine = create_engine(f"sqlite:///{db_path}")
    with engine.connect() as c:
        stored = c.execute(text("SELECT token_hash, prefix FROM api_tokens")).one()
    engine.dispose()
    assert token not in stored and token.startswith(stored.prefix)
