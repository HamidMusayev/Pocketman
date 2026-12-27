"""OAuth clients: dynamic registration (RFC 7591) and Client ID Metadata
Documents (an https URL as client_id, the way Claude and ChatGPT identify
themselves), plus the redirect URI rules both share."""

import ipaddress
import json
import secrets
import socket
from datetime import timedelta
from urllib.parse import urlsplit, urlunsplit

import httpx
from sqlalchemy.orm import Session

from app.assistant.tokens import aware, hash_secret, utcnow
from app.config import settings
from app.models.ai_access import OAuthClient

MAX_REDIRECT_URIS = 10
MAX_URI_LEN = 2000
METADATA_MAX_BYTES = 64 * 1024
METADATA_TIMEOUT_SECONDS = 5
METADATA_MAX_AGE = timedelta(hours=24)

LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "[::1]", "::1"}
# Schemes a redirect may never use, whatever the client says.
_FORBIDDEN_SCHEMES = {"javascript", "data", "file", "vbscript", "about", "blob", "ws", "wss", "ftp"}


class ClientError(ValueError):
    """The client or its redirect URI can't be trusted. Never redirect on this."""


def _is_loopback(host: str | None) -> bool:
    return (host or "").lower() in LOOPBACK_HOSTS


def validate_redirect_uri(uri: str) -> str:
    if not isinstance(uri, str) or not uri or len(uri) > MAX_URI_LEN:
        raise ClientError("invalid redirect_uri")
    parts = urlsplit(uri)
    scheme = parts.scheme.lower()
    if parts.fragment:
        raise ClientError("redirect_uri must not have a fragment")
    if scheme == "https":
        if not parts.hostname:
            raise ClientError("redirect_uri needs a host")
    elif scheme == "http":
        # plain http only for apps listening on this computer (Claude Code, VS Code, Cursor)
        if not _is_loopback(parts.hostname):
            raise ClientError("http redirect_uri is only allowed for localhost")
    elif not scheme or scheme in _FORBIDDEN_SCHEMES or not scheme.replace("+", "").replace("-", "").replace(".", "").isalnum():
        raise ClientError("redirect_uri scheme is not allowed")
    if parts.username or parts.password:
        raise ClientError("redirect_uri must not carry credentials")
    return uri


def redirect_uri_matches(registered: list[str], requested: str) -> bool:
    """Exact match, except that a loopback http redirect may use any port
    (RFC 8252 section 7.3): CLI apps pick a free port at sign-in time."""
    if requested in registered:
        return True
    req = urlsplit(requested)
    if req.scheme != "http" or not _is_loopback(req.hostname):
        return False
    for uri in registered:
        reg = urlsplit(uri)
        if (
            reg.scheme == "http"
            and _is_loopback(reg.hostname)
            and (reg.hostname or "").lower() == (req.hostname or "").lower()
            and reg.path == req.path
            and reg.query == req.query
        ):
            return True
    return False


def client_redirect_uris(client: OAuthClient) -> list[str]:
    try:
        uris = json.loads(client.redirect_uris)
    except ValueError:
        return []
    return [u for u in uris if isinstance(u, str)]


def display_host(uri: str) -> str:
    parts = urlsplit(uri)
    if parts.scheme in ("http", "https"):
        return parts.netloc
    return f"{parts.scheme}://{parts.netloc}" if parts.netloc else f"{parts.scheme}:"


# ---------------------------------------------------------------- registration


def register_client(db: Session, body: dict) -> dict:
    """Dynamic client registration. Returns the RFC 7591 response."""
    if not isinstance(body, dict):
        raise ClientError("invalid client metadata")
    uris = body.get("redirect_uris")
    if not isinstance(uris, list) or not uris or len(uris) > MAX_REDIRECT_URIS:
        raise ClientError("redirect_uris must be a list of 1 to 10 URIs")
    uris = [validate_redirect_uri(u) for u in uris]

    grant_types = body.get("grant_types") or ["authorization_code", "refresh_token"]
    if not isinstance(grant_types, list) or not set(grant_types) <= {"authorization_code", "refresh_token"}:
        raise ClientError("only authorization_code and refresh_token grants are supported")
    response_types = body.get("response_types") or ["code"]
    if response_types != ["code"]:
        raise ClientError("only the code response type is supported")
    auth_method = body.get("token_endpoint_auth_method") or "none"
    if auth_method not in ("none", "client_secret_post", "client_secret_basic"):
        raise ClientError("token_endpoint_auth_method is not supported")

    name = body.get("client_name")
    if not isinstance(name, str) or not name.strip():
        name = display_host(uris[0])
    name = name.strip()[:200]

    client_id = "pm_client_" + secrets.token_urlsafe(18)
    secret = secrets.token_urlsafe(32) if auth_method != "none" else None
    now = utcnow()
    db.add(
        OAuthClient(
            client_id=client_id,
            client_name=name,
            redirect_uris=json.dumps(uris),
            secret_hash=hash_secret(secret) if secret else None,
            is_metadata_document=False,
            created_at=now,
            refreshed_at=now,
        )
    )
    db.commit()
    response = {
        "client_id": client_id,
        "client_id_issued_at": int(now.timestamp()),
        "client_name": name,
        "redirect_uris": uris,
        "grant_types": grant_types,
        "response_types": ["code"],
        "token_endpoint_auth_method": auth_method,
    }
    if secret:
        response["client_secret"] = secret
        response["client_secret_expires_at"] = 0
    return response


# ------------------------------------------------- client ID metadata documents


def is_metadata_url(client_id: str) -> bool:
    return client_id.startswith("https://")


def _check_metadata_url(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ClientError("client_id URL must be https without credentials")
    if parts.fragment or not parts.path or parts.path == "/":
        raise ClientError("client_id URL must have a path")
    if any(seg in (".", "..") for seg in parts.path.split("/")):
        raise ClientError("client_id URL must not have dot segments")
    if len(url) > 512:
        raise ClientError("client_id URL is too long")


def _public_address(host: str, port: int) -> str:
    """Resolve `host` once and return an address to connect to, if every
    address it has is public. Don't let a client_id make this server fetch
    something on its own network."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ClientError("client_id host can't be resolved") from exc
    addrs = [ipaddress.ip_address(info[4][0]) for info in infos]
    if not addrs:
        raise ClientError("client_id host can't be resolved")
    for addr in addrs:
        if not addr.is_global:
            raise ClientError("client_id host is not a public address")
    return str(addrs[0])


def _assert_public_host(host: str, port: int) -> None:
    _public_address(host, port)


def fetch_metadata_document(url: str) -> dict:
    """Download and check a client ID metadata document. Patched in tests.

    The connection goes to the address that was checked, not to a second DNS
    lookup, so a name that answers with a public address first and a private
    one a moment later (DNS rebinding) can't reach the internal network. TLS
    is still verified against the real host name (SNI)."""
    parts = urlsplit(url)
    host = parts.hostname or ""
    port = parts.port or 443
    addr = _public_address(host, port)
    ip_host = f"[{addr}]" if ":" in addr else addr
    pinned = urlunsplit(("https", f"{ip_host}:{port}", parts.path, parts.query, ""))
    headers = {"Accept": "application/json", "Host": parts.netloc}
    try:
        with httpx.Client(timeout=METADATA_TIMEOUT_SECONDS, follow_redirects=False, trust_env=False) as http:
            with http.stream("GET", pinned, headers=headers, extensions={"sni_hostname": host}) as resp:
                if resp.status_code != 200:
                    raise ClientError("client metadata document could not be fetched")
                body = b""
                for chunk in resp.iter_bytes():
                    body += chunk
                    if len(body) > METADATA_MAX_BYTES:
                        raise ClientError("client metadata document is too large")
    except httpx.HTTPError as exc:
        raise ClientError("client metadata document could not be fetched") from exc
    try:
        doc = json.loads(body)
    except ValueError as exc:
        raise ClientError("client metadata document is not JSON") from exc
    if not isinstance(doc, dict):
        raise ClientError("client metadata document is not a JSON object")
    return doc


def _client_from_document(url: str, doc: dict) -> tuple[str, list[str]]:
    if doc.get("client_id") != url:
        raise ClientError("client metadata document has a different client_id")
    uris = doc.get("redirect_uris")
    if not isinstance(uris, list) or not uris or len(uris) > MAX_REDIRECT_URIS:
        raise ClientError("client metadata document needs redirect_uris")
    uris = [validate_redirect_uri(u) for u in uris]
    if (doc.get("token_endpoint_auth_method") or "none") != "none":
        raise ClientError("only public clients can use a client metadata document")
    name = doc.get("client_name")
    if not isinstance(name, str) or not name.strip():
        name = urlsplit(url).hostname or url
    return name.strip()[:200], uris


def get_client(db: Session, client_id: str | None) -> OAuthClient:
    """The client for `client_id`, fetching (or refreshing) its metadata
    document when client_id is an https URL."""
    if not client_id or len(client_id) > 512:
        raise ClientError("unknown client_id")
    client = db.query(OAuthClient).filter(OAuthClient.client_id == client_id).first()
    if not is_metadata_url(client_id):
        if client is None:
            raise ClientError("unknown client_id")
        return client

    if not settings.OAUTH_ALLOW_CLIENT_METADATA_URLS:
        raise ClientError("client_id URLs are not accepted on this server")
    _check_metadata_url(client_id)
    refreshed = aware(client.refreshed_at) if client else None
    if client is not None and refreshed and utcnow() - refreshed < METADATA_MAX_AGE:
        return client
    name, uris = _client_from_document(client_id, fetch_metadata_document(client_id))
    now = utcnow()
    if client is None:
        client = OAuthClient(
            client_id=client_id, client_name=name, redirect_uris=json.dumps(uris),
            secret_hash=None, is_metadata_document=True, created_at=now, refreshed_at=now,
        )
        db.add(client)
    else:
        client.client_name = name
        client.redirect_uris = json.dumps(uris)
        client.refreshed_at = now
    db.commit()
    db.refresh(client)
    return client


def check_client_secret(client: OAuthClient, secret: str | None) -> bool:
    if client.secret_hash is None:
        return True  # public client: PKCE is the proof
    if not secret:
        return False
    return secrets.compare_digest(client.secret_hash, hash_secret(secret))
