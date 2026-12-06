"""FastAPI entry point. Run from the repo root with: uvicorn core.backend.main:app --reload"""

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from assistant_app.backend.router import router as assistant_router
from assortment_app.backend.router import router as assortment_router
from core.backend.config import settings
from core.backend.routers import admin, auth, data, health, store, webhook
from pricing_app.backend.router import router as pricing_router
from stock_app.backend.router import router as stock_router

API_PREFIX = "/api/v1"

# Child apps: each one lives in <key>_app/ at the repo root and is mounted at /api/v1/<key>.
APP_ROUTERS: dict[str, APIRouter] = {
    "assortment": assortment_router,
    "stock": stock_router,
    "pricing": pricing_router,
    "assistant": assistant_router,
}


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
    app.include_router(admin.router, prefix=API_PREFIX)
    app.include_router(store.router, prefix=API_PREFIX)
    app.include_router(data.router, prefix=API_PREFIX)
    app.include_router(webhook.router, prefix=API_PREFIX)

    for key, router in APP_ROUTERS.items():
        app.include_router(router, prefix=f"{API_PREFIX}/{key}")

    return app


app = create_app()
