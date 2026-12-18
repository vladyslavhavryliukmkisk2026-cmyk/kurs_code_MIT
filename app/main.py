import logging
import time

from fastapi import FastAPI, Request

from app.api import pantry, system
from app.auth import RateLimiter
from app.config import Settings
from app.db import Database


logger = logging.getLogger("uvicorn.error")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(title="CookMate", version="1.0.0")
    app.state.settings = settings
    app.state.db = Database(settings.database)
    app.state.db.initialize()
    app.state.limiter = RateLimiter(settings.rate_limit)

    @app.middleware("http")
    async def log_request(request: Request, call_next):
        started = time.monotonic()
        response = await call_next(request)
        logger.info(
            "%s %s %s key=%s %.0fms",
            request.method, request.url.path, response.status_code,
            getattr(request.state, "key_id", "public"),
            (time.monotonic() - started) * 1000,
        )
        return response

    app.include_router(system.router)
    app.include_router(pantry.router)
    return app
