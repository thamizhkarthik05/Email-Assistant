"""Tests for fingerprint computation and determinism (Phase 4)."""

from app.ai.services.base import compute_email_content_hash, compute_fingerprint


class TestFingerprint:
    def test_deterministic(self):
        h1 = compute_email_content_hash(
            subject="Hi", sender_email="a@b.com", recipients="",
            plain_text_body="Hello", html_body="", attachment_filenames=""
        )
        h2 = compute_email_content_hash(
            subject="Hi", sender_email="a@b.com", recipients="",
            plain_text_body="Hello", html_body="", attachment_filenames=""
        )
        assert h1 == h2

    def test_fingerprint_changes_with_subject(self):
        h1 = compute_email_content_hash(
            subject="Hello", sender_email="a@b.com", recipients="",
            plain_text_body="Body", html_body="", attachment_filenames=""
        )
        h2 = compute_email_content_hash(
            subject="Goodbye", sender_email="a@b.com", recipients="",
            plain_text_body="Body", html_body="", attachment_filenames=""
        )
        assert h1 != h2

    def test_fingerprint_changes_with_sender(self):
        h1 = compute_email_content_hash(
            subject="Hi", sender_email="a@b.com", recipients="",
            plain_text_body="Body", html_body="", attachment_filenames=""
        )
        h2 = compute_email_content_hash(
            subject="Hi", sender_email="c@d.com", recipients="",
            plain_text_body="Body", html_body="", attachment_filenames=""
        )
        assert h1 != h2

    def test_fingerprint_includes_all_fields(self):
        # Changing only attachment filenames should change hash
        h1 = compute_email_content_hash(
            subject="Hi", sender_email="a@b.com", recipients="",
            plain_text_body="Body", html_body="", attachment_filenames=""
        )
        h2 = compute_email_content_hash(
            subject="Hi", sender_email="a@b.com", recipients="",
            plain_text_body="Body", html_body="", attachment_filenames="report.pdf"
        )
        assert h1 != h2

    def test_compute_fingerprint_full(self):
        fp1 = compute_fingerprint(
            email_content_hash="hash1",
            analysis_type="classification",
            model_digest="sha256:abc",
            prompt_version="1.0.0",
            output_schema_version="1.0.0",
            truncation_strategy_version="1",
        )
        fp2 = compute_fingerprint(
            email_content_hash="hash1",
            analysis_type="classification",
            model_digest="sha256:abc",
            prompt_version="1.0.0",
            output_schema_version="1.0.0",
            truncation_strategy_version="1",
        )
        assert fp1 == fp2
        assert len(fp1) == 64

    def test_fingerprint_changes_with_model(self):
        fp1 = compute_fingerprint(
            email_content_hash="hash1",
            analysis_type="classification",
            model_digest="sha256:abc",
            prompt_version="1.0.0",
            output_schema_version="1.0.0",
            truncation_strategy_version="1",
        )
        fp2 = compute_fingerprint(
            email_content_hash="hash1",
            analysis_type="classification",
            model_digest="sha256:def",
            prompt_version="1.0.0",
            output_schema_version="1.0.0",
            truncation_strategy_version="1",
        )
        assert fp1 != fp2
