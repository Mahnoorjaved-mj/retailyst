"""FastAPI entry point. Run with: uvicorn main:app --reload"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.backend.config import settings
from core.backend.routers import auth, health

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    app = FastAPI(title="Retailyst API", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Parent platform (core)
    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(auth.router, prefix=API_PREFIX)

    return app


app = create_app()
