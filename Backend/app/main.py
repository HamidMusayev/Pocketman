from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.assistant import oauth as assistant_oauth
from app.assistant import transport as mcp_transport
from app.config import settings
from app.routers import (
    accounts,
    ai_access,
    auth,
    categories,
    goals,
    imports,
    planned,
    public,
    recurring,
    settings as settings_router,
    stats,
    tags,
    transactions,
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    async with mcp_transport.endpoint.running():
        yield


app = FastAPI(title="Pocketman API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count"],
)

app.include_router(auth.router)
app.include_router(settings_router.router)
app.include_router(accounts.router)
app.include_router(categories.router)
app.include_router(transactions.router)
app.include_router(recurring.router)
app.include_router(stats.router)
app.include_router(tags.router)
app.include_router(goals.router)
app.include_router(imports.router)
app.include_router(planned.router)
app.include_router(ai_access.router)
app.include_router(public.router)
# AI assistants: OAuth metadata/endpoints and the /mcp endpoint
app.include_router(assistant_oauth.router)
mcp_transport.install(app)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}
