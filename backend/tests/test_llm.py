"""Unit, mock, and integration tests for local Ollama LLM configuration (Module 1.4)."""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
import pytest
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.llm import (
    LLMConnectionError,
    LLMInferenceError,
    LLMModelNotFoundError,
    check_ollama_health,
    create_chat_model,
    run_test_inference,
)


# ---------------------------------------------------------------------------
# Unit Tests: Configuration Validation
# ---------------------------------------------------------------------------


def test_settings_defaults_load_cleanly() -> None:
    """Verify default Settings load with expected Ollama model and URL."""
    settings = get_settings()
    assert settings.ollama_model == "qwen2.5:3b"
    assert settings.ollama_base_url == "http://localhost:11434"
    assert settings.ollama_timeout_seconds >= 1


@pytest.mark.parametrize(
    "kwargs",
    [
        {"ollama_base_url": "ftp://localhost:11434"},
        {"ollama_model": "   "},
        {"ollama_temperature": 2.5},
        {"ollama_timeout_seconds": 0},
    ],
)
def test_invalid_configuration_raises_validation_error(kwargs: dict) -> None:
    """Verify invalid configuration values are rejected by Pydantic."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **kwargs)


def test_create_chat_model_uses_settings() -> None:
    """Verify ChatOllama is constructed from centralized Settings."""
    custom = Settings(
        _env_file=None,
        ollama_base_url="http://localhost:11434/",
        ollama_model="qwen2.5:3b",
        ollama_temperature=0.1,
        ollama_timeout_seconds=30,
    )
    chat = create_chat_model(settings=custom)
    assert chat.model == "qwen2.5:3b"
    assert chat.base_url == "http://localhost:11434"
    assert chat.temperature == 0.1


# ---------------------------------------------------------------------------
# Mock-Based Tests: Error & Edge-Case Handling
# ---------------------------------------------------------------------------


def test_unavailable_ollama_server_mock() -> None:
    """Verify unreachable Ollama server is reported cleanly and raises LLMConnectionError."""
    cfg = Settings(_env_file=None, ollama_base_url="http://127.0.0.1:19999")
    with patch("app.llm.httpx.get", side_effect=httpx.ConnectError("Connection refused")):
        health = check_ollama_health(settings=cfg)
        assert health["reachable"] is False
        assert health["model_available"] is False
        with pytest.raises(LLMConnectionError):
            run_test_inference("Hello", settings=cfg)


def test_unavailable_model_mock() -> None:
    """Verify missing model in Ollama raises LLMModelNotFoundError."""
    cfg = Settings(_env_file=None, ollama_model="nonexistent-model:99b")
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"models": [{"name": "qwen2.5:3b"}]}

    with patch("app.llm.httpx.get", return_value=mock_resp):
        health = check_ollama_health(settings=cfg)
        assert health["reachable"] is True
        assert health["model_available"] is False
        with pytest.raises(LLMModelNotFoundError):
            run_test_inference("Hello", settings=cfg)


def test_inference_timeout_mock() -> None:
    """Verify inference timeout is wrapped in LLMInferenceError."""
    cfg = Settings(_env_file=None, ollama_timeout_seconds=5)
    mock_llm = MagicMock()
    mock_llm.invoke.side_effect = httpx.TimeoutException("Timed out")

    with (
        patch("app.llm.check_ollama_health", return_value={"reachable": True, "model_available": True}),
        patch("app.llm.create_chat_model", return_value=mock_llm),
    ):
        with pytest.raises(LLMInferenceError, match="timed out"):
            run_test_inference("Hello", settings=cfg)


def test_empty_llm_response_mock() -> None:
    """Verify empty LLM output raises LLMInferenceError."""
    mock_llm = MagicMock()
    mock_llm.invoke.return_value = SimpleNamespace(content="   ")

    with (
        patch("app.llm.check_ollama_health", return_value={"reachable": True, "model_available": True}),
        patch("app.llm.create_chat_model", return_value=mock_llm),
    ):
        with pytest.raises(LLMInferenceError, match="empty response"):
            run_test_inference("Hello")


def test_empty_prompt_rejected() -> None:
    """Verify empty prompts raise ValueError before calling the LLM."""
    with pytest.raises(ValueError, match="empty"):
        run_test_inference("   ")


# ---------------------------------------------------------------------------
# Integration Tests: Real Local Ollama + Qwen 2.5:3B
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_real_ollama_health_check() -> None:
    """Integration test: verify live Ollama server and qwen2.5:3b availability."""
    health = check_ollama_health()
    assert health["reachable"] is True, f"Ollama not reachable: {health}"
    assert health["model_available"] is True, f"Model not available: {health}"


@pytest.mark.integration
def test_real_ollama_qwen_inference() -> None:
    """Integration test: verify qwen2.5:3b generates a real response via ChatOllama."""
    reply = run_test_inference("Reply with two words: MailMind ready.")
    assert isinstance(reply, str)
    assert len(reply) > 0
