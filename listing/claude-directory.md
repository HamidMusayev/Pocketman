# Claude Connectors Directory: submission package

Submit at **https://claude.ai/directory/manage** → **Submit new** → **MCP connector**
(any paid Claude plan). Requirements checked on 27 Dec 2026 against
[Submit a connector](https://claude.com/docs/connectors/building/submission) and
[Connector review criteria](https://claude.com/docs/connectors/building/review-criteria).

## Requirements check

| Requirement | Pocketman |
| --- | --- |
| Remote, HTTPS | `https://pocketman.neotegro.az/mcp` (Streamable HTTP) |
| OAuth 2.0 for user data | OAuth 2.1 + PKCE, dynamic client registration and client ID metadata documents |
| Every tool has `title` + `readOnlyHint`/`destructiveHint` | Yes, all 18 (plus `idempotentHint`, `openWorldHint: false`) |
| Read and write tools separate, no catch-all API tool | Yes |
| Tool names ≤ 64 chars, no prompt-injection wording | Yes |
| No money movement | Pocketman only keeps records; `add_transfer` is bookkeeping between the user's own accounts |
| Privacy policy URL | `https://pocketman.neotegro.az/privacy` (added in this PR) |
| Documentation URL | `https://pocketman.neotegro.az/ai` |
| Support contact | `https://github.com/HamidMusayev/Pocketman/issues` (or `CONTACT_EMAIL` once set) |
| Icon | `listing/assets/icon-512.png`, `listing/assets/icon.svg` |
| Test account, fully populated | Run `python -m app.demo_account` on the server (see README) |
| Tested as a custom connector in Claude | Yes (confirmed working on the live site) |

## Portal steps

**1. Connection** – `https://pocketman.neotegro.az/mcp`. One URL for all users.

**2. Tools** – sync from the server. Expected:

| Tool | Title | Kind | Description |
| --- | --- | --- | --- |
| `get_summary` | Get income, expenses and balance | read only | Income, expenses and net for a month (default: this month) or for all time. |
| `search_transactions` | Search transactions | read only | Transactions, newest first, with optional filters. `total` is the number of matches; page with limit/offset. |
| `get_category_breakdown` | Spending by category | read only | How much went to (or came from) each category in the period. |
| `get_budget_status` | Budget status | read only | Each expense category's spend against its monthly budget (pct_used). |
| `list_accounts` | List accounts and balances | read only | The user's accounts with their balances, plus the currency symbol. |
| `list_categories` | List categories | read only | Income and expense categories with their ids and monthly budgets. |
| `list_tags` | List tags | read only | Tags with how many transactions use them and their totals. |
| `list_goals` | List savings goals | read only | Savings goals with target, saved amount and progress. |
| `list_planned` | List planned and due items | read only | Planned income/expenses and due recurring payments, soonest first. Items with due_date today or earlier are waiting for the user to confirm. |
| `get_forecast` | Forecast month-end balance | read only | Balance now, planned income and expenses to month end, and the expected balance. |
| `get_monthly_report` | Monthly report | read only | A month compared with the month before: totals, categories, biggest items. |
| `add_transaction` | Add income or expense | write | Record an income or an expense. A future date saves it as a planned item. |
| `add_transfer` | Record a transfer between own accounts | write | Record money moved between two of the user's own accounts (bookkeeping only). |
| `update_transaction` | Edit a transaction | write | Change fields of one transaction, e.g. move it to another category. Only the fields given change. |
| `delete_transaction` | Delete a transaction | write, destructive | Delete one transaction for good. Confirm with the user first. |
| `confirm_planned` | Mark a planned item as done | write | It happened: turn a planned or due recurring item into a real transaction. |
| `postpone_planned` | Postpone a planned item | write | It hasn't happened yet: ask again on the given date. |
| `contribute_to_goal` | Add to a savings goal | write | Add (or take out) an amount saved toward a goal. |

**3. Listing**

- **Server name:** Pocketman
- **One-liner (≤200):** Log expenses and check your budgets, balances, planned bills and savings goals in your Pocketman finance tracker, right from Claude.
- **Description (≤2,000):**

  > Pocketman is a personal finance tracker for people who keep their own records of income and expenses. Connect your Pocketman account to Claude to:
  >
  > - Add an expense or income in plain words ("I paid 12.50 for lunch"). A future date saves it as a planned item.
  > - See income, expenses and balance for any month, spending by category, and a month-on-month report.
  > - Check budgets, account balances and savings goals.
  > - Review planned and recurring bills, mark them as done or postpone them, and see the expected month-end balance.
  > - Find, edit, recategorize or delete transactions.
  >
  > You sign in to Pocketman with OAuth and choose View only or View and edit; you can disconnect Claude at any time in Pocketman's Settings. Pocketman only keeps the records you enter: it doesn't connect to banks, doesn't move money and doesn't give financial advice.

- **Categories:** Finance; Productivity (pick the closest the portal offers)
- **Documentation URL:** https://pocketman.neotegro.az/ai
- **Privacy policy URL:** https://pocketman.neotegro.az/privacy
- **Support contact:** https://github.com/HamidMusayev/Pocketman/issues
- **Icon:** `listing/assets/icon-512.png`
- **URL slug (permanent):** `pocketman`

**4. Use cases**

- Primary use cases: logging expenses and income from a chat; asking how much was spent and where; checking budgets before a purchase; reviewing upcoming bills and the month-end forecast; tracking savings goals.
- What users need: a free Pocketman account at https://pocketman.neotegro.az/register.
- Reads and writes data (write tools are hidden when the user grants View only).

**5. Company** – your name or company, website `https://pocketman.neotegro.az`, your contact email for review updates.

**6. Authentication** – Required. OAuth; no client ID/secret to hand over (Claude registers itself through DCR or a client ID metadata document).

**7. Data handling** – Own first-party API. No personal health data. No sponsored content.

**8. Test & launch** – paste:

> Open https://pocketman.neotegro.az, or add the connector and start any chat that uses it. When Claude asks you to connect, sign in on Pocketman's page with username `REVIEWER_USERNAME` and password `REVIEWER_PASSWORD`, then choose **View and edit** on the consent screen and press **Allow**. The account has about three months of sample transactions across three accounts, five budgets, a planned bill, a recurring rule and two savings goals. Try: "How much did I spend this month?", "Am I over budget anywhere?", "I paid 12.50 for lunch", "What will my balance be at month end?". No email or SMS codes are needed.

Then confirm every tool was run (as a custom connector in Claude).

**9. Compliance** – seven acknowledgments. For "financial transactions": Pocketman records transactions only and can't move money or assets.

**10. Review and submit.**
