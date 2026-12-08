"""Agent Nexus — FastAPI entry point.

Startup: create tables → discover MCP tools → store the tool catalogue →
open a persistent LangGraph checkpointer → compile the agent graph.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse, Response
from sqlalchemy import text

from backend.app.config import PROJECT_ROOT, get_settings

settings = get_settings()
logging.basicConfig(level=logging.DEBUG if settings.DEBUG else logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("agent_nexus")


async def _open_checkpointer(stack: AsyncExitStack):
    """PostgreSQL checkpointer in production, SQLite file locally — both survive restarts."""
    if settings.is_sqlite:
        from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

        path = PROJECT_ROOT / "data" / "checkpoints.db"
        path.parent.mkdir(parents=True, exist_ok=True)
        saver = await stack.enter_async_context(AsyncSqliteSaver.from_conn_string(str(path)))
    else:
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

        conn = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
        saver = await stack.enter_async_context(AsyncPostgresSaver.from_conn_string(conn))
    await saver.setup()
    return saver


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    from backend.app.agents.graph import compile_graph
    from backend.app.database.connection import async_engine, async_session_factory, init_db
    from backend.app.mcp.catalog import sync_catalog
    from backend.app.mcp.client_manager import get_mcp_manager

    for folder in (settings.UPLOAD_DIR, settings.GENERATED_DIR):
        Path(folder).mkdir(parents=True, exist_ok=True)
    await init_db()

    from backend.app.agents.runner import mark_interrupted_runs, wait_for_background_runs

    if interrupted := await mark_interrupted_runs():
        logger.info("Marked %d run(s) interrupted by the last restart", interrupted)

    manager = get_mcp_manager()
    await manager.refresh()
    async with async_session_factory() as session:
        await sync_catalog(session, manager)
        await session.commit()
    logger.info("MCP tools available: %s", [t.name for t in manager.tools])

    if settings.MODEL_WARMUP:
        from backend.app.rag.service import warm_up

        try:
            await asyncio.to_thread(warm_up)
            logger.info("Local models loaded")
        except Exception:  # retrieval still works; models load on first use instead
            logger.exception("Model warm-up failed")

    async with AsyncExitStack() as stack:
        checkpointer = await _open_checkpointer(stack)
        compile_graph(checkpointer)

        reset_task = None
        if settings.DEMO_MODE and settings.DEMO_RESET_HOURS > 0:
            from backend.app.demo_reset import reset_loop

            reset_task = asyncio.create_task(
                reset_loop(async_session_factory, checkpointer, settings.DEMO_RESET_HOURS))
            logger.info("Demo activity resets every %s h", settings.DEMO_RESET_HOURS)

        logger.info("Agent Nexus ready (model=%s, mcp=%s)", settings.LLM_MODEL,
                    settings.MCP_TRANSPORT)
        yield
        if reset_task:
            reset_task.cancel()
        try:  # give in-flight runs a moment to save their answers
            await asyncio.wait_for(wait_for_background_runs(), timeout=20)
        except TimeoutError:
            logger.warning("Shutting down with agent runs still in progress")

    await async_engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Agentic AI platform: MCP tool orchestration, hybrid RAG and "
        "human-in-the-loop approvals.",
        lifespan=lifespan,
    )
    app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS,
                       allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

    from backend.app.api.routes import approvals, auth, chat, documents, executions, mcp

    for module in (auth, chat, documents, mcp, approvals, executions):
        app.include_router(module.router)

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "healthy", "service": settings.APP_NAME}

    @app.get("/health/db", tags=["health"])
    async def health_db() -> dict[str, str]:
        from backend.app.database.connection import async_engine

        try:
            async with async_engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return {"status": "healthy", "database": "connected"}
        except Exception as exc:
            return {"status": "unhealthy", "database": str(exc)}

    _mount_frontend(app)
    return app


def _mount_frontend(app: FastAPI) -> None:
    """Serve the built React app from the API itself (single-container deploys).

    Without a build (local dev runs Vite separately), ``/`` points at the API docs.
    Registered last, so it only sees paths no API route matched.
    """
    dist = Path(settings.FRONTEND_DIST).resolve()
    index = dist / "index.html"
    if not index.is_file():
        @app.get("/", include_in_schema=False)
        async def root() -> RedirectResponse:
            return RedirectResponse("/docs")
        return

    logger.info("Serving the UI from %s", dist)

    @app.get("/{path:path}", include_in_schema=False)
    async def spa(path: str) -> Response:
        if path.startswith(("api/", "health")):
            raise HTTPException(status.HTTP_404_NOT_FOUND)
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(dist):
            # Vite puts content hashes in asset names, so those can be cached forever.
            immutable = path.startswith("assets/")
            cache = "public, max-age=31536000, immutable" if immutable else "no-cache"
            return FileResponse(candidate, headers={"Cache-Control": cache})
        # Client-side routes (/chat, /approvals, ...) all load the app shell.
        return FileResponse(index, headers={"Cache-Control": "no-cache"})


app = create_app()
