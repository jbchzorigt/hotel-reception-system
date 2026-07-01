"""Hotel Platform API entrypoint.

Wires logging, CORS, structured error handlers, request logging, and the two
health endpoints. No business logic is implemented yet.
"""
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router as v1_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, get_logger

configure_logging()
logger = get_logger("app.request")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        debug=settings.DEBUG,
        version="0.1.0",
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Structured error responses
    register_exception_handlers(app)

    # Basic request logging (method, path, status, duration) — no bodies/headers
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "%s %s -> %s (%.1fms)",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response

    # Liveness probe (process is up)
    @app.get("/health", tags=["meta"])
    def health() -> dict:
        return {"status": "ok", "env": settings.APP_ENV}

    # Versioned API
    app.include_router(v1_router, prefix="/api/v1")
    return app


app = create_app()
