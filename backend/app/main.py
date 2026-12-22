"""FastAPI application factory."""

from __future__ import annotations

import math
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.api import catalog, decision, market_data
from app.core.config import Settings, get_settings
from app.schemas.api import HealthResponse


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if settings.auto_create_tables:
            from app.db.session import init_db

            init_db()
        yield

    app = FastAPI(
        title=settings.app_name,
        description=(
            "Decision-support API for crop price forecasting in Uttar Pradesh, "
            "Bihar, Haryana, and Punjab. Prices are INR per quintal. Endpoints "
            "return empty results or a structured 501 where data or model "
            "forecasts are unavailable — values are never fabricated."
        ),
        version="0.1.0",
        lifespan=lifespan,
    )
    def _json_safe(value: Any) -> Any:
        # Validation errors echo the offending input; a non-finite float
        # (e.g. JSON 1e999) would otherwise crash JSON encoding of the 422
        # response itself and turn it into a 500.
        if isinstance(value, float) and not math.isfinite(value):
            return str(value)
        if isinstance(value, dict):
            return {key: _json_safe(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [_json_safe(item) for item in value]
        return value

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": _json_safe(jsonable_encoder(exc.errors()))},
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["system"], response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            service="crop-price-forecasting-api",
            environment=settings.environment,
        )

    @app.get("/", tags=["system"])
    def root() -> dict[str, str]:
        return {"service": "crop-price-forecasting-api", "docs": "/docs", "health": "/health"}

    app.include_router(catalog.router, prefix="/api/v1")
    app.include_router(market_data.router, prefix="/api/v1")
    app.include_router(decision.router, prefix="/api/v1")
    return app


app = create_app()
