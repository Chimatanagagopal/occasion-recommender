"""FastAPI application factory and production static-file configuration."""

import logging
from contextlib import asynccontextmanager
from time import perf_counter
from pathlib import Path
from uuid import uuid4

from fastapi.exceptions import RequestValidationError
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import RequestResponseEndpoint
from starlette.exceptions import HTTPException

from app.api.routes import health, occasions, products, recommend
from app.core.config import Settings, get_settings
from app.core.rate_limiter import RateLimiter
from app.services.catalog import Catalog
from app.services.occasion_resolver import OccasionResolver
from app.services.search.semantic_index import get_semantic_index


logger = logging.getLogger("app.request")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Warm the semantic index without preventing app startup."""
    if app.state.semantic_index is None:
        started_at = perf_counter()
        try:
            app.state.semantic_index = get_semantic_index()
        except Exception:
            logger.exception("Semantic index startup warmup failed")
        else:
            logger.warning(
                "Semantic index startup warmup completed in %.2fs",
                perf_counter() - started_at,
            )
    yield


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    logging.getLogger("app").setLevel(logging.INFO)
    settings = settings or get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=False,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.recommendation_rate_limiter = RateLimiter(
        settings.recommend_rate_limit_per_minute
    )
    app.state.semantic_index = None
    app.dependency_overrides[get_settings] = lambda: settings

    # Validate the occasion knowledge and log merchandising warnings at startup.
    OccasionResolver(
        settings.occasions_path,
        fuzzy_cutoff=settings.occasion_fuzzy_cutoff,
        catalog=Catalog(settings),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_logging_middleware(
        request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """Attach a request ID and log each HTTP request's status and duration."""
        request_id = uuid4().hex
        request.state.request_id = request_id
        started_at = perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("Unhandled request failure request_id=%s", request_id)
            response = JSONResponse(
                status_code=500,
                content={
                    "error": {
                        "code": "internal_server_error",
                        "message": "An unexpected error occurred.",
                    }
                },
            )
        duration_ms = (perf_counter() - started_at) * 1000
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request_id=%s method=%s path=%s status=%s duration_ms=%.2f",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request, _error: RequestValidationError
    ) -> JSONResponse:
        """Return validation failures in the API's consistent error format."""
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed.",
                }
            },
        )

    @app.exception_handler(HTTPException)
    async def http_error_handler(
        _request: Request, error: HTTPException
    ) -> JSONResponse:
        """Translate HTTP exceptions to the shared API error response."""
        if error.status_code == 404:
            code, message = "not_found", "The requested resource was not found."
        elif error.status_code == 422:
            code = "validation_error"
            message = (
                error.detail
                if isinstance(error.detail, str)
                else "Request validation failed."
            )
        elif error.status_code == 429:
            code = "rate_limit_exceeded"
            message = (
                error.detail
                if isinstance(error.detail, str)
                else "Too many requests. Try again later."
            )
        elif error.status_code >= 500:
            code, message = "internal_server_error", "An unexpected error occurred."
        else:
            code = "http_error"
            message = (
                error.detail
                if isinstance(error.detail, str)
                else "The request could not be completed."
            )
        return JSONResponse(
            status_code=error.status_code,
            content={"error": {"code": code, "message": message}},
            headers=error.headers,
        )

    app.include_router(health.router)
    app.include_router(recommend.router)
    app.include_router(products.router)
    app.include_router(occasions.router)

    frontend_dist = (
        Path(settings.frontend_dist_path)
        if settings.frontend_dist_path
        else Path(__file__).resolve().parents[2] / "frontend" / "dist"
    )
    if frontend_dist.is_dir():
        app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")

    return app


app = create_app()
