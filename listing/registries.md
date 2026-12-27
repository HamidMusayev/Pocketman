# MCP registries and lists

All entries point to `https://pocketman.neotegro.az/mcp`. The official MCP Registry
entry was published on 27 Dec 2026; the other steps below are still to do.

## 1. Official MCP Registry (registry.modelcontextprotocol.io)

`server.json` at the repo root is ready and validates against the 2025-12-11 schema.
The name `io.github.HamidMusayev/pocketman` uses GitHub sign-in, so no DNS change is needed.
Many other directories (PulseMCP, GitHub's MCP list, VS Code) read from this registry.

```bash
# macOS / Linux
curl -L "https://github.com/modelcontextprotocol/registry/releases/latest/download/mcp-publisher_$(uname -s | tr '[:upper:]' '[:lower:]')_$(uname -m | sed 's/x86_64/amd64/;s/aarch64/arm64/').tar.gz" | tar xz mcp-publisher
./mcp-publisher login github     # opens github.com/login/device, sign in as HamidMusayev
./mcp-publisher publish          # run in the repo root, where server.json is
```

Or, without installing anything: **Actions → Publish to MCP Registry → Run workflow**
(`.github/workflows/publish-mcp-registry.yml`, signs in with GitHub Actions OIDC).

Check it: `curl "https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.HamidMusayev/pocketman"`.
For a new release, raise `version` in `server.json` and publish again.

## 2. Smithery (smithery.ai)

1. Sign in at https://smithery.ai/new with GitHub.
2. Enter `https://pocketman.neotegro.az/mcp`.
3. When it asks, sign in to Pocketman (use the demo account) so it can scan the tools.
   If the scan fails, Pocketman also serves a static card at
   `https://pocketman.neotegro.az/.well-known/mcp/server-card.json` (added in this PR).
4. Name: **Pocketman**, description as below. Then Settings → Verification.

## 3. PulseMCP (pulsemcp.com)

It picks up servers from the official registry. To speed it up, use
https://pulsemcp.com/submit with the GitHub URL and the MCP URL.

## 4. Others worth adding

- **Glama connector** (glama.ai/mcp/connectors): sign in and add the MCP URL as a
  *connector* (a hosted server), not as a GitHub server. Claim it with the token from
  Glama's claim panel, served at `https://pocketman.neotegro.az/.well-known/glama.json`.
- **awesome-remote-mcp-servers** (github.com/punkpeye/awesome-remote-mcp-servers): needs the
  Glama connector first, a link to that connector page on our own site (`/ai`), and a star
  on the repo from the account that opens the pull request. Under *Finance*, between
  *Plaid* / *PMWallets* and *Polish Company Financials* (check the path on Glama):

  ```markdown
  - [Pocketman](https://pocketman.neotegro.az/ai) `https://pocketman.neotegro.az/mcp`
    [![Pocketman MCP connector](https://glama.ai/mcp/connectors/io.github.HamidMusayev/pocketman/badges/score.svg)](https://glama.ai/mcp/connectors/io.github.HamidMusayev/pocketman)
    🔐 - Log expenses and check budgets, balances, planned bills and savings goals in a personal finance tracker.
  ```
- **mcp.so**: "Submit" with the GitHub repo and MCP URL.
- **awesome-mcp-servers** (github.com/punkpeye/awesome-mcp-servers): a pull request adding one line under *Finance & Fintech*:
  `- [HamidMusayev/Pocketman](https://github.com/HamidMusayev/Pocketman) ☁️ - Personal finance tracker: log expenses, check budgets, balances, planned bills and savings goals (remote, OAuth).`

## Shared texts

- **Name:** Pocketman
- **Short (≤100):** Personal finance tracker: log expenses, check budgets, balances, planned bills and savings goals.
- **Long:** use the description in `claude-directory.md`.
- **Tags:** finance, budget, expenses, personal-finance, money, savings
- **Auth:** OAuth 2.1 (DCR and client ID metadata documents); personal tokens for apps without OAuth.
- **Icon:** `listing/assets/icon-512.png`
