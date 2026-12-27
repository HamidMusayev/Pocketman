"""Settings > AI assistants: the MCP address, personal tokens and connected apps."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.assistant.tokens import (
    READ,
    WRITE,
    aware,
    create_personal_token,
    is_live,
    normalize_scope,
    revoke_client_for_user,
    utcnow,
)
from app.assistant.urls import mcp_url, public_base_url
from app.config import settings
from app.database import get_db
from app.models.ai_access import ApiToken
from app.models.user import User
from app.routers.auth import check_current_password
from app.security import get_current_user

router = APIRouter(prefix="/api/ai-access", tags=["ai-access"])

MAX_PERSONAL_TOKENS = 20


class TokenCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    # asked again so a stolen session can't mint a long-lived token for itself
    password: str = Field(min_length=1, max_length=200)
    write: bool = False
    expires_in_days: int | None = Field(default=90, ge=1, le=3650)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name cannot be empty")
        return v


class TokenItem(BaseModel):
    id: int
    name: str
    prefix: str
    scopes: list[str]
    created_at: datetime
    expires_at: datetime | None
    last_used_at: datetime | None


class ConnectionItem(BaseModel):
    client_id: str
    name: str
    scopes: list[str]
    connected_at: datetime
    last_used_at: datetime | None


class AiAccessResponse(BaseModel):
    enabled: bool
    mcp_url: str
    tokens: list[TokenItem]
    connections: list[ConnectionItem]


class TokenCreated(BaseModel):
    token: str
    item: TokenItem


class RevokeConnection(BaseModel):
    client_id: str = Field(min_length=1, max_length=512)


def _token_item(row: ApiToken) -> TokenItem:
    return TokenItem(
        id=row.id,
        name=row.name,
        prefix=row.prefix,
        scopes=normalize_scope(row.scope, default=()),
        created_at=aware(row.created_at),
        expires_at=aware(row.expires_at),
        last_used_at=aware(row.last_used_at),
    )


def _require_enabled() -> None:
    if not settings.MCP_ENABLED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI assistant access is turned off")


@router.get("", response_model=AiAccessResponse)
def get_ai_access(
    request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> AiAccessResponse:
    rows = (
        db.query(ApiToken)
        .filter(ApiToken.user_id == user.id, ApiToken.kind.in_(("personal", "refresh")))
        .order_by(ApiToken.created_at.desc(), ApiToken.id.desc())
        .all()
    )
    tokens = [_token_item(r) for r in rows if r.kind == "personal" and is_live(r, user)]
    connections: dict[str, ConnectionItem] = {}
    for r in rows:
        if r.kind != "refresh" or not r.client_id or not is_live(r, user):
            continue
        current = connections.get(r.client_id)
        item = ConnectionItem(
            client_id=r.client_id,
            name=r.name,
            scopes=normalize_scope(r.scope, default=()),
            connected_at=aware(r.created_at),
            last_used_at=aware(r.last_used_at),
        )
        if current is None or (item.last_used_at or item.connected_at) > (current.last_used_at or current.connected_at):
            connections[r.client_id] = item
    return AiAccessResponse(
        enabled=settings.MCP_ENABLED,
        mcp_url=mcp_url(public_base_url(request)),
        tokens=tokens,
        connections=list(connections.values()),
    )


@router.post("/tokens", response_model=TokenCreated, status_code=status.HTTP_201_CREATED)
def create_token(
    body: TokenCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> TokenCreated:
    """A personal token, shown once, for MCP clients that take a static
    `Authorization: Bearer` header."""
    _require_enabled()
    check_current_password(user, body.password)
    live = [
        r for r in db.query(ApiToken).filter(ApiToken.user_id == user.id, ApiToken.kind == "personal").all()
        if is_live(r, user)
    ]
    if len(live) >= MAX_PERSONAL_TOKENS:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Too many tokens; revoke one first")
    scopes = [READ, WRITE] if body.write else [READ]
    raw, row = create_personal_token(db, user, body.name, scopes, body.expires_in_days)
    return TokenCreated(token=raw, item=_token_item(row))


@router.delete("/tokens/{token_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_token(token_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> None:
    row = (
        db.query(ApiToken)
        .filter(ApiToken.id == token_id, ApiToken.user_id == user.id, ApiToken.kind == "personal")
        .first()
    )
    if row is None or row.revoked_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Token not found")
    row.revoked_at = utcnow()
    db.commit()


@router.post("/connections/revoke", status_code=status.HTTP_204_NO_CONTENT)
def revoke_connection(
    body: RevokeConnection, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> None:
    """Disconnect an app (Claude, ChatGPT, ...): all its tokens stop working."""
    if revoke_client_for_user(db, user.id, body.client_id) == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connection not found")
    db.commit()
