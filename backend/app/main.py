import logging
import os
import uuid
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.core.config import settings
from app.core.database import engine, Base, SessionLocal
from app.core.exceptions import AppError
# Import all models to ensure Base.metadata registers all tables
import app.models  # noqa: F401
from app.api.v1.router import api_router
from app.services.admin_bootstrap_service import bootstrap_initial_admin_from_env
from app.services.demo_seed_service import seed_demo_personas_if_missing
from app.services.system_log_service import SystemLogService

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database tables if they do not exist
    Base.metadata.create_all(bind=engine)
    if os.getenv("TESTING") != "1":
        db = SessionLocal()
        try:
            if (settings.ENVIRONMENT or "development").strip().lower() not in {"production", "prod"}:
                seed_demo_personas_if_missing(db)
            try:
                bootstrap_initial_admin_from_env(db)
            except Exception as exc:
                logger.error("admin_startup_bootstrap_failed err=%s", exc)
                SystemLogService.log_error(
                    service="bootstrap",
                    message=f"Admin startup bootstrap failed: {exc}",
                    context={"exception_type": type(exc).__name__},
                )
        finally:
            db.close()
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description="Backend API for AI Job Search & Career Assistant (MVP) - CV Management, Profile, Job Search & Saved Jobs",
    lifespan=lifespan
)

# Configure CORS strictly from settings (never combine wildcard origin with credentials)
cors_origins = settings.get_cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials="*" not in cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    incoming = (request.headers.get("X-Request-ID") or "").strip()
    request_id = incoming[:64] if incoming else uuid.uuid4().hex[:16]
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


# Register API v1 router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.exception_handler(AppError)
def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    if exc.status_code >= 500:
        SystemLogService.log_error(
            service="api",
            message=exc.message,
            context={
                "method": request.method,
                "path": request.url.path,
                "status_code": exc.status_code,
                "exception_type": type(exc).__name__,
            },
            request_id=request_id,
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message},
        headers=exc.headers,
    )


@app.exception_handler(Exception)
def handle_unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    logger.exception("unhandled_api_exception request_id=%s path=%s", request_id, request.url.path)
    SystemLogService.log_error(
        service="api",
        message=str(exc) or type(exc).__name__,
        context={
            "method": request.method,
            "path": request.url.path,
            "status_code": 500,
            "exception_type": type(exc).__name__,
        },
        request_id=request_id,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error.", "request_id": request_id},
    )


@app.get("/", tags=["Health"])
def root():
    return {
        "project": settings.PROJECT_NAME,
        "status": "online",
        "docs_url": "/docs",
        "api_v1_prefix": settings.API_V1_STR
    }


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy"}
