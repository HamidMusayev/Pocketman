"""Create (or reset) a demo account filled with sample data.

App directories (Claude's connector directory, ChatGPT's) ask for a test
account with realistic data that their reviewers can sign in to. Run this on
the server, e.g. in the Coolify terminal of the backend container:

    python -m app.demo_account --username reviewer --password 'a-long-password'

Running it again wipes that account's data and fills it afresh, so it is safe
to repeat before each review. It refuses to touch an existing account unless
--reset is given, so a real user's data is never replaced by mistake.
"""

import argparse
import random
import sys
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database import Base, SessionLocal
from app.models.account import Account
from app.models.category import Category
from app.models.goal import Goal
from app.models.recurring import PendingApproval, RecurringRule
from app.models.settings import Settings as SettingsModel
from app.models.tag import Tag
from app.models.transaction import Transaction
from app.models.user import User
from app.security import hash_password
from app.seed import seed_defaults
from app.validation import validate_password, validate_username

BUDGETS = {"Food": "350", "Dining": "150", "Transport": "80", "Entertainment": "60", "Subscriptions": "40"}

# (description, category, low, high, times per month, account)
EXPENSES = [
    ("Groceries", "Food", 18, 65, 6, "Card"),
    ("Coffee", "Dining", 3, 6, 8, "Card"),
    ("Lunch", "Dining", 8, 15, 4, "Card"),
    ("Metro card", "Transport", 10, 20, 2, "Cash"),
    ("Taxi", "Transport", 5, 14, 2, "Card"),
    ("Cinema", "Entertainment", 9, 18, 1, "Card"),
    ("Pharmacy", "Healthcare", 6, 30, 1, "Cash"),
    ("Gym", "Fitness", 35, 35, 1, "Card"),
]
MONTHLY_FIXED = [("Rent", "Housing", "600"), ("Electricity", "Utilities", "35"), ("Streaming", "Subscriptions", "12")]


def _wipe(db: Session, user: User) -> None:
    tables = Base.metadata.tables
    links = tables["transaction_tags"]
    own = select(tables["transactions"].c.id).where(tables["transactions"].c.user_id == user.id)
    db.execute(delete(links).where(links.c.transaction_id.in_(own)))
    for table in reversed(Base.metadata.sorted_tables):
        if table.name not in ("users", "api_tokens", "oauth_codes") and "user_id" in table.c:
            db.execute(delete(table).where(table.c.user_id == user.id))
    db.flush()


def fill(db: Session, user: User, today: date | None = None, seed: int = 7) -> None:
    """Give `user` about three months of sample data, ending today."""
    today = today or date.today()
    rng = random.Random(seed)
    seed_defaults(db, user.id)  # commits: Main account + the standard categories

    main = db.scalars(select(Account).where(Account.user_id == user.id, Account.name == "Main")).one()
    main.name, main.type = "Cash", "cash"
    main.opening_balance = Decimal("150")
    card = Account(user_id=user.id, name="Card", type="card", icon="card", opening_balance=Decimal("1200"))
    savings = Account(user_id=user.id, name="Savings", type="savings", icon="bank", opening_balance=Decimal("2000"))
    db.add_all([card, savings])
    db.flush()
    accounts = {"Cash": main, "Card": card, "Savings": savings}

    cats = {c.name: c for c in db.scalars(select(Category).where(Category.user_id == user.id))}
    for name, budget in BUDGETS.items():
        cats[name].budget = Decimal(budget)

    weekly = Tag(user_id=user.id, name="weekly-shop")
    trip = Tag(user_id=user.id, name="weekend-trip")
    db.add_all([weekly, trip])

    first = (today.replace(day=1) - timedelta(days=62)).replace(day=1)
    month = first
    while month <= today:
        def day(d: int) -> date:
            return month.replace(day=min(d, 28))

        def add(desc, cat, amount, when, acct="Card", tags=()):
            if when > today:
                return
            t = Transaction(
                user_id=user.id, type=cats[cat].type, amount=Decimal(str(amount)), description=desc,
                category_id=cats[cat].id, account_id=accounts[acct].id, date=when,
            )
            t.tags = list(tags)
            db.add(t)

        add("Salary", "Salary", "2400", day(1))
        if month.month % 2:
            add("Website project", "Freelance", "450", day(18))
        for desc, cat, amount in MONTHLY_FIXED:
            add(desc, cat, amount, day(3), "Card")
        for desc, cat, low, high, times, acct in EXPENSES:
            for _ in range(times):
                amount = Decimal(rng.randint(low * 100, high * 100)) / 100
                add(desc, cat, amount, day(rng.randint(1, 28)), acct, [weekly] if desc == "Groceries" else ())
        if day(2) <= today:
            db.add(Transaction(
                user_id=user.id, type="transfer", amount=Decimal("300"), description="Monthly saving",
                account_id=card.id, transfer_account_id=savings.id, date=day(2),
            ))
        month = (month + timedelta(days=32)).replace(day=1)

    add_trip = Transaction(
        user_id=user.id, type="expense", amount=Decimal("86.40"), description="Hotel, one night",
        category_id=cats["Travel"].id, account_id=card.id, date=today - timedelta(days=9),
    )
    add_trip.tags = [trip]
    db.add(add_trip)

    db.add(RecurringRule(
        user_id=user.id, description="Phone plan", amount=Decimal("15"), category_id=cats["Utilities"].id,
        account_id=card.id, type="expense", frequency="Monthly",
        next_due_date=today + timedelta(days=5), auto_approve=False,
    ))
    db.add(PendingApproval(
        user_id=user.id, description="Car insurance", amount=Decimal("220"), category_id=cats["Car"].id,
        account_id=card.id, type="expense", due_date=today + timedelta(days=12),
    ))
    db.add_all([
        Goal(user_id=user.id, name="Summer holiday", target_amount=Decimal("1500"), saved_amount=Decimal("540"),
             target_date=today + timedelta(days=180), icon="travel"),
        Goal(user_id=user.id, name="New laptop", target_amount=Decimal("1200"), saved_amount=Decimal("900"),
             icon="target"),
    ])
    settings_row = db.scalars(select(SettingsModel).where(SettingsModel.user_id == user.id)).first()
    if settings_row is None:
        db.add(SettingsModel(user_id=user.id, currency_symbol="$"))
    db.commit()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--username", default="reviewer")
    parser.add_argument("--password", required=True)
    parser.add_argument("--reset", action="store_true", help="wipe and refill an account that already exists")
    args = parser.parse_args(argv)
    username = validate_username(args.username)
    password = validate_password(args.password)

    with SessionLocal() as db:
        user = db.scalars(select(User).where(User.username == username)).first()
        if user is not None and not args.reset:
            print(f"'{username}' already exists. Run again with --reset to wipe and refill it.", file=sys.stderr)
            return 1
        if user is None:
            user = User(username=username, password_hash=hash_password(password))
            db.add(user)
            db.flush()
        else:
            user.password_hash = hash_password(password)
            _wipe(db, user)
        fill(db, user)
        print(f"Demo account '{username}' is ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
