import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from app.api import catalog, favorites, pantry, recipes, recommendations, shopping, system
from app.auth import RateLimiter
from app.config import Settings
from app.db import Database
from app.services.mealdb import MealDB
from app.web_routes import WEB_DIR, router as web_router


logger = logging.getLogger("uvicorn.error")


def create_app(settings: Settings | None = None, mealdb: MealDB | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            yield
        finally:
            app.state.mealdb.close()

    app = FastAPI(title="CookMate", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.db = Database(settings.database)
    app.state.db.initialize()
    app.state.limiter = RateLimiter(settings.rate_limit)
    app.state.mealdb = mealdb or MealDB(settings.mealdb_key)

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
    app.include_router(catalog.router)
    app.include_router(recommendations.router)
    app.include_router(recipes.router)
    app.include_router(favorites.router)
    app.include_router(shopping.router)
    app.include_router(web_router)
    app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")
    return app
