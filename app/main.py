from fastapi import FastAPI

from app.api import system
from app.config import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(title="CookMate", version="1.0.0")
    app.state.settings = settings
    app.include_router(system.router)
    return app
