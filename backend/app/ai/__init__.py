"""MailMind AI Phase 4 — AI Intelligence Layer.

Modular email intelligence services:

- Classification
- Priority Detection
- Summarization
- Intent Extraction
- Action-Item Extraction
- Sentiment and Tone Analysis

All capabilities run locally via Ollama (qwen2.5:3b). No LangGraph,
no cloud APIs, no paid services in this phase.
"""

from app.ai.orchestrator import IntelligenceOrchestrator, ALL_CAPABILITIES, CAPABILITY_SERVICES
from app.ai.services.action_items import ActionsService
from app.ai.services.base import BaseAIService
from app.ai.services.classification import ClassificationService
from app.ai.services.intent import IntentService
from app.ai.services.priority import PriorityService
from app.ai.services.sentiment import SentimentToneService
from app.ai.services.summarization import SummarizationService

__all__ = [
    "IntelligenceOrchestrator",
    "ALL_CAPABILITIES",
    "CAPABILITY_SERVICES",
    "ActionsService",
    "BaseAIService",
    "ClassificationService",
    "IntentService",
    "PriorityService",
    "SentimentToneService",
    "SummarizationService",
]
