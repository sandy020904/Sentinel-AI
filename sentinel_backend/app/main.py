import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import sessionmaker

from .api.applications import router as applications_router
from .api.auth import router as auth_router
from .api.connector import router as connector_router
from .api.health import router as health_router
from .api.keys import router as keys_router
from .core.config import Settings
from .core.logging import configure_logging
from .database.session import build_engine, check_database
from .schemas.health import ServiceStatus

logger = logging.getLogger("sentinel.application")


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    engine = build_engine(application.state.settings.database_url)
    try:
        application.state.engine = engine
        application.state.session_factory = sessionmaker(bind=engine)
        await run_in_threadpool(check_database, engine)
        logger.info("application_started")
        yield
    finally:
        await run_in_threadpool(engine.dispose)
        logger.info("application_stopped")


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()
    application = FastAPI(title=config.application_name, version=config.version, lifespan=lifespan)
    application.state.settings = config
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(applications_router)
    application.include_router(keys_router)
    application.include_router(connector_router)

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": "Invalid request", "fields": [
                {"location": item["loc"], "code": item["type"]} for item in error.errors()
            ]},
        )

    @application.get("/", response_model=ServiceStatus)
    def root() -> ServiceStatus:
        return ServiceStatus(application=config.application_name, version=config.version, status="running")

    @application.middleware("http")
    async def handle_unexpected_errors(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        try:
            return await call_next(request)
        except Exception:
            logger.error("unhandled_request_error")
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"detail": "Internal server error"},
            )

    return application


app = create_app()
