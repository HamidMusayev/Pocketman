"""Small JSON-RPC helpers for calling /mcp in tests."""

import json

from fastapi.testclient import TestClient

PROTOCOL_VERSION = "2025-06-18"


def mcp_headers(token: str | None) -> dict:
    headers = {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
        "MCP-Protocol-Version": PROTOCOL_VERSION,
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def rpc(client: TestClient, token: str | None, method: str, params: dict | None = None):
    body = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        body["params"] = params
    return client.post("/mcp", json=body, headers=mcp_headers(token))


def initialize(client: TestClient, token: str):
    return rpc(
        client,
        token,
        "initialize",
        {"protocolVersion": PROTOCOL_VERSION, "capabilities": {}, "clientInfo": {"name": "pytest", "version": "1"}},
    )


def tool_names(client: TestClient, token: str) -> set[str]:
    resp = rpc(client, token, "tools/list")
    assert resp.status_code == 200, resp.text
    return {t["name"] for t in resp.json()["result"]["tools"]}


def call_tool(client: TestClient, token: str, name: str, arguments: dict | None = None) -> tuple[bool, object]:
    """(is_error, parsed result) of a tools/call."""
    resp = rpc(client, token, "tools/call", {"name": name, "arguments": arguments or {}})
    assert resp.status_code == 200, resp.text
    result = resp.json()["result"]
    text = result["content"][0]["text"] if result["content"] else ""
    try:
        payload = json.loads(text)
    except ValueError:
        payload = text
    return result.get("isError", False), payload


def personal_token(
    client: TestClient, user_headers: dict, write: bool = True, name: str = "cli", password: str = "testpass123"
) -> str:
    resp = client.post("/api/ai-access/tokens", json={"name": name, "write": write, "password": password}, headers=user_headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["token"]
