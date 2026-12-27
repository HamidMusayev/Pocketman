import re

from starlette.requests import HTTPConnection

from app.config import settings

MCP_PATH = "/mcp"
AUTHORIZE_PAGE_PATH = "/oauth/authorize"  # served by the web app, which shows the consent screen

_HOST_RE = re.compile(r"^[A-Za-z0-9.\-\[\]:]{1,253}$")


def public_base_url(conn: HTTPConnection) -> str:
    """https://pocketman.example.com — from PUBLIC_URL, or from the request as
    nginx forwards it (Host, X-Forwarded-Proto)."""
    if settings.PUBLIC_URL.strip():
        return settings.PUBLIC_URL.strip().rstrip("/")
    headers = conn.headers
    proto = (headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower() or conn.url.scheme
    if proto not in ("http", "https"):
        proto = "https"
    host = (headers.get("x-forwarded-host") or "").split(",")[0].strip() or headers.get("host") or conn.url.netloc
    if not _HOST_RE.match(host):
        host = conn.url.netloc
    return f"{proto}://{host}"


def mcp_url(base: str) -> str:
    return base + MCP_PATH


def resource_metadata_url(base: str) -> str:
    return base + "/.well-known/oauth-protected-resource" + MCP_PATH
