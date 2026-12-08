"""Tests for AI intelligence repositories (Phase 4)."""

from app.ai.repositories.intelligence import IntelligenceRepository
from app.ai.repositories.job import JobRepository
from app.database.session import reset_engine_for_tests, session_scope
from app.database.models.ai_analysis_job import AIAnalysisJob
from app.database.models.ai_intelligence_result import AIIntelligenceResult
from app.database.models.email_model import ProcessedEmail


def _make_email_in_db(session):
    email = ProcessedEmail(
        account_id="test_account", mailbox="INBOX", uid="1",
        subject="Test", sender_email="a@b.com", text_body="Hello world",
    )
    session.add(email)
    session.flush()
    return email


class TestIntelligenceRepository:
    def test_save_and_reuse_result(self):
        reset_engine_for_tests()
        repo = IntelligenceRepository()

        with session_scope() as session:
            email = _make_email_in_db(session)

            # Save result
            result = repo.save_intelligence_result(
                session,
                email_id=email.id,
                analysis_type="classification",
                fingerprint="abc123",
                result_json='{"category": "primary", "confidence": 0.9}',
                model_identity="qwen2.5:3b@abc123",
                model_digest="sha256:abc123",
                prompt_version="1.0.0",
                output_schema_version="1.0.0",
                truncation_strategy_version="1",
            )
            assert result.id is not None
            assert result.fingerprint == "abc123"

            # Reuse - same fingerprint returns same row
            result2 = repo.get_intelligence_result(
                session, email_id=email.id,
                analysis_type="classification", fingerprint="abc123",
            )
            assert result2.id == result.id
            assert result2.result_json == '{"category": "primary", "confidence": 0.9}'

            # Different fingerprint = different result
            result3 = repo.save_intelligence_result(
                session,
                email_id=email.id,
                analysis_type="classification",
                fingerprint="def456",
                result_json='{"category": "social", "confidence": 0.8}',
                model_identity="qwen2.5:3b@abc123",
                model_digest="sha256:abc123",
                prompt_version="1.0.0",
                output_schema_version="1.0.0",
                truncation_strategy_version="1",
            )
            assert result3.id != result.id


class TestJobRepository:
    def test_create_and_get_job(self):
        reset_engine_for_tests()
        repo = JobRepository()

        with session_scope() as session:
            job = repo.create_job(session, owner_id="user1")
            assert job.id is not None
            assert job.status == "pending"

            fetched = repo.get_job(session, job_id=job.id)
            assert fetched.id == job.id
            assert fetched.status == "pending"

    def test_job_items(self):
        reset_engine_for_tests()
        repo = JobRepository()

        with session_scope() as session:
            job = repo.create_job(session, owner_id="user1")
            email = _make_email_in_db(session)
            item = repo.create_job_item(session, job_id=job.id, email_id=email.id)
            assert item.job_id == job.id
            assert item.email_id == email.id

            items = repo.get_job_items(session, job_id=job.id)
            assert len(items) == 1
            assert items[0].email_id == email.id


class TestCapabilityRepository:
    def test_capability_state_crud(self):
        reset_engine_for_tests()
        repo = IntelligenceRepository()
        job_repo = JobRepository()

        with session_scope() as session:
            job = job_repo.create_job(session, owner_id="user1")
            email = _make_email_in_db(session)
            item = job_repo.create_job_item(session, job_id=job.id, email_id=email.id)

            # Upsert capability
            cap = repo.upsert_capability(
                session,
                job_item_id=item.id,
                analysis_type="classification",
                fingerprint="fp1",
                status="processing",
                attempt_count=1,
            )
            assert cap.status == "processing"
            assert cap.attempt_count == 1

            # Mark completed
            cap2 = repo.mark_capability_completed(
                session, job_item_id=item.id,
                analysis_type="classification", fingerprint="fp1",
            )
            assert cap2.status == "completed"
            assert cap2.completed_at is not None

    def test_record_attempt(self):
        reset_engine_for_tests()
        repo = IntelligenceRepository()
        job_repo = JobRepository()

        with session_scope() as session:
            job = job_repo.create_job(session, owner_id="user1")
            email = _make_email_in_db(session)
            item = job_repo.create_job_item(session, job_id=job.id, email_id=email.id)

            attempt = repo.record_attempt(
                session,
                job_item_id=item.id,
                capability_type="classification",
                attempt_number=1,
                fingerprint="fp1",
                status="failed",
                error_code="validation_error",
                error_message="Invalid JSON",
            )
            assert attempt.attempt_number == 1
            assert attempt.status == "failed"

            attempts = repo.get_attempts_for_capability(
                session, job_item_id=item.id, capability_type="classification"
            )
            assert len(attempts) == 1
