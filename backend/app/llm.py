"""Centralized local LLM abstraction backed by Ollama and LangChain."""

import logging
from typing import Any, Dict, Optional

import httpx
from langchain_ollama import ChatOllama

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


class LLMConnectionError(RuntimeError):
    """Raised when the local Ollama server cannot be reached."""


class LLMModelNotFoundError(RuntimeError):
    """Raised when the configured model is not available in Ollama."""


class LLMInferenceError(RuntimeError):
    """Raised when LLM inference fails or times out."""


def create_chat_model(settings: Optional[Settings] = None) -> ChatOllama:
    """Create a configured ChatOllama instance from centralized settings."""
    cfg = settings or get_settings()
    return ChatOllama(
        model=cfg.ollama_model,
        base_url=cfg.ollama_base_url,
        temperature=cfg.ollama_temperature,
        client_kwargs={"timeout": float(cfg.ollama_timeout_seconds)},
    )


def check_ollama_health(settings: Optional[Settings] = None, timeout: float = 5.0) -> Dict[str, Any]:
    """Verify live Ollama server reachability and check if the configured model is pulled."""
    cfg = settings or get_settings()
    tags_url = f"{cfg.ollama_base_url}/api/tags"

    try:
        response = httpx.get(tags_url, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except httpx.TimeoutException as exc:
        logger.warning("Ollama health check timed out: %s", exc)
        return {
            "reachable": False,
            "model_available": False,
            "model": cfg.ollama_model,
            "error": f"Ollama server timed out at {cfg.ollama_base_url}",
        }
    except httpx.HTTPError as exc:
        logger.warning("Ollama server unreachable at %s: %s", cfg.ollama_base_url, exc)
        return {
            "reachable": False,
            "model_available": False,
            "model": cfg.ollama_model,
            "error": f"Cannot connect to Ollama at {cfg.ollama_base_url}: {exc}",
        }
    except ValueError as exc:
        logger.warning("Invalid JSON from Ollama /api/tags: %s", exc)
        return {
            "reachable": True,
            "model_available": False,
            "model": cfg.ollama_model,
            "error": f"Invalid response from Ollama: {exc}",
        }

    models = payload.get("models", [])
    available_names = [m.get("name", "") for m in models if isinstance(m, dict)]
    model_available = cfg.ollama_model in available_names

    result: Dict[str, Any] = {
        "reachable": True,
        "model_available": model_available,
        "model": cfg.ollama_model,
    }
    if not model_available:
        result["error"] = (
            f"Model '{cfg.ollama_model}' is not installed in Ollama. "
            f"Available models: {available_names}"
        )
    return result


def run_test_inference(
    prompt: str = "Reply with exactly: MailMind AI ready.",
    settings: Optional[Settings] = None,
) -> str:
    """Run a simple test inference against the local Ollama model with error handling."""
    if not prompt or not prompt.strip():
        raise ValueError("Prompt must not be empty.")

    cfg = settings or get_settings()
    health = check_ollama_health(settings=cfg)
    if not health["reachable"]:
        raise LLMConnectionError(health.get("error", "Ollama server is unreachable."))
    if not health["model_available"]:
        raise LLMModelNotFoundError(health.get("error", f"Model '{cfg.ollama_model}' not found."))

    llm = create_chat_model(settings=cfg)
    try:
        response = llm.invoke(prompt)
    except httpx.TimeoutException as exc:
        logger.error("LLM inference timed out: %s", exc)
        raise LLMInferenceError(
            f"LLM inference timed out after {cfg.ollama_timeout_seconds}s"
        ) from exc
    except Exception as exc:
        logger.error("LLM inference failed: %s", exc)
        raise LLMInferenceError(f"LLM inference failed: {exc}") from exc

    content = getattr(response, "content", "")
    if not isinstance(content, str) or not content.strip():
        raise LLMInferenceError("LLM returned an empty response.")
    return content.strip()
