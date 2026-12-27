# MCP registries and lists

All entries point to `https://pocketman.neotegro.az/mcp`. Nothing here has been
published; each step below is yours to run or approve.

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

- **Glama** (glama.ai/mcp/servers): "Add server" with the GitHub repo.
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
