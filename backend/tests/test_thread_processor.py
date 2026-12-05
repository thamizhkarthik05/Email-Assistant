"""Tests for thread processing (Module 6).

All tests use synthetic inputs. No network, no real credentials.
"""

import pytest

from app.services.email_processing.thread_processor import (
    compute_thread_id,
    extract_thread_relationships,
)


def test_references_present_uses_first_reference():
    tid = compute_thread_id(
        message_id="<new@example.com>",
        in_reply_to="<parent@example.com>",
        references=["<root@example.com>", "<parent@example.com>"],
    )
    assert tid == "<root@example.com>"


def test_in_reply_to_when_no_references():
    tid = compute_thread_id(
        message_id="<new@example.com>",
        in_reply_to="<parent@example.com>",
        references=[],
    )
    assert tid == "<parent@example.com>"


def test_message_id_owns_thread_when_no_references():
    tid = compute_thread_id(
        message_id="<new@example.com>",
        in_reply_to=None,
        references=[],
    )
    assert tid == "<new@example.com>"


def test_subject_sender_fallback_is_deterministic():
    tid1 = compute_thread_id(None, None, [], subject="Hello", sender_email="a@b.com")
    tid2 = compute_thread_id(None, None, [], subject="Hello", sender_email="a@b.com")
    assert tid1 == tid2
    assert tid1.startswith("thread:")


def test_different_subject_gives_different_thread():
    tid_a = compute_thread_id(None, None, [], subject="Hello", sender_email="a@b.com")
    tid_b = compute_thread_id(None, None, [], subject="Bye", sender_email="a@b.com")
    assert tid_a != tid_b


def test_no_info_returns_none():
    assert compute_thread_id(None, None, []) is None


def test_extract_thread_relationships_full():
    result = extract_thread_relationships(
        message_id="<new@example.com>",
        in_reply_to="<parent@example.com>",
        references=["<root@example.com>", "<parent@example.com>"],
        subject="Hello",
        sender_email="a@b.com",
    )
    assert result["thread_id"] == "<root@example.com>"
    assert result["parent_message_id"] == "<parent@example.com>"
    assert result["latest_message_id"] == "<new@example.com>"
    assert "<root@example.com>" in result["message_ids"]
    assert "<parent@example.com>" in result["message_ids"]
    assert "<new@example.com>" in result["message_ids"]


def test_extract_thread_relationships_dedupes():
    result = extract_thread_relationships(
        message_id="<dup@example.com>",
        in_reply_to="<dup@example.com>",
        references=["<dup@example.com>"],
    )
    assert result["message_ids"] == ["<dup@example.com>"]


def test_normalize_thread_id():
    from app.services.email_processing.thread_processor import normalize_thread_id
    assert normalize_thread_id("  <x@example.com>  ") == "<x@example.com>"
    assert normalize_thread_id(None) is None


def test_multi_message_same_references_gives_same_thread_id():
    """Messages with the same References header should get the same thread_id."""
    refs = ["<msg1@example.com>", "<msg2@example.com>"]
    # Message 1: has References
    tid1 = compute_thread_id(
        message_id="<msg1@example.com>",
        in_reply_to=None,
        references=refs,
    )
    # Message 2: same References
    tid2 = compute_thread_id(
        message_id="<msg2@example.com>",
        in_reply_to=None,
        references=refs,
    )
    assert tid1 == tid2, f"Same References should give same thread_id: {tid1} != {tid2}"


def test_multi_message_same_message_id_gives_same_thread_id():
    """Messages with the same Message-ID should get the same thread_id."""
    mid = "<conversation@example.com>"
    # Message 1: has Message-ID
    tid1 = compute_thread_id(
        message_id=mid,
        in_reply_to=None,
        references=[],
    )
    # Message 2: same Message-ID
    tid2 = compute_thread_id(
        message_id=mid,
        in_reply_to=None,
        references=[],
    )
    assert tid1 == tid2, f"Same Message-ID should give same thread_id: {tid1} != {tid2}"


def test_multi_message_in_reply_to_gives_same_thread_id():
    """Messages with the same In-Reply-To should get the same thread_id."""
    irt = "<parent@example.com>"
    # Message 1: has In-Reply-To
    tid1 = compute_thread_id(
        message_id="<msg1@example.com>",
        in_reply_to=irt,
        references=[],
    )
    # Message 2: same In-Reply-To
    tid2 = compute_thread_id(
        message_id="<msg2@example.com>",
        in_reply_to=irt,
        references=[],
    )
    assert tid1 == tid2, f"Same In-Reply-To should give same thread_id: {tid1} != {tid2}"


def test_references_takes_priority_over_message_id():
    """When both References and Message-ID are present, References should win."""
    tid = compute_thread_id(
        message_id="<different@example.com>",
        in_reply_to=None,
        references=["<root@example.com>"],
    )
    assert tid == "<root@example.com>"


def test_in_reply_to_takes_priority_over_subject_sender_fallback():
    """When In-Reply-To is present, subject/sender fallback is not used."""
    tid = compute_thread_id(
        message_id="<new@example.com>",
        in_reply_to="<parent@example.com>",
        references=[],
        subject="Random Subject",
        sender_email="other@example.com",
    )
    assert tid == "<parent@example.com>"
