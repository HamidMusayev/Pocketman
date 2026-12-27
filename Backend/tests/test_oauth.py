"""OAuth 2.1 for AI assistants: metadata, registration, consent, PKCE, refresh."""

import base64
import hashlib
import secrets
from urllib.parse import parse_qs, urlsplit

import pytest
from mcp_helpers import call_tool, personal_token, rpc, tool_names

CLAUDE_REDIRECT = "https://claude.ai/api/mcp/auth_callback"
PUBLIC = {"X-Forwarded-Proto": "https", "Host": "pm.example.com"}
BASE = "https://pm.example.com"


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def register_client(client, redirect_uris=(CLAUDE_REDIRECT,), **extra) -> dict:
    resp = client.post(
        "/api/oauth/register",
        json={"client_name": "Claude", "redirect_uris": list(redirect_uris), **extra},
        headers=PUBLIC,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def authorize(client, user_headers, client_id, challenge, redirect_uri=CLAUDE_REDIRECT, approve=True, **extra) -> str:
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": "xyz",
        "scope": "read write",
        "resource": BASE + "/mcp",
        **extra,
    }
    preview = client.get("/api/oauth/authorize", params=params, headers={**user_headers, **PUBLIC})
    assert preview.status_code == 200, preview.text
    resp = client.post(
        "/api/oauth/authorize", json={**params, "approve": approve}, headers={**user_headers, **PUBLIC}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["redirect_to"]


def code_from(redirect_to: str) -> str:
    query = parse_qs(urlsplit(redirect_to).query)
    assert query["state"] == ["xyz"]
    assert query["iss"] == [BASE]
    return query["code"][0]


def exchange(client, client_id, code, verifier, redirect_uri=CLAUDE_REDIRECT, **extra):
    return client.post(
        "/api/oauth/token",
        data={
            "grant_type": "authorization_code",
            "client_id": client_id,
            "code": code,
            "code_verifier": verifier,
            "redirect_uri": redirect_uri,
            "resource": BASE + "/mcp",
            **extra,
        },
        headers=PUBLIC,
    )


def full_flow(client, user_headers, **authorize_extra) -> tuple[dict, dict]:
    reg = register_client(client)
    verifier, challenge = pkce_pair()
    code = code_from(authorize(client, user_headers, reg["client_id"], challenge, **authorize_extra))
    resp = exchange(client, reg["client_id"], code, verifier)
    assert resp.status_code == 200, resp.text
    return reg, resp.json()


# ------------------------------------------------------------------- metadata


def test_metadata_documents(client):
    prm = client.get("/.well-known/oauth-protected-resource/mcp", headers=PUBLIC).json()
    assert prm["resource"] == BASE + "/mcp"
    assert prm["authorization_servers"] == [BASE]
    assert client.get("/.well-known/oauth-protected-resource", headers=PUBLIC).json() == prm

    asm = client.get("/.well-known/oauth-authorization-server", headers=PUBLIC).json()
    assert asm["issuer"] == BASE
    assert asm["authorization_endpoint"] == BASE + "/oauth/authorize"
    assert asm["token_endpoint"] == BASE + "/api/oauth/token"
    assert asm["registration_endpoint"] == BASE + "/api/oauth/register"
    assert asm["code_challenge_methods_supported"] == ["S256"]
    assert asm["client_id_metadata_document_supported"] is True
    assert asm["authorization_response_iss_parameter_supported"] is True


def test_public_url_setting_wins(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "PUBLIC_URL", "https://money.example.org/")
    asm = client.get("/.well-known/oauth-authorization-server", headers=PUBLIC).json()
    assert asm["issuer"] == "https://money.example.org"


# ------------------------------------------------------------------ full flow


def test_full_authorization_code_flow(client, register):
    user = register()
    reg, tokens = full_flow(client, user["headers"])
    assert tokens["token_type"] == "Bearer"
    assert tokens["scope"] == "read write"
    assert tokens["access_token"].startswith("pm_at_")
    assert tokens["refresh_token"].startswith("pm_rt_")

    is_error, result = call_tool(client, tokens["access_token"], "add_transaction", {
        "type": "expense", "amount": 4.2, "description": "Bus", "category": "Transport",
    })
    assert not is_error, result

    data = client.get("/api/ai-access", headers=user["headers"]).json()
    assert [(c["name"], c["client_id"]) for c in data["connections"]] == [("Claude", reg["client_id"])]


def test_read_only_consent(client, register):
    user = register()
    reg = register_client(client)
    verifier, challenge = pkce_pair()
    params = {
        "response_type": "code", "client_id": reg["client_id"], "redirect_uri": CLAUDE_REDIRECT,
        "code_challenge": challenge, "code_challenge_method": "S256", "state": "xyz", "scope": "read write",
    }
    resp = client.post(
        "/api/oauth/authorize", json={**params, "approve": True, "granted_scope": "read"},
        headers={**user["headers"], **PUBLIC},
    )
    tokens = exchange(client, reg["client_id"], code_from(resp.json()["redirect_to"]), verifier).json()
    assert tokens["scope"] == "read"
    assert "add_transaction" not in tool_names(client, tokens["access_token"])


def test_declining_redirects_with_access_denied(client, register):
    user = register()
    reg = register_client(client)
    _, challenge = pkce_pair()
    redirect_to = authorize(client, user["headers"], reg["client_id"], challenge, approve=False)
    query = parse_qs(urlsplit(redirect_to).query)
    assert redirect_to.startswith(CLAUDE_REDIRECT)
    assert query["error"] == ["access_denied"] and query["state"] == ["xyz"]
    assert "code" not in query


def test_consent_needs_a_signed_in_user(client):
    reg = register_client(client)
    _, challenge = pkce_pair()
    resp = client.get("/api/oauth/authorize", params={
        "response_type": "code", "client_id": reg["client_id"], "redirect_uri": CLAUDE_REDIRECT,
        "code_challenge": challenge, "code_challenge_method": "S256",
    })
    assert resp.status_code == 401


# -------------------------------------------------------------- what's refused


@pytest.mark.parametrize(
    "change, message",
    [
        ({"redirect_uri": "https://evil.example.com/cb"}, "return address"),
        ({"code_challenge_method": "plain"}, "PKCE"),
        ({"code_challenge": None}, "PKCE"),
        ({"response_type": "token"}, "response_type"),
        ({"resource": "https://other.example.com/mcp"}, "different server"),
        ({"client_id": "pm_client_unknown"}, "Unknown"),
    ],
)
def test_bad_authorization_requests_are_refused(client, register, change, message):
    user = register()
    reg = register_client(client)
    _, challenge = pkce_pair()
    params = {
        "response_type": "code", "client_id": reg["client_id"], "redirect_uri": CLAUDE_REDIRECT,
        "code_challenge": challenge, "code_challenge_method": "S256", **change,
    }
    params = {k: v for k, v in params.items() if v is not None}
    resp = client.get("/api/oauth/authorize", params=params, headers={**user["headers"], **PUBLIC})
    assert resp.status_code == 400
    assert message in resp.json()["detail"]


def test_wrong_verifier_and_reused_code_fail(client, register):
    user = register()
    reg = register_client(client)
    verifier, challenge = pkce_pair()
    code = code_from(authorize(client, user["headers"], reg["client_id"], challenge))

    bad = exchange(client, reg["client_id"], code, pkce_pair()[0])
    assert bad.status_code == 400 and bad.json()["error"] == "invalid_grant"
    # a failed attempt burns the code too
    again = exchange(client, reg["client_id"], code, verifier)
    assert again.status_code == 400 and again.json()["error"] == "invalid_grant"


def test_code_is_single_use(client, register):
    user = register()
    reg = register_client(client)
    verifier, challenge = pkce_pair()
    code = code_from(authorize(client, user["headers"], reg["client_id"], challenge))
    assert exchange(client, reg["client_id"], code, verifier).status_code == 200
    assert exchange(client, reg["client_id"], code, verifier).json()["error"] == "invalid_grant"


def test_code_is_bound_to_client_and_redirect(client, register):
    user = register()
    reg = register_client(client)
    other = register_client(client)
    verifier, challenge = pkce_pair()
    code = code_from(authorize(client, user["headers"], reg["client_id"], challenge))
    assert exchange(client, other["client_id"], code, verifier).json()["error"] == "invalid_grant"

    code = code_from(authorize(client, user["headers"], reg["client_id"], challenge))
    resp = exchange(client, reg["client_id"], code, verifier, redirect_uri="https://claude.ai/other")
    assert resp.json()["error"] == "invalid_grant"


@pytest.mark.parametrize(
    "uri",
    ["http://evil.example.com/cb", "javascript:alert(1)", "https://claude.ai/cb#frag", "data:text/html,hi", ""],
)
def test_registration_refuses_unsafe_redirects(client, uri):
    resp = client.post("/api/oauth/register", json={"client_name": "x", "redirect_uris": [uri]})
    assert resp.status_code == 400
    assert resp.json()["error"] in ("invalid_redirect_uri", "invalid_client_metadata")


def test_loopback_redirect_may_use_any_port(client, register):
    """Claude Code, VS Code and others listen on a random local port."""
    user = register()
    reg = register_client(client, redirect_uris=["http://127.0.0.1/callback", "cursor://anysphere.cursor-mcp/oauth/callback"])
    verifier, challenge = pkce_pair()
    redirect = "http://127.0.0.1:53127/callback"
    code = code_from(authorize(client, user["headers"], reg["client_id"], challenge, redirect_uri=redirect))
    assert exchange(client, reg["client_id"], code, verifier, redirect_uri=redirect).status_code == 200


def test_confidential_client_needs_its_secret(client, register):
    user = register()
    reg = register_client(client, token_endpoint_auth_method="client_secret_post")
    assert reg["client_secret"]
    verifier, challenge = pkce_pair()
    code = code_from(authorize(client, user["headers"], reg["client_id"], challenge))
    assert exchange(client, reg["client_id"], code, verifier).status_code == 401

    code = code_from(authorize(client, user["headers"], reg["client_id"], challenge))
    basic = base64.b64encode(f"{reg['client_id']}:{reg['client_secret']}".encode()).decode()
    resp = client.post(
        "/api/oauth/token",
        data={"grant_type": "authorization_code", "code": code, "code_verifier": verifier, "redirect_uri": CLAUDE_REDIRECT},
        headers={**PUBLIC, "Authorization": f"Basic {basic}"},
    )
    assert resp.status_code == 200, resp.text


# ------------------------------------------------------------------- refresh


def refresh(client, client_id, refresh_token, **extra):
    return client.post(
        "/api/oauth/token",
        data={"grant_type": "refresh_token", "client_id": client_id, "refresh_token": refresh_token, **extra},
        headers=PUBLIC,
    )


def test_refresh_rotates_and_replay_ends_the_connection(client, register):
    user = register()
    reg, first = full_flow(client, user["headers"])

    resp = refresh(client, reg["client_id"], first["refresh_token"])
    assert resp.status_code == 200, resp.text
    second = resp.json()
    assert second["refresh_token"] != first["refresh_token"]
    assert rpc(client, first["access_token"], "tools/list").status_code == 401  # old access token is gone
    assert rpc(client, second["access_token"], "tools/list").status_code == 200

    # the old refresh token comes back: someone copied it, so drop everything
    replay = refresh(client, reg["client_id"], first["refresh_token"])
    assert replay.json()["error"] == "invalid_grant"
    assert rpc(client, second["access_token"], "tools/list").status_code == 401
    assert refresh(client, reg["client_id"], second["refresh_token"]).json()["error"] == "invalid_grant"


def test_refresh_can_narrow_but_not_widen_scope(client, register):
    user = register()
    reg, tokens = full_flow(client, user["headers"])
    narrowed = refresh(client, reg["client_id"], tokens["refresh_token"], scope="read").json()
    assert narrowed["scope"] == "read"
    widened = refresh(client, reg["client_id"], narrowed["refresh_token"], scope="read write")
    assert widened.json()["error"] == "invalid_scope"


def test_refresh_token_belongs_to_its_client(client, register):
    user = register()
    _, tokens = full_flow(client, user["headers"])
    other = register_client(client)
    assert refresh(client, other["client_id"], tokens["refresh_token"]).json()["error"] == "invalid_grant"


# ------------------------------------------------------------- ending access


def test_sign_out_everywhere_ends_oauth_connections(client, register):
    user = register()
    reg, tokens = full_flow(client, user["headers"])
    client.post("/api/auth/logout-all", headers=user["headers"])
    assert rpc(client, tokens["access_token"], "tools/list").status_code == 401
    assert refresh(client, reg["client_id"], tokens["refresh_token"]).json()["error"] == "invalid_grant"


def test_disconnect_from_settings(client, register):
    user = register()
    reg, tokens = full_flow(client, user["headers"])
    resp = client.post("/api/ai-access/connections/revoke", json={"client_id": reg["client_id"]}, headers=user["headers"])
    assert resp.status_code == 204
    assert rpc(client, tokens["access_token"], "tools/list").status_code == 401
    assert client.get("/api/ai-access", headers=user["headers"]).json()["connections"] == []


def test_other_users_cannot_disconnect_my_apps(client, register):
    alice = register("alice_01")
    bob = register("bob_0001")
    reg, tokens = full_flow(client, alice["headers"])
    resp = client.post("/api/ai-access/connections/revoke", json={"client_id": reg["client_id"]}, headers=bob["headers"])
    assert resp.status_code == 404
    assert rpc(client, tokens["access_token"], "tools/list").status_code == 200


def test_revocation_endpoint(client, register):
    user = register()
    reg, tokens = full_flow(client, user["headers"])
    resp = client.post("/api/oauth/revoke", data={"token": tokens["refresh_token"], "client_id": reg["client_id"]})
    assert resp.status_code == 200
    assert rpc(client, tokens["access_token"], "tools/list").status_code == 401
    # unknown tokens get the same answer
    assert client.post("/api/oauth/revoke", data={"token": "nope", "client_id": "x"}).status_code == 200


def test_personal_tokens_cannot_be_used_as_refresh_tokens(client, register):
    user = register()
    reg = register_client(client)
    token = personal_token(client, user["headers"])
    assert refresh(client, reg["client_id"], token).json()["error"] == "invalid_grant"


# ----------------------------------------------- client ID metadata documents


CIMD_URL = "https://claude.ai/oauth/mcp-oauth-client-metadata"


def test_client_id_metadata_document(client, register, monkeypatch):
    from app.assistant import clients

    fetched = []

    def fake_fetch(url):
        fetched.append(url)
        return {"client_id": url, "client_name": "Claude", "redirect_uris": [CLAUDE_REDIRECT]}

    monkeypatch.setattr(clients, "fetch_metadata_document", fake_fetch)
    user = register()
    verifier, challenge = pkce_pair()
    redirect_to = authorize(client, user["headers"], CIMD_URL, challenge)
    resp = exchange(client, CIMD_URL, code_from(redirect_to), verifier)
    assert resp.status_code == 200, resp.text
    assert fetched == [CIMD_URL]  # cached after the first look

    preview = client.get("/api/oauth/authorize", params={
        "response_type": "code", "client_id": CIMD_URL, "redirect_uri": CLAUDE_REDIRECT,
        "code_challenge": challenge, "code_challenge_method": "S256",
    }, headers={**user["headers"], **PUBLIC}).json()
    assert preview["verified_domain"] == "claude.ai"
    assert preview["redirect_host"] == "claude.ai"


def test_metadata_document_must_name_itself(client, register, monkeypatch):
    from app.assistant import clients

    monkeypatch.setattr(clients, "fetch_metadata_document", lambda url: {
        "client_id": "https://evil.example.com/meta", "redirect_uris": [CLAUDE_REDIRECT],
    })
    user = register()
    _, challenge = pkce_pair()
    resp = client.get("/api/oauth/authorize", params={
        "response_type": "code", "client_id": CIMD_URL, "redirect_uri": CLAUDE_REDIRECT,
        "code_challenge": challenge, "code_challenge_method": "S256",
    }, headers=user["headers"])
    assert resp.status_code == 400


@pytest.mark.parametrize("url", ["https://localhost/meta", "https://127.0.0.1/meta", "https://10.0.0.5/meta"])
def test_metadata_documents_are_never_fetched_from_private_addresses(url):
    from app.assistant.clients import ClientError, fetch_metadata_document

    with pytest.raises(ClientError):
        fetch_metadata_document(url)


def test_gemini_cli_style_localhost_redirect(client, register):
    """Gemini CLI registers http://localhost:<port>/oauth/callback and may pick another port later."""
    user = register()
    reg = register_client(client, redirect_uris=["http://localhost:41234/oauth/callback"])
    verifier, challenge = pkce_pair()
    redirect = "http://localhost:50111/oauth/callback"
    code = code_from(authorize(client, user["headers"], reg["client_id"], challenge, redirect_uri=redirect))
    assert exchange(client, reg["client_id"], code, verifier, redirect_uri=redirect).status_code == 200
