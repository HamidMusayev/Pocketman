# Getting Pocketman's AI connector listed

Everything needed to list Pocketman's MCP server (`https://pocketman.neotegro.az/mcp`)
in app directories and registries, and to tell existing users about it.

| File | What it is |
| --- | --- |
| `STATUS.md` | What is done and what is left; start here |
| `claude-directory.md` | Claude Connectors Directory: requirement check and every portal field |
| `chatgpt.md`, `chatgpt/` | ChatGPT plugin directory: steps, and the ZIP package contents |
| `../server.json` | Official MCP Registry entry |
| `registries.md` | MCP Registry, Smithery, PulseMCP, Glama, mcp.so, awesome-mcp-servers |
| `announcement.md` | In-app banner and email text (AZ and EN) |
| `demo-video.md` | 20-second demo video script |
| `assets/` | Icon (512 px PNG and SVG) |

## Order

1. Deploy this branch (adds `/privacy`, `/terms`, account deletion, the OpenAI
   verification route and the MCP server card).
2. Optional: set `CONTACT_EMAIL` for the backend in Coolify so `/privacy` and `/terms`
   show an email as well as the GitHub issues link.
3. Create the reviewer account, in the backend container's terminal:

   ```bash
   python -m app.demo_account --username reviewer --password 'pick-a-long-password-1'
   ```

   Re-run with `--reset` before a review to refill it. It never touches an existing
   account without `--reset`.
4. Submit to Claude (`claude-directory.md`) and ChatGPT (`chatgpt.md`).
5. Publish to the MCP Registry and the other lists (`registries.md`).
6. Show the banner and send the email (`announcement.md`).
