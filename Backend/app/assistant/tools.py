"""The MCP server: Pocketman's tools for AI assistants.

Each tool calls the same router/service code the web app uses, with the
signed-in user from the bearer token, so ownership checks and validation are
exactly the app's. Tools that change data are hidden from read-only tokens.
"""

from collections.abc import Callable, Generator
from contextlib import contextmanager
from datetime import date as Date
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations
from pydantic import Field, ValidationError
from sqlalchemy.orm import Session

from app.assistant.tokens import Principal
from app.constants import MAX_PAGE_SIZE
from app.database import get_db
from app.models.account import Account
from app.models.category import Category
from app.models.settings import Settings as SettingsModel
from app.models.user import User
from app.ownership import owned_query

INSTRUCTIONS = """\
Pocketman is the user's personal finance tracker: income, expenses and
transfers between their accounts, categories with monthly budgets, planned and
recurring items, and savings goals. It only keeps records; it never moves real
money.

Amounts are positive numbers in the user's currency (see `currency` in
list_accounts). Dates are YYYY-MM-DD. "This month" is period="monthly" with no
year/month. Look up category and account names with list_categories and
list_accounts, or pass the name and Pocketman matches it. A transaction dated
in the future is saved as a planned item, the way the app does it.
Before deleting anything, confirm with the user."""

PRINCIPAL_STATE_KEY = "pocketman_principal"

# Set by app.assistant.transport.install(): yields a Session the same way the
# FastAPI dependency (or a test override of it) does.
_db_provider: Callable[[], Generator[Session, None, None]] = get_db


def set_db_provider(provider: Callable[[], Generator[Session, None, None]]) -> None:
    global _db_provider
    _db_provider = provider


@contextmanager
def _session() -> Generator[Session, None, None]:
    gen = _db_provider()
    db = next(gen)
    try:
        yield db
    finally:
        gen.close()


def _principal(ctx: Context | None) -> Principal | None:
    try:
        request = ctx.request_context.request if ctx is not None else None
    except ValueError:
        return None
    if request is None:
        return None
    return getattr(request.state, PRINCIPAL_STATE_KEY, None)


def _error_text(exc: Exception) -> str:
    if isinstance(exc, HTTPException):
        detail = exc.detail
        return detail if isinstance(detail, str) else str(detail)
    if isinstance(exc, ValidationError):
        first = exc.errors()[0]
        field = ".".join(str(p) for p in first.get("loc", ()) if p != "__root__")
        msg = str(first.get("msg", "invalid value")).replace("Value error, ", "")
        return f"{field}: {msg}" if field else msg
    return str(exc)


@contextmanager
def _as_user(ctx: Context, write: bool = False) -> Generator[tuple[Session, User], None, None]:
    principal = _principal(ctx)
    if principal is None:
        raise ToolError("Not signed in")
    if write and not principal.can_write:
        raise ToolError("This connection is read-only. Reconnect with write access to change data.")
    with _session() as db:
        user = db.get(User, principal.user_id)
        if user is None:
            raise ToolError("Not signed in")
        try:
            yield db, user
        except (HTTPException, ValidationError, ValueError) as exc:
            db.rollback()
            raise ToolError(_error_text(exc)) from None


def _json(value: Any) -> Any:
    return jsonable_encoder(value, custom_encoder={Decimal: lambda d: float(d)})


def _currency(db: Session, user: User) -> str:
    row = db.query(SettingsModel).filter(SettingsModel.user_id == user.id).first()
    return row.currency_symbol if row else "$"


def _find_by_name(db: Session, user: User, model, name: str, label: str, extra=None):
    q = owned_query(db, model, user.id)
    if extra is not None:
        q = q.filter(extra)
    matches = [row for row in q.all() if row.name.strip().lower() == name.strip().lower()]
    if len(matches) == 1:
        return matches[0]
    names = ", ".join(sorted(row.name for row in q.all()))
    raise ToolError(f"No {label} called '{name}'. Available: {names}")


def _category_id(db: Session, user: User, category_id: int | None, category: str | None, type_: str) -> int:
    if category_id is not None:
        return category_id
    if category:
        return _find_by_name(db, user, Category, category, f"{type_} category", Category.type == type_).id
    raise ToolError("Give category_id or category (its name)")


def _account_id(db: Session, user: User, account_id: int | None, account: str | None) -> int:
    if account_id is not None:
        return account_id
    if account:
        return _find_by_name(db, user, Account, account, "account").id
    first = owned_query(db, Account, user.id).order_by(Account.id).first()
    if first is None:
        raise ToolError("The user has no account yet")
    return first.id


Period = Literal["monthly", "all", "range"]
PeriodArg = Annotated[Period, Field(description='"monthly" for one month (default: this month), "all" for everything')]
YearArg = Annotated[int | None, Field(default=None, ge=1900, le=2999, description="Year, with period=monthly")]
MonthArg = Annotated[int | None, Field(default=None, ge=1, le=12, description="Month 1-12, with period=monthly")]
Tags = Annotated[list[str] | None, Field(default=None, description="Tags without #, e.g. ['travel']")]


def _period(period: str, year: int | None, month: int | None) -> tuple[str, int | None, int | None]:
    """period="monthly" without year/month means this month."""
    if period == "monthly":
        today = Date.today()
        return period, year or today.year, month or today.month
    return period, year, month


def _read(title: str) -> ToolAnnotations:
    return ToolAnnotations(title=title, read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)


def _write(title: str, destructive: bool = False, idempotent: bool = False) -> ToolAnnotations:
    return ToolAnnotations(
        title=title, read_only_hint=False, destructive_hint=destructive, idempotent_hint=idempotent, open_world_hint=False
    )


class PocketmanMCP(MCPServer):
    """Lists only the tools the caller's token may use."""

    write_tools: set[str] = set()

    async def _handle_list_tools(self, ctx, params):  # type: ignore[override]
        result = await super()._handle_list_tools(ctx, params)
        request = getattr(ctx, "request", None)
        principal = getattr(request.state, PRINCIPAL_STATE_KEY, None) if request is not None else None
        if principal is None or not principal.can_write:
            result.tools = [t for t in result.tools if t.name not in self.write_tools]
        return result


mcp = PocketmanMCP(
    name="pocketman",
    title="Pocketman",
    description="Personal finance tracker: transactions, budgets, accounts, planned items and goals.",
    instructions=INSTRUCTIONS,
    version="1.0.0",
    log_level=None,
)


def write_tool(title: str, destructive: bool = False, idempotent: bool = False):
    def decorator(fn):
        PocketmanMCP.write_tools.add(fn.__name__)
        return mcp.tool(title=title, annotations=_write(title, destructive, idempotent))(fn)

    return decorator


def read_tool(title: str):
    return mcp.tool(title=title, annotations=_read(title))


# ---------------------------------------------------------------------- read


@read_tool("Get income, expenses and balance")
def get_summary(ctx: Context, period: PeriodArg = "monthly", year: YearArg = None, month: MonthArg = None) -> dict:
    """Income, expenses and net for a month (default: this month) or for all time."""
    from app.services.stats import get_summary as service

    with _as_user(ctx) as (db, user):
        return _json({**service(db, user.id, *_period(period, year, month)), "currency": _currency(db, user)})


@read_tool("Search transactions")
def search_transactions(
    ctx: Context,
    search: Annotated[str | None, Field(default=None, max_length=200, description="Text in the description or note")] = None,
    type: Literal["income", "expense", "transfer"] | None = None,
    category_id: int | None = None,
    account_id: int | None = None,
    tag: str | None = None,
    period: PeriodArg = "all",
    year: YearArg = None,
    month: MonthArg = None,
    limit: Annotated[int, Field(ge=1, le=MAX_PAGE_SIZE)] = 25,
    offset: Annotated[int, Field(ge=0)] = 0,
) -> dict:
    """Transactions, newest first, with optional filters. `total` is the number of
    matches; page with limit/offset."""
    from app.services.transactions import filtered_query, query_transactions, to_response_dict

    period, year, month = _period(period, year, month)
    filters = dict(
        period=period, year=year, month=month, search=search,
        category_id=category_id, account_id=account_id, type_=type, tag=tag,
    )
    with _as_user(ctx) as (db, user):
        total = filtered_query(db, user.id, **filters).count()
        rows = query_transactions(db, user.id, limit=limit, offset=offset, **filters)
        return _json({"total": total, "items": [to_response_dict(t) for t in rows], "currency": _currency(db, user)})


@read_tool("Spending by category")
def get_category_breakdown(
    ctx: Context,
    type: Literal["expense", "income"] = "expense",
    period: PeriodArg = "monthly",
    year: YearArg = None,
    month: MonthArg = None,
) -> dict:
    """How much went to (or came from) each category in the period."""
    from app.services.stats import get_category_breakdown as service

    with _as_user(ctx) as (db, user):
        return _json({"items": service(db, user.id, *_period(period, year, month), type), "currency": _currency(db, user)})


@read_tool("Budget status")
def get_budget_status(ctx: Context, period: PeriodArg = "monthly", year: YearArg = None, month: MonthArg = None) -> dict:
    """Each expense category's spend against its monthly budget (pct_used)."""
    from app.services.categories import budget_summary

    with _as_user(ctx) as (db, user):
        return _json({**budget_summary(db, user.id, *_period(period, year, month)), "currency": _currency(db, user)})


@read_tool("List accounts and balances")
def list_accounts(ctx: Context) -> dict:
    """The user's accounts with their balances, plus the currency symbol."""
    from app.routers.accounts import list_accounts as route

    with _as_user(ctx) as (db, user):
        return _json({"items": route(db=db, user=user), "currency": _currency(db, user)})


@read_tool("List categories")
def list_categories(ctx: Context) -> dict:
    """Income and expense categories with their ids and monthly budgets."""
    from app.routers.categories import list_categories as route

    with _as_user(ctx) as (db, user):
        items = [
            {"id": c.id, "name": c.name, "type": c.type, "budget": c.budget}
            for c in route(db=db, user=user)
        ]
        return _json({"items": items})


@read_tool("List tags")
def list_tags(ctx: Context) -> dict:
    """Tags with how many transactions use them and their totals."""
    from app.routers.tags import list_tags as route

    with _as_user(ctx) as (db, user):
        return _json({"items": route(db=db, user=user)})


@read_tool("List savings goals")
def list_goals(ctx: Context) -> dict:
    """Savings goals with target, saved amount and progress."""
    from app.routers.goals import list_goals as route

    with _as_user(ctx) as (db, user):
        return _json({"items": route(db=db, user=user), "currency": _currency(db, user)})


@read_tool("List planned and due items")
def list_planned(ctx: Context) -> dict:
    """Planned income/expenses and due recurring payments, soonest first. Items
    with due_date today or earlier are waiting for the user to confirm."""
    from app.routers.planned import list_planned as route

    with _as_user(ctx) as (db, user):
        return _json({"today": Date.today(), "items": route(db=db, user=user)})


@read_tool("Forecast month-end balance")
def get_forecast(ctx: Context) -> dict:
    """Balance now, planned income and expenses to month end, and the expected balance."""
    from app.routers.planned import get_forecast as route

    with _as_user(ctx) as (db, user):
        return _json({**route(db=db, user=user), "currency": _currency(db, user)})


@read_tool("Monthly report")
def get_monthly_report(ctx: Context, year: YearArg = None, month: MonthArg = None) -> dict:
    """A month compared with the month before: totals, categories, biggest items."""
    from app.routers.stats import monthly_report as route

    with _as_user(ctx) as (db, user):
        return _json({**route(year=year, month=month, db=db, user=user), "currency": _currency(db, user)})


# --------------------------------------------------------------------- write


@write_tool("Add income or expense")
def add_transaction(
    ctx: Context,
    type: Literal["income", "expense"],
    amount: Annotated[float, Field(gt=0, description="Positive amount")],
    description: Annotated[str, Field(min_length=1, max_length=500)],
    category_id: int | None = None,
    category: Annotated[str | None, Field(default=None, description="Category name, instead of category_id")] = None,
    account_id: int | None = None,
    account: Annotated[str | None, Field(default=None, description="Account name; default is the first account")] = None,
    date: Annotated[Date | None, Field(default=None, description="YYYY-MM-DD, default today")] = None,
    note: Annotated[str | None, Field(default=None, max_length=2000)] = None,
    tags: Tags = None,
) -> dict:
    """Record an income or an expense. A future date saves it as a planned item."""
    from app.routers.planned import create_planned
    from app.routers.transactions import create_transaction
    from app.schemas.planned import PlannedCreate
    from app.schemas.transaction import TransactionCreate

    with _as_user(ctx, write=True) as (db, user):
        when = date or Date.today()
        data = dict(
            type=type, amount=str(amount), description=description, note=note, tags=tags or [],
            category_id=_category_id(db, user, category_id, category, type),
            account_id=_account_id(db, user, account_id, account), date=when,
        )
        if when > Date.today():
            item = create_planned(body=PlannedCreate(**data), db=db, user=user)
            return _json({"planned": True, "item": item})
        txn = create_transaction(body=TransactionCreate(**data), db=db, user=user)
        return _json({"planned": False, "transaction": txn})


@write_tool("Record a transfer between own accounts")
def add_transfer(
    ctx: Context,
    amount: Annotated[float, Field(gt=0)],
    from_account_id: int | None = None,
    from_account: str | None = None,
    to_account_id: int | None = None,
    to_account: str | None = None,
    description: Annotated[str, Field(min_length=1, max_length=500)] = "Transfer",
    date: Annotated[Date | None, Field(default=None, description="YYYY-MM-DD, default today")] = None,
    note: Annotated[str | None, Field(default=None, max_length=2000)] = None,
) -> dict:
    """Record money moved between two of the user's own accounts (bookkeeping only)."""
    from app.routers.transactions import create_transaction
    from app.schemas.transaction import TransactionCreate

    with _as_user(ctx, write=True) as (db, user):
        if from_account_id is None and not from_account:
            raise ToolError("Give from_account_id or from_account")
        if to_account_id is None and not to_account:
            raise ToolError("Give to_account_id or to_account")
        body = TransactionCreate(
            type="transfer", amount=str(amount), description=description, note=note,
            account_id=_account_id(db, user, from_account_id, from_account),
            transfer_account_id=_account_id(db, user, to_account_id, to_account),
            date=date or Date.today(),
        )
        return _json({"transaction": create_transaction(body=body, db=db, user=user)})


@write_tool("Edit a transaction", idempotent=True)
def update_transaction(
    ctx: Context,
    transaction_id: int,
    amount: Annotated[float | None, Field(default=None, gt=0)] = None,
    description: Annotated[str | None, Field(default=None, max_length=500)] = None,
    category_id: int | None = None,
    category: Annotated[str | None, Field(default=None, description="New category name")] = None,
    account_id: int | None = None,
    date: Annotated[Date | None, Field(default=None)] = None,
    note: Annotated[str | None, Field(default=None, max_length=2000)] = None,
    tags: Tags = None,
) -> dict:
    """Change fields of one transaction, e.g. move it to another category. Only
    the fields given change."""
    from app.models.transaction import Transaction
    from app.ownership import get_owned
    from app.routers.transactions import update_transaction as route
    from app.schemas.transaction import TransactionUpdate

    with _as_user(ctx, write=True) as (db, user):
        changes: dict[str, Any] = {}
        if amount is not None:
            changes["amount"] = str(amount)
        if description is not None:
            changes["description"] = description
        if category_id is not None or category:
            txn = get_owned(db, Transaction, transaction_id, user.id, "Transaction")
            changes["category_id"] = _category_id(db, user, category_id, category, txn.type)
        if account_id is not None:
            changes["account_id"] = account_id
        if date is not None:
            changes["date"] = date
        if note is not None:
            changes["note"] = note
        if tags is not None:
            changes["tags"] = tags
        if not changes:
            raise ToolError("Nothing to change")
        body = TransactionUpdate(**changes)
        return _json({"transaction": route(transaction_id=transaction_id, body=body, db=db, user=user)})


@write_tool("Delete a transaction", destructive=True, idempotent=True)
def delete_transaction(ctx: Context, transaction_id: int) -> dict:
    """Delete one transaction for good. Confirm with the user first."""
    from app.routers.transactions import delete_transaction as route

    with _as_user(ctx, write=True) as (db, user):
        route(transaction_id=transaction_id, db=db, user=user)
        return {"deleted": transaction_id}


@write_tool("Mark a planned item as done")
def confirm_planned(
    ctx: Context,
    item_id: int,
    amount: Annotated[float | None, Field(default=None, gt=0, description="Actual amount, if different")] = None,
    date: Annotated[Date | None, Field(default=None, description="When it happened")] = None,
) -> dict:
    """It happened: turn a planned or due recurring item into a real transaction."""
    from app.routers.planned import confirm
    from app.schemas.planned import PlannedConfirm

    with _as_user(ctx, write=True) as (db, user):
        body = PlannedConfirm(amount=None if amount is None else str(amount), date=date)
        return _json(confirm(item_id=item_id, body=body, db=db, user=user))


@write_tool("Postpone a planned item", idempotent=True)
def postpone_planned(
    ctx: Context, item_id: int, date: Annotated[Date, Field(description="Today or later")]
) -> dict:
    """It hasn't happened yet: ask again on the given date."""
    from app.routers.planned import postpone
    from app.schemas.planned import PlannedPostpone

    with _as_user(ctx, write=True) as (db, user):
        return _json(postpone(item_id=item_id, body=PlannedPostpone(date=date), db=db, user=user))


@write_tool("Add to a savings goal")
def contribute_to_goal(
    ctx: Context, goal_id: int, amount: Annotated[float, Field(description="Negative to take money out")]
) -> dict:
    """Add (or take out) an amount saved toward a goal."""
    from app.routers.goals import contribute
    from app.schemas.goal import GoalContribution

    with _as_user(ctx, write=True) as (db, user):
        return _json(contribute(goal_id=goal_id, body=GoalContribution(amount=str(amount)), db=db, user=user))
