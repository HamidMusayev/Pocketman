# ChatGPT directory: submission package

OpenAI now calls directory apps **plugins**. Submit at **https://platform.openai.com/plugins**
→ **Upload new or existing plugin**. Requirements checked on 27 Dec 2026 against
[Plugin submission](https://developers.openai.com/apps-sdk/deploy/submission) and
[Plugin guidelines](https://developers.openai.com/apps-sdk/app-submission-guidelines).

## Before you upload (your steps)

1. **Verify yourself** in the OpenAI Platform organization settings (individual or
   business verification). Only verified developers can publish. Organization owners
   can submit; other members need the *Apps Management Write* role.
2. **Record the review video** ("Review video for OpenAI" in `demo-video.md`) and upload
   it somewhere the reviewers can open, e.g. YouTube, unlisted. The ZIP leaves the link
   out, so you can upload it before the video exists; paste the link in **Review
   details** before you submit.
3. **Create the reviewer account** with `python -m app.demo_account` (see README).
   It has no MFA, email or SMS codes, which OpenAI requires.
4. Check `publication.countries` in `plugin.json`: `[]` means every country ChatGPT
   supports. Put codes such as `["AZ", "US", "GB"]` to limit it.

## Build the ZIP

```bash
cd listing/chatgpt && zip -r ../pocketman-chatgpt.zip . -x '.*' && cd -
```

On Windows, or without `zip`: `python listing/build_chatgpt_zip.py`. It also checks the
documented limits first.

The ZIP holds `plugin.json`, `mcp.json`, `skills/get-started/SKILL.md` and four icons
(512×512 PNG). No secrets are in it: ChatGPT registers its own OAuth client (DCR).

## Dashboard steps

1. Upload `pocketman-chatgpt.zip`; fix anything the validator flags (the package
   follows the documented format, but it couldn't be validated against the schema
   from here).
2. **Connect and scan** the MCP server. For **domain verification** the dashboard shows
   a token: set it as `OPENAI_APPS_CHALLENGE` in Coolify for the backend and redeploy.
   Pocketman then serves it at `https://pocketman.neotegro.az/.well-known/openai-apps-challenge`.
3. **Review details:** reviewer username and password from step 3 above, plus:
   - Video walkthrough link (step 2 above).
   - Test cases: already in `plugin.json` (5 positive, 3 negative). Run each one with the
     reviewer account first; OpenAI asks for that.
   - Iframes: none (Pocketman has no UI widgets).
   - Release notes: already in `plugin.json`.
4. **Submit for review** and complete the policy attestations. For commerce: none;
   Pocketman sells nothing and doesn't move money.
5. After approval OpenAI emails you; open the approved version and press **Publish plugin**.

## Requirements check

| Requirement | Pocketman |
| --- | --- |
| Verified developer | Your step (1 above) |
| Public HTTPS MCP URL, no API keys or fixed headers | OAuth only |
| `readOnlyHint`, `destructiveHint`, `openWorldHint` explicit on every tool | Yes |
| Website, support, privacy and terms URLs | `/ai`, GitHub issues, `/privacy`, `/terms` |
| shortDescription ≤ 30, longDescription ≤ 4000, ≤ 3 prompts ≤ 128 | 26 / 953 / 3 |
| Icons square ≥ 48 px | 512×512 PNG |
| Test account with sample data, no MFA | `python -m app.demo_account` |
| 5 positive + 3 negative test cases | In `plugin.json` |
| No money transfers, ads or subscriptions | Records only, free, no ads |
| Data minimization, no restricted data (cards, IDs, passwords) | Pocketman asks for none of these |
| User controls | Disconnect apps, export CSV, delete account (added in this PR) |
