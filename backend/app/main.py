import os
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
from app.services.demo_seed_service import seed_demo_personas_if_missing


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database tables if they do not exist
    Base.metadata.create_all(bind=engine)
    if os.getenv("TESTING") != "1" and (settings.ENVIRONMENT or "development").strip().lower() not in {"production", "prod"}:
        db = SessionLocal()
        try:
            seed_demo_personas_if_missing(db)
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

# Register API v1 router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.exception_handler(AppError)
def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message},
        headers=exc.headers,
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
