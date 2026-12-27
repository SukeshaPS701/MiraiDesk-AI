
import logging
import re
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import settings
from app.core.exceptions import DatabaseException
from app.core.logging_config import configure_logging
from app.core.request_context import request_id_context

from app.database import base
from app.database.database import Base, engine

# --------------------------------------------------
# API ROUTERS
# --------------------------------------------------

from app.api.auth import router as auth_router
from app.api.conversations import router as conversations_router
from app.api.chat import router as chat_router
from app.api.memory import router as memory_router
from app.api.feedback import router as feedback_router
from app.api.conversation_search import (
    router as conversation_search_router,
)


# --------------------------------------------------
# CENTRALIZED LOGGING CONFIGURATION
# --------------------------------------------------

configure_logging(settings.LOG_LEVEL)

logger = logging.getLogger("miraidesk.api")


# --------------------------------------------------
# REQUEST ID CONFIGURATION
# --------------------------------------------------

REQUEST_ID_PATTERN = re.compile(
    r"^[a-zA-Z0-9_-]{1,64}$"
)


def get_request_id(request: Request) -> str:
    """Return a valid incoming request ID or generate one."""

    incoming_request_id = request.headers.get(
        "X-Request-ID",
        "",
    )

    if REQUEST_ID_PATTERN.fullmatch(incoming_request_id):
        return incoming_request_id

    return str(uuid.uuid4())


# --------------------------------------------------
# CREATE DATABASE TABLES
# --------------------------------------------------

# Importing app.database.base loads all registered models,
# including the ResponseFeedback model.
#
# Base is imported from app.database.database, which is
# the metadata registry used by the existing models.
#
# Day 71 conversation search does not introduce
# any new database tables.

Base.metadata.create_all(bind=engine)


# --------------------------------------------------
# CREATE FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    swagger_ui_parameters={
        "persistAuthorization": True
    },
)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# API REQUEST LOGGING MIDDLEWARE
# --------------------------------------------------

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.perf_counter()

    method = request.method
    path = request.url.path

    request_id = get_request_id(request)

    request_token = request_id_context.set(request_id)

    try:
        try:
            response = await call_next(request)

        except Exception:
            duration_ms = (
                time.perf_counter() - start_time
            ) * 1000

            logger.exception(
                "Request failed | method=%s | path=%s | "
                "duration_ms=%.2f",
                method,
                path,
                duration_ms,
            )

            raise

        duration_ms = (
            time.perf_counter() - start_time
        ) * 1000

        if response.status_code >= 500:
            log_method = logger.error

        elif response.status_code >= 400:
            log_method = logger.warning

        else:
            log_method = logger.info

        log_method(
            "Request completed | method=%s | path=%s | "
            "status_code=%s | duration_ms=%.2f",
            method,
            path,
            response.status_code,
            duration_ms,
        )

        response.headers["X-Request-ID"] = request_id

        return response

    finally:
        request_id_context.reset(request_token)


# --------------------------------------------------
# DATABASE EXCEPTION HANDLER
# --------------------------------------------------

@app.exception_handler(DatabaseException)
async def database_exception_handler(
    request: Request,
    exc: DatabaseException,
):
    logger.error(
        "Database exception handled | method=%s | path=%s",
        request.method,
        request.url.path,
    )

    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {
                "code": "DATABASE_ERROR",
                "message": "A database error occurred.",
            },
        },
    )


# --------------------------------------------------
# SAFE VALIDATION EXCEPTION HANDLER
# --------------------------------------------------

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
):
    safe_details = []

    for error in exc.errors():
        safe_details.append({
            "type": error.get(
                "type",
                "validation_error",
            ),
            "loc": list(error.get("loc", ())),
            "msg": error.get(
                "msg",
                "Invalid input.",
            ),
        })

    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed.",
                "details": safe_details,
            },
        },
    )


# --------------------------------------------------
# REGISTER API ROUTERS
# --------------------------------------------------

app.include_router(auth_router)
app.include_router(conversations_router)
app.include_router(chat_router)
app.include_router(memory_router)
app.include_router(feedback_router)

# DAY 71 - INTELLIGENT CONVERSATION SEARCH
app.include_router(conversation_search_router)


# --------------------------------------------------
# ROOT ENDPOINT
# --------------------------------------------------

@app.get("/")
def root():
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
    }
