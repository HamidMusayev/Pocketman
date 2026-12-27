"""OAuth 2.1 authorization server for AI assistants (Claude, ChatGPT, Cursor,
VS Code, ...), as the MCP authorization spec asks for:

- /.well-known/oauth-protected-resource[/mcp]  (RFC 9728)
- /.well-known/oauth-authorization-server     (RFC 8414)
- /oauth/authorize    the web app's consent page, which calls
  GET/POST /api/oauth/authorize with the user's normal login
- /api/oauth/token     authorization_code (PKCE S256 only) and refresh_token
- /api/oauth/register  dynamic client registration (RFC 7591)
- /api/oauth/revoke    token revocation (RFC 7009)

Clients may also use an https client ID metadata document as client_id.
"""

import base64
import binascii
import hashlib
import re
import secrets
from datetime import timedelta
from urllib.parse import parse_qsl, unquote_plus, urlencode, urlsplit, urlunsplit

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.assistant.clients import (
    ClientError,
    check_client_secret,
    client_redirect_uris,
    display_host,
    get_client,
    redirect_uri_matches,
    register_client,
)
from app.assistant.tokens import (
    REFRESH_PREFIX,
    SCOPES,
    aware,
    find_token,
    hash_secret,
    is_live,
    issue_oauth_tokens,
    normalize_scope,
    revoke_grant,
    scope_string,
    utcnow,
)
from app.assistant.urls import AUTHORIZE_PAGE_PATH, mcp_url, public_base_url, resource_metadata_url
from app.config import settings
from app.database import get_db
from app.models.ai_access import OAuthClient, OAuthCode
from app.models.user import User
from app.ratelimit import client_ip, limiter
from app.security import get_current_user

router = APIRouter(tags=["oauth"])

_NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}
_PKCE_RE = re.compile(r"^[A-Za-z0-9\-._~]{43,128}$")
_CHALLENGE_RE = re.compile(r"^[A-Za-z0-9\-_]{43,128}$")


def _require_enabled() -> None:
    if not settings.MCP_ENABLED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")


def _oauth_error(error: str, description: str, status_code: int = 400, headers: dict | None = None) -> JSONResponse:
    return JSONResponse(
        {"error": error, "error_description": description},
        status_code=status_code,
        headers={**_NO_STORE, **(headers or {})},
    )


# ------------------------------------------------------------------- metadata


def protected_resource_metadata(request: Request) -> dict:
    base = public_base_url(request)
    return {
        "resource": mcp_url(base),
        "authorization_servers": [base],
        "scopes_supported": list(SCOPES),
        "bearer_methods_supported": ["header"],
        "resource_name": "Pocketman",
        "resource_documentation": base + "/settings/ai",
    }


@router.get("/.well-known/oauth-protected-resource", include_in_schema=False)
@router.get("/.well-known/oauth-protected-resource/mcp", include_in_schema=False)
def oauth_protected_resource(request: Request) -> dict:
    _require_enabled()
    return protected_resource_metadata(request)


@router.get("/.well-known/oauth-authorization-server", include_in_schema=False)
def oauth_authorization_server(request: Request) -> dict:
    _require_enabled()
    base = public_base_url(request)
    return {
        "issuer": base,
        "authorization_endpoint": base + AUTHORIZE_PAGE_PATH,
        "token_endpoint": base + "/api/oauth/token",
        "registration_endpoint": base + "/api/oauth/register",
        "revocation_endpoint": base + "/api/oauth/revoke",
        "scopes_supported": list(SCOPES),
        "response_types_supported": ["code"],
        "response_modes_supported": ["query"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "token_endpoint_auth_methods_supported": ["none", "client_secret_post", "client_secret_basic"],
        "revocation_endpoint_auth_methods_supported": ["none", "client_secret_post", "client_secret_basic"],
        "code_challenge_methods_supported": ["S256"],
        "client_id_metadata_document_supported": settings.OAUTH_ALLOW_CLIENT_METADATA_URLS,
        "authorization_response_iss_parameter_supported": True,
    }


# ----------------------------------------------------------------- authorize


class AuthorizeParams(BaseModel):
    response_type: str | None = None
    client_id: str | None = None
    redirect_uri: str | None = None
    code_challenge: str | None = None
    code_challenge_method: str | None = None
    scope: str | None = None
    state: str | None = Field(default=None, max_length=2000)
    resource: str | None = None


class AuthorizeDecision(AuthorizeParams):
    approve: bool
    # what the user left ticked on the consent screen, e.g. "read" for read-only
    granted_scope: str | None = None


def _bad(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


def _check_resource(resource: str | None, base: str) -> None:
    if resource is None or resource == "":
        return
    if resource.rstrip("/") not in (mcp_url(base), base):
        raise _bad("This sign-in is for a different server (resource does not match)")


def _validate(db: Session, p: AuthorizeParams, base: str) -> tuple[OAuthClient, list[str]]:
    try:
        client = get_client(db, p.client_id)
    except ClientError as exc:
        raise _bad(f"Unknown or invalid app: {exc}") from None
    if not p.redirect_uri or not redirect_uri_matches(client_redirect_uris(client), p.redirect_uri):
        raise _bad("The app's return address isn't one it registered")
    if p.response_type != "code":
        raise _bad("Unsupported response_type")
    if p.code_challenge_method != "S256" or not p.code_challenge or not _CHALLENGE_RE.match(p.code_challenge):
        raise _bad("The app must use PKCE with S256")
    _check_resource(p.resource, base)
    scopes = normalize_scope(p.scope)
    if not scopes:
        raise _bad("The app asked for no permission Pocketman knows")
    return client, scopes


def _with_query(uri: str, params: dict) -> str:
    parts = urlsplit(uri)
    query = parse_qsl(parts.query, keep_blank_values=True) + [(k, v) for k, v in params.items() if v is not None]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))


@router.get("/api/oauth/authorize")
def authorize_preview(
    request: Request,
    params: AuthorizeParams = Depends(),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """What the consent screen shows: which app, where it sends you back, and
    what it asks for. Fails (without redirecting) if anything is off."""
    _require_enabled()
    client, scopes = _validate(db, params, public_base_url(request))
    return {
        "client_name": client.client_name,
        "client_id": client.client_id,
        "verified_domain": display_host(client.client_id) if client.is_metadata_document else None,
        "redirect_host": display_host(params.redirect_uri or ""),
        "scopes": scopes,
        "username": user.username,
    }


@router.post("/api/oauth/authorize")
def authorize_decide(
    request: Request,
    body: AuthorizeDecision,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    """The user's answer on the consent screen. Returns where to send the browser."""
    _require_enabled()
    base = public_base_url(request)
    client, scopes = _validate(db, body, base)
    redirect_uri = body.redirect_uri or ""
    if not body.approve:
        return {
            "redirect_to": _with_query(
                redirect_uri,
                {"error": "access_denied", "error_description": "The user declined", "state": body.state, "iss": base},
            )
        }
    if body.granted_scope is not None:
        chosen = normalize_scope(body.granted_scope, default=())
        scopes = [s for s in scopes if s in chosen]
        if not scopes:
            raise _bad("Pick at least read access")

    code = secrets.token_urlsafe(32)
    db.add(
        OAuthCode(
            code_hash=hash_secret(code),
            client_id=client.client_id,
            user_id=user.id,
            redirect_uri=redirect_uri,
            code_challenge=body.code_challenge or "",
            scope=scope_string(scopes),
            resource=body.resource or None,
            expires_at=utcnow() + timedelta(seconds=settings.OAUTH_CODE_SECONDS),
        )
    )
    db.commit()
    return {"redirect_to": _with_query(redirect_uri, {"code": code, "state": body.state, "iss": base})}


# --------------------------------------------------------------------- token


def _client_credentials(request: Request, form: dict) -> tuple[str | None, str | None]:
    """client_id/secret from HTTP Basic (client_secret_basic) or the form."""
    header = request.headers.get("authorization", "")
    if header.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(header[6:].strip()).decode("utf-8")
            cid, _, secret = decoded.partition(":")
            return unquote_plus(cid), unquote_plus(secret)
        except (ValueError, binascii.Error, UnicodeDecodeError):
            return None, None
    return form.get("client_id"), form.get("client_secret")


def _pkce_ok(verifier: str | None, challenge: str) -> bool:
    if not verifier or not _PKCE_RE.match(verifier):
        return False
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    expected = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return secrets.compare_digest(expected, challenge)


def _token_response(issued) -> JSONResponse:
    return JSONResponse(
        {
            "access_token": issued.access_token,
            "token_type": "Bearer",
            "expires_in": issued.expires_in,
            "refresh_token": issued.refresh_token,
            "scope": issued.scope,
        },
        headers=_NO_STORE,
    )


@router.post("/api/oauth/token", include_in_schema=False)
async def token(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    _require_enabled()
    form = dict(await request.form())
    form = {k: v for k, v in form.items() if isinstance(v, str)}
    client_id, client_secret = _client_credentials(request, form)
    try:
        client = get_client(db, client_id)
    except ClientError:
        return _oauth_error("invalid_client", "Unknown client", 401)
    if not check_client_secret(client, client_secret):
        return _oauth_error("invalid_client", "Client authentication failed", 401)

    grant_type = form.get("grant_type")
    if grant_type == "authorization_code":
        return _exchange_code(request, db, client, form)
    if grant_type == "refresh_token":
        return _refresh(db, client, form)
    return _oauth_error("unsupported_grant_type", "Use authorization_code or refresh_token")


def _exchange_code(request: Request, db: Session, client: OAuthClient, form: dict) -> JSONResponse:
    code = db.query(OAuthCode).filter(OAuthCode.code_hash == hash_secret(form.get("code") or "")).first()
    if code is None or code.client_id != client.client_id:
        return _oauth_error("invalid_grant", "Unknown authorization code")
    if code.used or (aware(code.expires_at) or utcnow()) <= utcnow():
        return _oauth_error("invalid_grant", "Authorization code expired or already used")
    # single use, whatever happens next
    code.used = True
    db.commit()
    if form.get("redirect_uri") != code.redirect_uri:
        return _oauth_error("invalid_grant", "redirect_uri does not match the authorization request")
    if not _pkce_ok(form.get("code_verifier"), code.code_challenge):
        return _oauth_error("invalid_grant", "PKCE verification failed")
    resource = form.get("resource")
    if resource:
        base = public_base_url(request)
        if resource.rstrip("/") not in (mcp_url(base), base):
            return _oauth_error("invalid_target", "Unknown resource")
    user = db.get(User, code.user_id)
    if user is None:
        return _oauth_error("invalid_grant", "The account no longer exists")
    issued = issue_oauth_tokens(db, user, client.client_id, client.client_name, normalize_scope(code.scope))
    db.commit()
    return _token_response(issued)


def _refresh(db: Session, client: OAuthClient, form: dict) -> JSONResponse:
    raw = form.get("refresh_token") or ""
    row = find_token(db, raw, ("refresh",)) if raw.startswith(REFRESH_PREFIX) else None
    if row is None or row.client_id != client.client_id:
        return _oauth_error("invalid_grant", "Unknown refresh token")
    user = db.get(User, row.user_id)
    if row.revoked_at is not None and row.grant_id:
        # An old refresh token came back: it was copied. End the whole connection.
        revoke_grant(db, row.grant_id)
        db.commit()
        return _oauth_error("invalid_grant", "Refresh token was already used")
    if not is_live(row, user):
        return _oauth_error("invalid_grant", "Refresh token expired or revoked")
    scopes = normalize_scope(row.scope, default=())
    if form.get("scope"):
        narrower = normalize_scope(form["scope"], default=())
        if not set(narrower) <= set(scopes):
            return _oauth_error("invalid_scope", "Can't widen the scope on refresh")
        scopes = narrower
    # rotate: every token of this connection goes, a fresh pair replaces it
    revoke_grant(db, row.grant_id or "")
    issued = issue_oauth_tokens(db, user, client.client_id, client.client_name, scopes, grant_id=row.grant_id)
    db.commit()
    return _token_response(issued)


# ------------------------------------------------------------ revoke/register


@router.post("/api/oauth/revoke", include_in_schema=False)
async def revoke(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    _require_enabled()
    form = {k: v for k, v in (await request.form()).items() if isinstance(v, str)}
    client_id, client_secret = _client_credentials(request, form)
    row = find_token(db, form.get("token") or "", ("access", "refresh"))
    if row is not None and row.grant_id and row.client_id == client_id:
        try:
            client = get_client(db, client_id)
        except ClientError:
            client = None
        if client is not None and check_client_secret(client, client_secret):
            revoke_grant(db, row.grant_id)
            db.commit()
    # RFC 7009: answer 200 either way, so tokens can't be probed
    return JSONResponse({}, headers=_NO_STORE)


@router.post("/api/oauth/register", include_in_schema=False)
async def register(request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    _require_enabled()
    ip_key = f"oauth-register:ip:{client_ip(request)}"
    limiter.check(ip_key, settings.OAUTH_REGISTER_IP_MAX, settings.OAUTH_REGISTER_WINDOW_SECONDS)
    limiter.hit(ip_key)
    try:
        body = await request.json()
    except ValueError:
        return _oauth_error("invalid_client_metadata", "Body must be JSON")
    try:
        response = register_client(db, body)
    except ClientError as exc:
        error = "invalid_redirect_uri" if "redirect" in str(exc) else "invalid_client_metadata"
        return _oauth_error(error, str(exc))
    return JSONResponse(response, status_code=201, headers=_NO_STORE)


# ---------------------------------------------------------------- 401 helper


def www_authenticate(base: str, error: str | None = None) -> str:
    """The challenge MCP clients follow to find the authorization server."""
    params = [f'resource_metadata="{resource_metadata_url(base)}"', f'scope="{scope_string(list(SCOPES))}"']
    if error:
        params.insert(0, f'error="{error}"')
    return "Bearer " + ", ".join(params)
