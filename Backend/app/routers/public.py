"""Public, unauthenticated endpoints used by app directories and the legal pages.

- /.well-known/openai-apps-challenge  domain-verification token for OpenAI's dashboard
- /.well-known/mcp/server-card.json   static description of the MCP server (name,
                                      sign-in, tools) for registries that can't sign in
- /api/public/contact                 where /privacy and /terms send people
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse

from app.assistant import tools
from app.config import settings

router = APIRouter(tags=["public"])


@router.get("/.well-known/openai-apps-challenge", include_in_schema=False)
def openai_apps_challenge() -> PlainTextResponse:
    token = settings.OPENAI_APPS_CHALLENGE.strip()
    if not token:
        raise HTTPException(status_code=404, detail="Not Found")
    # the dashboard wants the exact token and nothing else
    return PlainTextResponse(token)


@router.get("/.well-known/mcp/server-card.json", include_in_schema=False)
async def mcp_server_card() -> dict:
    if not settings.MCP_ENABLED:
        raise HTTPException(status_code=404, detail="Not Found")
    listed = await tools.mcp.list_tools()
    return {
        "serverInfo": {"name": tools.mcp.name, "title": "Pocketman", "version": "1.0.0"},
        "description": "Personal finance tracker: transactions, budgets, accounts, planned items and goals.",
        "authentication": {"required": True, "schemes": ["oauth2"]},
        "tools": [t.model_dump(by_alias=True, exclude_none=True) for t in listed],
        "resources": [],
        "prompts": [],
    }


@router.get("/api/public/contact")
def contact() -> dict:
    return {"email": settings.CONTACT_EMAIL.strip() or None, "support_url": settings.SUPPORT_URL}
