"""Base class and shared utilities for AI intelligence services.

Provides:
- LLM invocation with retry and structured output parsing
- Evidence validation (exact/normalized/unverified match)
- Deterministic fingerprint computation
- Model identity resolution from Ollama
"""

import hashlib
import json
import logging
import os
import platform
import re
import struct
import time
from typing import Any, Callable, Dict, Optional, Tuple, Type, TypeVar

import httpx
from langchain_ollama import ChatOllama
from pydantic import BaseModel, ValidationError

from app.ai.config import (
    ai_settings,
    MAX_CONTEXT_TOKENS,
    MAX_RETRIES_PER_CAPABILITY,
    TOTAL_ANALYSIS_TIMEOUT,
    TRUNCATION_STRATEGY_VERSION,
)
from app.config import Settings, get_settings
from app.llm import LLMConnectionError, LLMInferenceError, LLMModelNotFoundError

logger = logging.getLogger("mailmind.ai.services.base")

T = TypeVar("T", bound=BaseModel)


def _is_windows() -> bool:
    return platform.system() == "Windows"


def compute_sha256(text: str) -> str:
    """Compute SHA-256 hex digest of text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


import hashlib  # noqa: E402  (kept at top for clarity; moved here to avoid lint)


def normalize_text(text: str) -> str:
    """Normalize whitespace, case, and punctuation for evidence comparison."""
    import re

    text = text.lower()
    text = re.sub(r"[^\w\s]", "", text)
    return " ".join(text.split()).strip()


def compute_email_content_hash(
    subject: str,
    sender_email: str,
    recipients: str,
    plain_text_body: str,
    html_body: str,
    attachment_filenames: str,
) -> str:
    """Compute SHA-256 of the complete normalized email content.

    All fields selected for analysis are included so that any change
    anywhere in the email invalidates cached results.
    """
    combined = "\n".join(
        [
            f"subject:{subject or ''}",
            f"sender:{sender_email or ''}",
            f"recipients:{recipients or ''}",
            f"body:{plain_text_body or ''}",
            f"html:{html_body or ''}",
            f"attachments:{attachment_filenames or ''}",
        ]
    )
    return compute_sha256(combined)


def compute_fingerprint(
    email_content_hash: str,
    analysis_type: str,
    model_digest: str,
    prompt_version: str,
    output_schema_version: str,
    truncation_strategy_version: str,
) -> str:
    """Compute the deterministic analysis fingerprint.

    fingerprint = SHA-256(
        email_content_hash || analysis_type || model_digest ||
        prompt_version || output_schema_version || truncation_strategy_version
    )
    """
    combined = "||".join(
        [
            email_content_hash,
            analysis_type,
            model_digest,
            prompt_version,
            output_schema_version,
            truncation_strategy_version,
        ]
    )
    return compute_sha256(combined)


def truncate_text(text: str, max_tokens: int) -> Tuple[str, bool]:
    """Truncate text to approximately max_tokens words.

    Returns (truncated_text, was_truncated).
    """
    if not text:
        return text, False
    words = text.split()
    if len(words) <= max_tokens:
        return text, False
    truncated = " ".join(words[:max_tokens])
    return truncated + " ... [truncated]", True


def get_model_digest(settings: Optional[Settings] = None) -> Optional[str]:
    """Get the model digest from Ollama /api/tags.

    Returns the digest string (e.g. "sha256:...") or None if unavailable.
    Falls back to None if Ollama is unreachable.
    """
    cfg = settings or get_settings()
    tags_url = f"{cfg.ollama_base_url}/api/tags"
    try:
        response = httpx.get(tags_url, timeout=5.0)
        response.raise_for_status()
        payload = response.json()
    except Exception:
        return None

    models = payload.get("models", [])
    target = cfg.ollama_model
    for m in models:
        if isinstance(m, dict) and m.get("name") == target:
            return m.get("digest")
    return None


def resolve_model_identity(settings: Optional[Settings] = None) -> Tuple[str, Optional[str]]:
    """Resolve model identity for fingerprinting.

    Returns (model_identity, model_digest).
    model_digest may be None if unavailable; then model_identity is the
    fallback "model_name:version".
    """
    cfg = settings or get_settings()
    digest = get_model_digest(cfg)
    if digest:
        return f"{cfg.ollama_model}@{digest[:12]}", digest
    # Fallback: use model name only
    return cfg.ollama_model, None


class BaseAIService:
    """Base class for AI intelligence services.

    Provides LLM invocation with retry, JSON parsing, Pydantic validation,
    evidence validation, and fingerprint computation.
    """

    def __init__(
        self,
        analysis_type: str,
        prompt_version: str,
        output_schema_version: str,
        truncation_strategy_version: str = TRUNCATION_STRATEGY_VERSION,
        settings: Optional[Settings] = None,
    ) -> None:
        self.analysis_type = analysis_type
        self.prompt_version = prompt_version
        self.output_schema_version = output_schema_version
        self.truncation_strategy_version = truncation_strategy_version
        self.cfg = settings or get_settings()
        self.model_identity, self.model_digest = resolve_model_identity(self.cfg)
        self._llm: Optional[ChatOllama] = None

    @property
    def llm(self) -> ChatOllama:
        """Lazy-create a single ChatOllama instance (reused across calls)."""
        if self._llm is None:
            self._llm = create_chat_model(settings=self.cfg)
        return self._llm

    @llm.setter
    def llm(self, value: ChatOllama) -> None:
        """Allow setting the LLM instance (for testing/mocking)."""
        self._llm = value

    def _invoke_llm(self, prompt: str) -> str:
        """Invoke the LLM with timeout and error handling."""
        try:
            response = self.llm.invoke(prompt)
        except httpx.TimeoutException as exc:
            raise LLMInferenceError(
                f"LLM invocation timed out after {self.cfg.ollama_timeout_seconds}s"
            ) from exc
        except Exception as exc:
            raise LLMInferenceError(f"LLM invocation failed: {exc}") from exc

        content = getattr(response, "content", "")
        if not isinstance(content, str) or not content.strip():
            raise LLMInferenceError("LLM returned an empty response.")
        return content.strip()

    def _parse_and_validate(
        self, raw_text: str, schema: Type[T]
    ) -> T:
        """Parse LLM output as JSON and validate against Pydantic schema.

        Attempts to extract a JSON object from the text (in case the model
        wraps it in markdown or adds surrounding text).
        """
        # Try direct parse first
        try:
            data = json.loads(raw_text)
            return schema(**data)
        except (json.JSONDecodeError, ValidationError):
            pass

        # Try to find a JSON object embedded in the text
        match = re.search(r"\{.*\}", raw_text, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(0))
                return schema(**data)
            except (json.JSONDecodeError, ValidationError):
                pass

        raise ValidationError(
            f"LLM output could not be parsed as valid JSON for {schema.__name__}",
            schema,
        )

    def analyze_with_retry(
        self,
        prompt: str,
        schema: Type[T],
        max_retries: int = MAX_RETRIES_PER_CAPABILITY,
    ) -> T:
        """Invoke LLM, parse, validate, with at most one retry on failure."""
        last_error: Optional[Exception] = None
        for attempt in range(1, max_retries + 1):
            try:
                raw = self._invoke_llm(prompt)
                return self._parse_and_validate(raw, schema)
            except (LLMInferenceError, ValidationError) as exc:
                last_error = exc
                logger.warning(
                    "Attempt %d/%d failed for %s: %s",
                    attempt,
                    max_retries,
                    self.analysis_type,
                    exc,
                )
                if attempt < max_retries:
                    time.sleep(0.5)
        raise last_error or LLMInferenceError("All LLM attempts failed")

    @staticmethod
    def validate_evidence(
        llm_evidence: str, email_text: str
    ) -> Tuple[str, str, float, str]:
        """Validate that LLM evidence quotation appears in email text.

        Returns (matched_evidence, match_type, match_score, verification_status).

        match_type: "exact" | "normalized" | "unverified"
        match_score: 1.0 (exact), 0.5 (normalized), 0.0 (unverified)
        verification_status: "pass" | "partial" | "fail"
        """
        if not llm_evidence or not email_text:
            return "[unverified]", "unverified", 0.0, "fail"

        # Exact match
        if llm_evidence in email_text:
            return llm_evidence, "exact", 1.0, "pass"

        # Normalized match (whitespace/case normalized)
        norm_evidence = normalize_text(llm_evidence)
        norm_email = normalize_text(email_text)
        if norm_evidence and norm_evidence in norm_email:
            return llm_evidence, "normalized", 0.5, "partial"

        # Unverified
        return "[unverified]", "unverified", 0.0, "fail"

    def compute_fingerprint(
        self,
        email_content_hash: str,
    ) -> str:
        """Compute the deterministic analysis fingerprint for this service."""
        return compute_fingerprint(
            email_content_hash=email_content_hash,
            analysis_type=self.analysis_type,
            model_digest=self.model_digest or "fallback",
            prompt_version=self.prompt_version,
            output_schema_version=self.output_schema_version,
            truncation_strategy_version=self.truncation_strategy_version,
        )


def create_chat_model(settings: Optional[Settings] = None) -> ChatOllama:
    """Create a configured ChatOllama instance (re-exported from app.llm)."""
    from app.llm import create_chat_model as _create

    return _create(settings=settings)

