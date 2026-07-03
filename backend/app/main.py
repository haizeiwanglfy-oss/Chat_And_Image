from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.requests import Request

from app.config import resolve_static_dir, settings
from app.routers.api import router as api_router
from app.routers.websocket import ws_router
from app.services.task_queue import task_queue
from app.storage.chat_store import chat_store

logger = logging.getLogger(__name__)

# Cached after first successful resolve
_static_dir = None


def _get_static_dir():
    global _static_dir
    if _static_dir is None or not (_static_dir / "index.html").is_file():
        _static_dir = resolve_static_dir()
    return _static_dir


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.basicConfig(level=logging.INFO)
    chat_store.init_db()
    task_queue.start()

    static = _get_static_dir()
    if static:
        logger.info("Static UI ready at %s", static)
    else:
        logger.error("Static UI NOT found — frontend will show 404")

    yield
    await task_queue.stop()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")
app.include_router(ws_router)


@app.get("/api/health")
def health():
    static = _get_static_dir()
    return {
        "status": "ok",
        "app": settings.app_name,
        "desktop": settings.desktop_mode,
        "static_ready": static is not None and (static / "index.html").is_file(),
    }


@app.middleware("http")
async def spa_static_middleware(request: Request, call_next):
    """Serve frontend static files and SPA fallback for all non-API routes."""
    path = request.url.path

    if (
        path.startswith("/api")
        or path.startswith("/ws")
        or path in ("/openapi.json", "/docs", "/redoc", "/docs/oauth2-redirect")
    ):
        return await call_next(request)

    static = _get_static_dir()
    if not static:
        return await call_next(request)

    if path == "/" or path == "":
        return FileResponse(static / "index.html")

    relative = path.lstrip("/")
    file_path = (static / relative).resolve()
    static_resolved = static.resolve()

    # Prevent path traversal
    if str(file_path).startswith(str(static_resolved)) and file_path.is_file():
        return FileResponse(file_path)

    if (static / "index.html").is_file():
        return FileResponse(static / "index.html")

    raise HTTPException(status_code=404, detail="Not Found")
