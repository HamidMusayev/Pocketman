# Listing status

Last updated: 27 Dec 2026. No directory submission has been sent yet.

## Done

- [x] Official MCP Registry: `io.github.HamidMusayev/pocketman` 1.0.0 is active.
- [x] Live checks: `/`, `/ai`, `/privacy`, `/terms`, `/register`, the OAuth metadata and
      the server card answer 200; `/mcp` without a token answers 401 with `WWW-Authenticate`.
- [x] ChatGPT package fixed. `python listing/build_chatgpt_zip.py` builds
      `listing/pocketman-chatgpt.zip` (git-ignored, so rebuild it on a new machine).
      OpenAI's own validator has not been run on it yet.

## To do, in this order

1. [ ] Merge `chore/listing-package-fixes` into `main` (a merge redeploys the site).
2. [ ] **Demo account** (owner): run the command in `README.md`, step 3, in the backend
       container's terminal in Coolify. Not checked whether the account already exists.
       Never write its password in this repo; it is public.
3. [ ] **Claude directory** (`claude-directory.md`): sign in at claude.ai, fill the form,
       the owner types the reviewer password, submit. The slug `pocketman` is permanent.
4. [ ] **OpenAI** (`chatgpt.md`):
   - [ ] Sign in at platform.openai.com and pass identity verification (owner).
   - [ ] Upload the ZIP.
   - [ ] Set `OPENAI_APPS_CHALLENGE` in Coolify and redeploy. Until then
         `/.well-known/openai-apps-challenge` answers 404, which is expected.
   - [ ] Connect and scan the tools, then run every test case once.
   - [ ] Record the review video (`demo-video.md`) and add its link in Review details.
   - [ ] Enter the reviewer login (owner), submit, and publish after approval.
5. [ ] **Glama** (`registries.md`, section 4):
   - [ ] Sign in and add the MCP URL as a connector.
   - [ ] Serve the claim token as JSON at `/.well-known/glama.json`. That URL answers 200
         today, but only with the app's HTML fallback, so it needs a real file or route.
   - [ ] Link to the Glama connector page from `/ai` (`Front/src/pages/AiAssistants.tsx`).
6. [ ] **awesome-remote-mcp-servers**: only after step 5. Star the repo, fork it, and open
       the pull request with the entry prepared in `registries.md`.
