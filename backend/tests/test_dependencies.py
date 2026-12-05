"""Dependency verification tests for MailMind AI backend (Module 1.3)."""

import importlib
import sys

import pytest

REQUIRED_MODULES = [
    "langchain",
    "langchain_core",
    "langchain_ollama",
    "langgraph",
    "fastapi",
    "uvicorn",
    "pydantic",
    "pydantic_settings",
    "sqlalchemy",
    "imap_tools",
    "dotenv",
    "pytest",
    "httpx",
]


def test_running_inside_backend_venv() -> None:
    """Ensure tests are executed from the project's virtual environment."""
    assert ".venv" in sys.prefix, f"Expected .venv in sys.prefix, got {sys.prefix}"


@pytest.mark.parametrize("module_name", REQUIRED_MODULES)
def test_required_dependency_importable(module_name: str) -> None:
    """Verify every required Phase 1 dependency imports without errors."""
    mod = importlib.import_module(module_name)
    assert mod is not None
