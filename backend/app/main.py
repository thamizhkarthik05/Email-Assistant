"""FastAPI application entry point for MailMind AI (Phase 1 Foundation)."""

import logging
from typing import Any, Dict

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.ai_routes import router as ai_router
from app.api.email_routes import router as email_router
from app.config import get_settings
from app.llm import check_ollama_health
from app.services.email.email_exceptions import EmailError

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("mailmind.api")

app = FastAPI(
    title=settings.app_name,
    description="Locally running Agentic AI Smart Email Assistant powered by Ollama and LangGraph.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(email_router)
app.include_router(ai_router)


@app.exception_handler(EmailError)
async def email_error_handler(request: Request, exc: EmailError):
    """Return typed email errors as structured JSON without leaking credentials.

    The error body is ``exc.to_dict()`` directly (no extra ``detail`` wrapper)
    so API consumers can read ``error``/``message``/``details`` at top level.
    """
    code = exc.code
    if code == "message_not_found":
        http_status = 404
    elif code == "authentication_failed":
        http_status = 401
    else:
        http_status = 400
    logger.warning("Email error on %s %s: %s (code=%s)", request.method, request.url.path, exc.message, code)
    return JSONResponse(
        status_code=http_status,
        content=exc.to_dict(),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch unexpected errors and return a safe JSON response without leaking internals."""
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "path": request.url.path,
        },
    )


@app.get("/", tags=["Status"])
def read_root() -> Dict[str, str]:
    """Return basic application identity and running status."""
    return {
        "application": settings.app_name,
        "status": "Running",
    }


@app.get("/health", tags=["Status"])
def health_check() -> Dict[str, Any]:
    """Report application health alongside live Ollama LLM connectivity."""
    llm_health = check_ollama_health(settings=settings)
    llm_ready = bool(llm_health["reachable"] and llm_health["model_available"])

    response: Dict[str, Any] = {
        "status": "healthy" if llm_ready else "degraded",
        "application": "running",
        "llm": settings.ollama_model,
        "llm_reachable": llm_health["reachable"],
        "llm_model_available": llm_health["model_available"],
    }
    if not llm_ready and "error" in llm_health:
        response["llm_error"] = llm_health["error"]
    return response
