"""AI analysis job manager and bounded queue dispatcher (Phase 4).

Implements the authoritative queue-submission sequence:

1. Create AIAnalysisJob row with status='pending'
2. Commit to SQLite
3. Call queue.put_nowait(job_block)
4. On success: return HTTP 202 Accepted with job ID
5. On queue.Full: update committed row to error, return HTTP 429
6. Crash recovery: startup discovers persisted pending jobs and schedules them

Queue capacity is bounded at 10 pending jobs. The queue is the authoritative
capacity mechanism; qsize() is never used as the final admission check.
"""

import logging
import queue
import threading
from typing import Callable, Dict, List, Optional

from app.ai.config import ai_settings, MAX_QUEUE_SIZE
from app.ai.repositories.job import JobRepository
from app.database.session import session_scope

logger = logging.getLogger("mailmind.ai.worker.job_manager")

# Bounded in-memory queue for pending AI analysis jobs.
# Capacity of 10; enforced by queue.put_nowait() raising queue.Full.
job_queue: "queue.Queue[dict]" = queue.Queue(maxsize=MAX_QUEUE_SIZE)

# Shutdown event for graceful worker shutdown.
shutdown_event = threading.Event()


def submit_job(owner_id: str = "default") -> dict:
    """Submit a new AI analysis job.

    Authoritative sequence:
    1. Create AIAnalysisJob row with status='pending'
    2. Commit to SQLite
    3. Call queue.put_nowait(job_block)
    4. On success: return 202 with job ID
    5. On queue.Full: update committed row to error, return 429

    Returns a dict with keys:
        - job_id: int
        - status: "accepted" | "error"
        - error_message: str (only on error)
        - http_status: int
    """
    # Step 1: Create job row
    job_id: Optional[int] = None
    try:
        with session_scope() as session:
            job_repo = JobRepository()
            job = job_repo.create_job(session, owner_id=owner_id)
            job_id = job.id
            # Commit happens here via session_scope context manager
    except Exception as exc:
        logger.exception("Failed to create AI analysis job row")
        return {
            "job_id": None,
            "status": "error",
            "error_message": f"Database error: {exc}",
            "http_status": 500,
        }

    assert job_id is not None

    # Step 2: Attempt queue insertion (authoritative capacity check)
    job_block = {
        "job_id": job_id,
        "owner_id": owner_id,
    }
    try:
        job_queue.put_nowait(job_block)
    except queue.Full:
        # Queue is full - update the committed job to error status
        logger.warning("Queue full; marking job %s as error", job_id)
        try:
            with session_scope() as session:
                job_repo = JobRepository()
                job_repo.update_job_status(
                    session,
                    job_id=job_id,
                    status="error",
                    error_message="queue_full",
                )
        except Exception as db_exc:
            logger.exception("Failed to update job %s to error status", job_id)
            db_exc = db_exc

        return {
            "job_id": job_id,
            "status": "error",
            "error_message": "queue_full",
            "http_status": 429,
        }

    # Step 3: Success
    logger.info("Job %s enqueued successfully", job_id)
    return {
        "job_id": job_id,
        "status": "accepted",
        "error_message": None,
        "http_status": 202,
    }


def get_pending_jobs_from_db() -> List[dict]:
    """Retrieve pending/processing jobs from SQLite for startup recovery."""
    with session_scope() as session:
        job_repo = JobRepository()
        jobs = job_repo.get_pending_jobs(session)
        return [
            {"job_id": j.id, "owner_id": j.owner_id} for j in jobs
        ]


def enqueue_pending_jobs() -> int:
    """Enqueue all pending jobs from SQLite into the bounded queue.

    Jobs that cannot be enqueued (queue full) remain in SQLite with
    status='pending' and will be retried on the next cycle.

    Returns the number of jobs successfully enqueued.
    """
    pending = get_pending_jobs_from_db()
    enqueued = 0
    for job_block in pending:
        try:
            job_queue.put_nowait(job_block)
            enqueued += 1
            logger.info("Re-enqueued job %s from pending state", job_block["job_id"])
        except queue.Full:
            # Queue still full; leave job in SQLite as pending
            logger.debug(
                "Job %s remains pending (queue full)", job_block["job_id"]
            )
            break  # Queue is full; no point trying remaining jobs
    return enqueued


def dequeue_job(timeout: Optional[float] = 1.0) -> Optional[dict]:
    """Dequeue a job from the bounded queue.

    Returns the job block dict, or None if the queue is empty
    (within the timeout).
    """
    try:
        return job_queue.get(timeout=timeout)
    except queue.Empty:
        return None


def mark_job_done(job_block: dict) -> None:
    """Mark a dequeued job as done in the queue."""
    job_queue.task_done()


__all__ = [
    "submit_job",
    "get_pending_jobs_from_db",
    "enqueue_pending_jobs",
    "dequeue_job",
    "mark_job_done",
    "job_queue",
    "shutdown_event",
]
