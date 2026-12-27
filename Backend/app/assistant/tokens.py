"""Tokens for the MCP endpoint: personal tokens and OAuth access/refresh tokens.

Tokens are random strings with a readable prefix (pm_pat_, pm_at_, pm_rt_). Only
their SHA-256 hash is stored, so lookups are by hash and a leaked database
can't be replayed against the API.
"""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.models.ai_access import ApiToken
from app.models.user import User

READ = "read"
WRITE = "write"
SCOPES = (READ, WRITE)

PERSONAL_PREFIX = "pm_pat_"
ACCESS_PREFIX = "pm_at_"
REFRESH_PREFIX = "pm_rt_"

# last_used_at is a hint for the Settings page, not an audit log: don't write
# to SQLite on every single tool call.
_LAST_USED_RESOLUTION = timedelta(minutes=1)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def aware(dt: datetime | None) -> datetime | None:
    """SQLite hands DateTime(timezone=True) back without tzinfo; it is UTC."""
    if dt is None or dt.tzinfo is not None:
        return dt
    return dt.replace(tzinfo=timezone.utc)


def hash_secret(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def new_secret(prefix: str = "") -> str:
    return prefix + secrets.token_urlsafe(32)


def normalize_scope(raw: str | None, default: tuple[str, ...] = SCOPES) -> list[str]:
    """Known scopes from a space-separated string, in canonical order. `write`
    implies `read`: a client that can add expenses can also see them."""
    requested = set((raw or "").split()) if raw else set(default)
    granted = [s for s in SCOPES if s in requested]
    if WRITE in granted and READ not in granted:
        granted.insert(0, READ)
    return granted


def scope_string(scopes: list[str]) -> str:
    return " ".join(s for s in SCOPES if s in scopes)


def _store(
    db: Session,
    user: User,
    *,
    kind: str,
    prefix: str,
    name: str,
    scopes: list[str],
    expires_at: datetime | None,
    client_id: str | None = None,
    grant_id: str | None = None,
) -> str:
    raw = new_secret(prefix)
    db.add(
        ApiToken(
            user_id=user.id,
            kind=kind,
            token_hash=hash_secret(raw),
            prefix=raw[: len(prefix) + 4],
            name=name[:100],
            scope=scope_string(scopes),
            client_id=client_id,
            grant_id=grant_id,
            user_token_version=None if kind == "personal" else user.token_version,
            expires_at=expires_at,
        )
    )
    return raw


def create_personal_token(
    db: Session, user: User, name: str, scopes: list[str], expires_in_days: int | None
) -> tuple[str, ApiToken]:
    expires_at = utcnow() + timedelta(days=expires_in_days) if expires_in_days else None
    raw = _store(
        db, user, kind="personal", prefix=PERSONAL_PREFIX, name=name, scopes=scopes, expires_at=expires_at
    )
    db.commit()
    row = db.query(ApiToken).filter(ApiToken.token_hash == hash_secret(raw)).one()
    return raw, row


@dataclass
class IssuedTokens:
    access_token: str
    refresh_token: str
    expires_in: int
    scope: str


def issue_oauth_tokens(
    db: Session, user: User, client_id: str, client_name: str, scopes: list[str], grant_id: str | None = None
) -> IssuedTokens:
    """A new access + refresh token pair for one authorization (`grant_id`). The
    caller commits."""
    grant_id = grant_id or secrets.token_hex(16)
    access_ttl = timedelta(minutes=settings.OAUTH_ACCESS_TOKEN_MINUTES)
    now = utcnow()
    access = _store(
        db, user, kind="access", prefix=ACCESS_PREFIX, name=client_name, scopes=scopes,
        expires_at=now + access_ttl, client_id=client_id, grant_id=grant_id,
    )
    refresh = _store(
        db, user, kind="refresh", prefix=REFRESH_PREFIX, name=client_name, scopes=scopes,
        expires_at=now + timedelta(days=settings.OAUTH_REFRESH_TOKEN_DAYS),
        client_id=client_id, grant_id=grant_id,
    )
    return IssuedTokens(
        access_token=access,
        refresh_token=refresh,
        expires_in=int(access_ttl.total_seconds()),
        scope=scope_string(scopes),
    )


def find_token(db: Session, raw: str, kinds: tuple[str, ...]) -> ApiToken | None:
    """The stored row for `raw`, if it is of one of `kinds` — revoked or not."""
    if not raw or len(raw) > 200:
        return None
    row = db.query(ApiToken).filter(ApiToken.token_hash == hash_secret(raw)).first()
    if row is None or row.kind not in kinds:
        return None
    return row


def is_live(row: ApiToken, user: User | None) -> bool:
    if user is None or row.revoked_at is not None:
        return False
    expires_at = aware(row.expires_at)
    if expires_at is not None and expires_at <= utcnow():
        return False
    # OAuth tokens are sessions: a password change or "sign out everywhere" ends them.
    if row.kind != "personal" and row.user_token_version != user.token_version:
        return False
    return True


@dataclass
class Principal:
    user_id: int
    scopes: list[str]
    client_id: str | None
    token_kind: str

    @property
    def can_write(self) -> bool:
        return WRITE in self.scopes


def authenticate_bearer(db: Session, raw: str) -> Principal | None:
    """Resolve an `Authorization: Bearer` value sent to /mcp."""
    row = find_token(db, raw, ("personal", "access"))
    if row is None:
        return None
    user = db.get(User, row.user_id)
    if not is_live(row, user):
        return None
    now = utcnow()
    last = aware(row.last_used_at)
    if last is None or now - last >= _LAST_USED_RESOLUTION:
        row.last_used_at = now
        if row.grant_id:
            # keep the connection's "last used" on the long-lived refresh row too
            db.query(ApiToken).filter(
                ApiToken.grant_id == row.grant_id, ApiToken.kind == "refresh", ApiToken.revoked_at.is_(None)
            ).update({ApiToken.last_used_at: now}, synchronize_session=False)
        db.commit()
    return Principal(
        user_id=row.user_id,
        scopes=normalize_scope(row.scope, default=()),
        client_id=row.client_id,
        token_kind=row.kind,
    )


def revoke_grant(db: Session, grant_id: str) -> None:
    db.query(ApiToken).filter(ApiToken.grant_id == grant_id, ApiToken.revoked_at.is_(None)).update(
        {ApiToken.revoked_at: utcnow()}, synchronize_session=False
    )


def revoke_client_for_user(db: Session, user_id: int, client_id: str) -> int:
    return (
        db.query(ApiToken)
        .filter(
            ApiToken.user_id == user_id,
            ApiToken.client_id == client_id,
            ApiToken.kind.in_(("access", "refresh")),
            ApiToken.revoked_at.is_(None),
        )
        .update({ApiToken.revoked_at: utcnow()}, synchronize_session=False)
    )


def revoke_personal_tokens(db: Session, user_id: int) -> int:
    """End every personal token of a user. Used when the password changes or
    the user signs out everywhere, so a token made with a stolen session
    doesn't outlive the clean-up. The caller commits."""
    return (
        db.query(ApiToken)
        .filter(ApiToken.user_id == user_id, ApiToken.kind == "personal", ApiToken.revoked_at.is_(None))
        .update({ApiToken.revoked_at: utcnow()}, synchronize_session=False)
    )
