"""
Multimodal Document Intake - FastAPI Application
Document processing system for PDF/scan extraction - Main entry point.
"""

import logging
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse

from app.config import get_settings
from app.database import init_db, engine

# ── Structured Logging ───────────────────────────
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.add_log_level,
        structlog.dev.ConsoleRenderer(),
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager - startup and shutdown."""
    # ── Startup ──────────────────────────────
    logger.info("Starting Multimodal Document Intake", env=settings.app_env)

    if settings.app_env == "development":
        await init_db()
        logger.info("Database tables created")

    logger.info("Multimodal Document Intake started successfully")
    yield

    # ── Shutdown ─────────────────────────────
    logger.info("Shutting down Multimodal Document Intake")
    await engine.dispose()


app = FastAPI(
    title="Multimodal Document Intake",
    description=(
        "Advanced document processing system that extracts structured "
        "information from PDFs and scanned documents with confidence scoring "
        "and human-in-the-loop review."
    ),
    version="1.0.0",
    lifespan=lifespan,
    default_response_class=ORJSONResponse,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS Middleware ──────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Router Registration ─────────────────────────
from app.api.documents import router as documents_router
from app.api.review import router as review_router
from app.api.analytics import router as analytics_router
from app.api.auth import router as auth_router

app.include_router(
    documents_router,
    prefix=f"{settings.api_v1_prefix}/documents",
    tags=["Documents"],
)
app.include_router(
    review_router,
    prefix=f"{settings.api_v1_prefix}/review",
    tags=["Review"],
)
app.include_router(
    analytics_router,
    prefix=f"{settings.api_v1_prefix}/analytics",
    tags=["Analytics"],
)
app.include_router(
    auth_router,
    prefix=f"{settings.api_v1_prefix}/auth",
    tags=["Auth"],
)


# ── Health Check ─────────────────────────────────
@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": "1.0.0",
    }
