"""FastAPI routes for Phase 4 AI intelligence capabilities.

Endpoints:
- POST /api/ai/analyze - Analyze a single email
- POST /api/ai/analyze/batch - Analyze a batch of emails
- GET /api/ai/status - Get AI status
- GET /api/ai/emails/{email_id}/intelligence - Get intelligence results
- GET /api/ai/emails/{email_id}/action-items - Get action items
- POST /api/ai/emails/{email_id}/reanalyze - Reanalyze an email
- GET /api/ai/jobs/{job_id} - Get job status
"""

from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.ai.config import ai_settings, MAX_QUEUE_SIZE
from app.ai.orchestrator import IntelligenceOrchestrator
from app.ai.repositories.job import JobRepository
from app.ai.worker.job_manager import job_queue, submit_job
from app.database.models.ai_analysis_job import AIAnalysisJob
from app.database.models.ai_intelligence_result import AIIntelligenceResult
from app.database.models.email_model import ProcessedEmail
from app.database.session import session_scope

router = APIRouter(prefix="/api/ai", tags=["AI Intelligence"])

# Module-level orchestrator (single instance, services reused)
_orchestrator: Optional[IntelligenceOrchestrator] = None


def _get_orchestrator() -> IntelligenceOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = IntelligenceOrchestrator()
    return _orchestrator


# ---------------------------------------------------------------------------
# Request/Response schemas
# ---------------------------------------------------------------------------


class AnalyzeRequest(BaseModel):
    email_id: int = Field(..., description="Processed email ID to analyze")
    capabilities: Optional[List[str]] = Field(
        None, description="Capabilities to run (default: all)"
    )


class AnalyzeResponse(BaseModel):
    email_id: int
    job_id: Optional[int] = None
    status: str  # "accepted" | "completed" | "partial" | "failed"
    results: dict = {}
    errors: dict = {}
    completed: List[str] = []
    skipped: List[str] = []


class AnalyzeBatchRequest(BaseModel):
    email_ids: List[int] = Field(..., description="List of email IDs to analyze")
    capabilities: Optional[List[str]] = Field(
        None, description="Capabilities to run (default: all)"
    )


class AnalyzeBatchResponse(BaseModel):
    job_id: int
    status: str = "accepted"
    message: str


class JobStatusResponse(BaseModel):
    job_id: int
    status: str
    error_message: Optional[str] = None
    created_at: Optional[str] = None
    completed_at: Optional[str] = None


class IntelligenceResultResponse(BaseModel):
    email_id: int
    analysis_type: str
    result: dict
    model_identity: str
    completed_at: Optional[str] = None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/analyze",
    response_model=AnalyzeResponse,
    summary="Analyze a single email with AI intelligence",
)
def analyze_email(request: AnalyzeRequest):
    """Run intelligence analysis on one email.

    Runs synchronously and returns results immediately.
    """
    orchestrator = _get_orchestrator()

    with session_scope() as session:
        email = session.get(ProcessedEmail, request.email_id)
        if not email:
            raise HTTPException(status_code=404, detail="Email not found")

        result = orchestrator.analyze_email(
            email=email,
            capabilities=request.capabilities,
        )

    return AnalyzeResponse(
        email_id=request.email_id,
        job_id=None,
        status=result["job_status"],
        results=result["results"],
        errors=result["errors"],
        completed=result["completed"],
        skipped=result["skipped"],
    )


@router.post(
    "/analyze/batch",
    response_model=AnalyzeBatchResponse,
    summary="Analyze a batch of emails",
)
def analyze_batch(request: AnalyzeBatchRequest):
    """Submit a batch analysis job.

    Returns 202 Accepted with a job ID. Use GET /api/ai/jobs/{job_id}
    to check status.
    """
    result = submit_job(owner_id="default")

    if result["http_status"] == 429:
        raise HTTPException(
            status_code=429,
            detail="Queue full. Please retry later.",
        )

    return AnalyzeBatchResponse(
        job_id=result["job_id"],
        status="accepted",
        message="Batch analysis job submitted",
    )


@router.get(
    "/status",
    summary="Get AI analysis status",
)
def get_ai_status():
    """Get overall AI intelligence status (queue depth, worker health)."""
    return {
        "queue_size": job_queue.qsize(),
        "queue_max": MAX_QUEUE_SIZE,
        "orchestrator_ready": _orchestrator is not None,
    }


@router.get(
    "/emails/{email_id}/intelligence",
    response_model=List[IntelligenceResultResponse],
    summary="Get all intelligence results for an email",
)
def get_email_intelligence(email_id: int):
    """Retrieve all persisted intelligence results for an email."""
    with session_scope() as session:
        email = session.get(ProcessedEmail, email_id)
        if not email:
            raise HTTPException(status_code=404, detail="Email not found")

        results = []
        for at in [
            "classification",
            "priority",
            "summary",
            "intent",
            "actions",
            "sentiment",
        ]:
            stmt = select(AIIntelligenceResult).where(
                AIIntelligenceResult.email_id == email_id,
                AIIntelligenceResult.analysis_type == at,
            )
            rows = session.execute(stmt).scalars().all()
            import json

            for row in rows:
                try:
                    result_data = json.loads(row.result_json)
                except json.JSONDecodeError:
                    result_data = {"error": "cached result corrupt"}

                results.append(
                    IntelligenceResultResponse(
                        email_id=email_id,
                        analysis_type=at,
                        result=result_data,
                        model_identity=row.model_identity,
                        completed_at=row.completed_at.isoformat()
                        if row.completed_at
                        else None,
                    )
                )
        return results


@router.get(
    "/emails/{email_id}/action-items",
    summary="Get action items for an email",
)
def get_email_action_items(email_id: int):
    """Retrieve extracted action items for an email."""
    with session_scope() as session:
        email = session.get(ProcessedEmail, email_id)
        if not email:
            raise HTTPException(status_code=404, detail="Email not found")

        stmt = select(AIIntelligenceResult).where(
            AIIntelligenceResult.email_id == email_id,
            AIIntelligenceResult.analysis_type == "actions",
        )
        rows = session.execute(stmt).scalars().all()

        items = []
        import json

        for row in rows:
            try:
                data = json.loads(row.result_json)
                items.extend(data.get("items", []))
            except json.JSONDecodeError:
                pass

        return {"email_id": email_id, "items": items}


@router.post(
    "/emails/{email_id}/reanalyze",
    summary="Reanalyze an email (override cache)",
)
def reanalyze_email(email_id: int, request: AnalyzeRequest):
    """Force reanalysis of an email (bypasses cache via new fingerprint)."""
    orchestrator = _get_orchestrator()

    with session_scope() as session:
        email = session.get(ProcessedEmail, email_id)
        if not email:
            raise HTTPException(status_code=404, detail="Email not found")

        result = orchestrator.analyze_email(
            email=email,
            capabilities=request.capabilities,
        )

    return {
        "email_id": email_id,
        "status": result["job_status"],
        "results": result["results"],
        "errors": result["errors"],
        "completed": result["completed"],
    }


@router.get(
    "/jobs/{job_id}",
    response_model=JobStatusResponse,
    summary="Get job status",
)
def get_job_status(job_id: int):
    """Get the status of an AI analysis job."""
    with session_scope() as session:
        job = session.get(AIAnalysisJob, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        return JobStatusResponse(
            job_id=job.id,
            status=job.status,
            error_message=job.error_message,
            created_at=job.created_at.isoformat() if job.created_at else None,
            completed_at=job.completed_at.isoformat() if job.completed_at else None,
        )
