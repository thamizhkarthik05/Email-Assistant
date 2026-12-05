"""Tests for HTML processing (Module 4).

All tests use synthetic HTML strings. No external resources are fetched,
no scripts execute, and no live providers are used.
"""

import pytest

from app.services.email_processing.html_processor import (
    contains_external_reference,
    contains_script,
    contains_style,
    html_to_text,
)


def test_plain_html_to_text():
    html = "<html><body><p>Hello <b>world</b></p></body></html>"
    text = html_to_text(html)
    assert "Hello" in text
    assert "world" in text


def test_script_removed():
    html = "<html><body><script>alert('x')</script><p>Safe text</p></body></html>"
    text = html_to_text(html)
    assert "alert" not in text
    assert "Safe text" in text


def test_style_removed():
    html = "<html><head><style>body { color: red; }</style></head><body><p>Text</p></body></html>"
    text = html_to_text(html)
    assert "color" not in text
    assert "Text" in text


def test_br_creates_newline():
    html = "Line one<br>Line two"
    text = html_to_text(html)
    assert "Line one" in text and "Line two" in text
    assert "\n" in text


def test_paragraph_break():
    html = "<p>First paragraph.</p><p>Second paragraph.</p>"
    text = html_to_text(html)
    assert "First paragraph." in text
    assert "Second paragraph." in text


def test_external_reference_detected_but_not_fetched():
    html = '<img src="http://evil.example.com/track.png">'
    assert contains_external_reference(html) is True
    # html_to_text should not crash or fetch; the src is just dropped.
    text = html_to_text(html)
    assert "evil.example.com" not in text


def test_link_href_recorded_inline():
    html = '<a href="http://example.com/page">click here</a>'
    text = html_to_text(html)
    assert "click here" in text
    assert "example.com/page" in text


def test_empty_html():
    assert html_to_text("") == ""
    assert html_to_text("<html></html>") == ""


def test_malformed_html_does_not_crash():
    html = "<html><body><p>unclosed"
    text = html_to_text(html)
    assert "unclosed" in text


def test_contains_script():
    assert contains_script("<script>alert(1)</script>") is True
    assert contains_script("<p>no script</p>") is False


def test_contains_style():
    assert contains_style("<style>body{}</style>") is True
    assert contains_style("<p>no style</p>") is False


def test_quoted_reply_preserved():
    html = "<p>New message.</p><blockquote>On Monday, Alice wrote:<br>Original text.</blockquote>"
    text = html_to_text(html)
    assert "New message." in text
    assert "Original text." in text


def test_signature_preserved():
    html = "<p>Regards,<br>Alice</p>"
    text = html_to_text(html)
    assert "Regards," in text
    assert "Alice" in text
