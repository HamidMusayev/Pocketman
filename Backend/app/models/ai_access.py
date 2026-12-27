"""Access for AI assistants over MCP: OAuth clients, authorization codes and tokens.

Every secret (access/refresh token, personal token, authorization code, client
secret) is stored only as its SHA-256 hash, so a copy of the database can't be
used to call the API.
"""

from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class OAuthClient(Base):
    """An MCP client (Claude, ChatGPT, Cursor, ...). Either registered through
    dynamic client registration, or known by its client ID metadata document
    URL (CIMD), whose document is cached here."""

    __tablename__ = "oauth_clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    client_name: Mapped[str] = mapped_column(String(200), nullable=False)
    # JSON list of exact redirect URIs
    redirect_uris: Mapped[str] = mapped_column(Text, nullable=False)
    # NULL for public clients (token_endpoint_auth_method "none")
    secret_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_metadata_document: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    refreshed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


class OAuthCode(Base):
    """A one-time authorization code, valid for a few minutes."""

    __tablename__ = "oauth_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    code_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    client_id: Mapped[str] = mapped_column(String(512), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    redirect_uri: Mapped[str] = mapped_column(Text, nullable=False)
    code_challenge: Mapped[str] = mapped_column(String(128), nullable=False)
    scope: Mapped[str] = mapped_column(String(100), nullable=False)
    resource: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class ApiToken(Base):
    """A bearer token for /mcp.

    kind:
      - "personal": made by the user in Settings, for clients that take a
        static token (Claude Code, Cursor, scripts). Lives until revoked or
        until its optional expiry.
      - "access" / "refresh": issued to an OAuth client. Tokens of one
        authorization share a `grant_id`, so revoking a client or detecting a
        replayed refresh token can drop the whole chain. They also stop
        working when the user's token_version changes (password change,
        "sign out everywhere").
    """

    __tablename__ = "api_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    # first characters of the token, shown in Settings so the user can tell them apart
    prefix: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    scope: Mapped[str] = mapped_column(String(100), nullable=False)
    client_id: Mapped[str | None] = mapped_column(String(512), nullable=True, index=True)
    grant_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    user_token_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
