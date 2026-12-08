"""AI intelligence configuration for Phase 4.

Centralized settings for the AI intelligence layer, including:
- Prompt version constants
- Output schema version constants
- Truncation strategy version
- Token limits for email content truncation
- Queue capacity and timeout values
- Worker lock file path
"""

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from pathlib import Path

# ---------------------------------------------------------------------------
# Prompt / schema version constants
# ---------------------------------------------------------------------------
# Bump these when prompts or Pydantic output schemas change so that
# cached fingerprints correctly invalidate.
PROMPT_VERSION_CLASSIFICATION = "1.0.0"
PROMPT_VERSION_PRIORITY = "1.0.0"
PROMPT_VERSION_SUMMARIZATION = "1.0.0"
PROMPT_VERSION_INTENT = "1.0.0"
PROMPT_VERSION_ACTIONS = "1.0.0"
PROMPT_VERSION_SENTIMENT = "1.0.0"

OUTPUT_SCHEMA_VERSION = "1.0.0"
TRUNCATION_STRATEGY_VERSION = "1"

# Maximum email content tokens supplied to the LLM.
# Emails longer than this are truncated; truncation is part of the
# fingerprint so a different truncation limit invalidates cached results.
MAX_CONTEXT_TOKENS = 2000

# Queue capacity for batch job submission (in-memory).
MAX_QUEUE_SIZE = 10

# Timeout values (seconds)
LLM_INVOCATION_TIMEOUT = 60  # per LLM call
MAX_RETRIES_PER_CAPABILITY = 1  # one initial attempt + at most one retry
TOTAL_ANALYSIS_TIMEOUT = 180  # hard deadline per email (seconds)

# Worker lock file path
WORKER_LOCK_DIR = Path.home() / ".mailmind_ai"
WORKER_LOCK_FILE = WORKER_LOCK_DIR / "worker.lock"


class AISettings(BaseSettings):
    """Typed settings for the AI intelligence layer."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Reuse existing Ollama configuration values from app.config where
    # available; these are defaults if the main settings are not loaded.
    ollama_base_url: str = Field(default="http://localhost:11434")
    ollama_model: str = Field(default="qwen2.5:3b", min_length=1)
    ollama_temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    ollama_timeout_seconds: int = Field(default=60, ge=1, le=600)

    @field_validator("ollama_base_url")
    @classmethod
    def _validate_base_url(cls, value: str) -> str:
        cleaned = value.strip().rstrip("/")
        if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
            raise ValueError("OLLAMA_BASE_URL must start with 'http://' or 'https://'")
        return cleaned


# Module-level singleton
ai_settings = AISettings()
