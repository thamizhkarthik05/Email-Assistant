"""Regression test for EmailRecipient tuple input bug (Phase 4).

Verifies that EmailRecipient handles tuple inputs correctly via the
header_extractor fix.

The original error:
  1 validation error for EmailRecipient
  Input should be a valid string
  input_value=('kaarthik.m2005@gmail.com',)
  input_type=tuple

This occurred when `addr` from `getaddresses()` was not a string,
causing a tuple to be passed to `EmailRecipient.email_address`.
"""

import pytest
from unittest.mock import MagicMock

from app.services.email_processing.header_extractor import extract_recipients
from app.schemas.processed_email import EmailRecipient


def test_extract_recipients_normal_string():
    """Test with normal string email address in To header."""
    msg = MagicMock()
    msg.get.return_value = 'kaarthik.m2005@gmail.com'
    result = extract_recipients(msg, 'To')
    assert len(result) == 1
    assert result[0].email_address == 'kaarthik.m2005@gmail.com'
    assert isinstance(result[0].email_address, str)


def test_extract_recipients_with_display_name():
    """Test with display-name formatted recipient."""
    msg = MagicMock()
    msg.get.return_value = '"Kaarthik M2" <kaarthik.m2005@gmail.com>'
    result = extract_recipients(msg, 'To')
    assert len(result) == 1
    assert result[0].email_address == 'kaarthik.m2005@gmail.com'
    assert isinstance(result[0].email_address, str)


def test_extract_recipients_empty_header():
    """Test with missing/empty recipient header."""
    msg = MagicMock()
    msg.get.return_value = ''
    result = extract_recipients(msg, 'To')
    assert len(result) == 0


def test_email_recipient_schema_string():
    """Verify EmailRecipient schema accepts plain string email_address."""
    r = EmailRecipient(email_address='test@example.com', recipient_type='to')
    assert r.email_address == 'test@example.com'


def test_email_recipient_schema_no_email():
    """Verify EmailRecipient works without email_address."""
    r = EmailRecipient(recipient_type='to')
    assert r.email_address is None
    assert r.recipient_type == 'to'


def test_email_recipient_schema_with_display_name():
    """Verify EmailRecipient with display name."""
    r = EmailRecipient(display_name='Test User', email_address='test@example.com', recipient_type='to')
    assert r.display_name == 'Test User'
    assert r.email_address == 'test@example.com'
    assert r.recipient_type == 'to'


def test_email_recipients_field_types_always_str_or_none():
    """Regression: every extracted email_address must be str or None, never a tuple.

    This is the critical regression test for the tuple-input bug. It verifies
    that the fix in header_extractor.py ensures email_address is never an
    accidental tuple.
    """
    msg = MagicMock()
    msg.get.return_value = 'kaarthik.m2005@gmail.com'
    result = extract_recipients(msg, 'To')
    for r in result:
        addr = r.email_address
        # The critical assertion: email_address must never be a tuple
        assert not (isinstance(addr, tuple)), (
            f'email_address is a tuple! Got {addr!r} ({type(addr)})'
        )
        assert isinstance(addr, (str, type(None))), (
            f'email_address is {type(addr)}, expected str or None'
        )


def test_extract_recipients_with_patched_tuple_addr(monkeypatch):
    """Reproduce the original bug: getaddresses() returning a 1-tuple as addr.

    The original error was:
      1 validation error for EmailRecipient
      Input should be a valid string
      input_value=('kaarthik.m2005@gmail.com',)
      input_type=tuple

    This test patches getaddresses to return a single-element tuple as the
    addr value, verifying that the fix in header_extractor.py safely coerces
    it to None instead of passing a tuple to EmailRecipient.
    """
    import app.services.email_processing.header_extractor as hep

    # Patch getaddresses to return a 1-tuple as addr — the exact bug scenario
    original = hep.getaddresses

    def mock_getaddresses(values):
        return [('Test Display', ('test@example.com',))]

    monkeypatch.setattr(hep, 'getaddresses', mock_getaddresses)

    try:
        msg = MagicMock()
        msg.get.return_value = 'some header value'
        result = extract_recipients(msg, 'To')

        assert len(result) == 1
        assert result[0].display_name == 'Test Display'
        assert result[0].email_address is None  # fix: safely coerced to None
        assert result[0].recipient_type == 'to'

        # The critical assertion: email_address must never be a tuple
        addr = result[0].email_address
        assert not isinstance(addr, tuple), f'email_address is a tuple! Got {addr!r}'
        assert isinstance(addr, (str, type(None))), f'email_address is {type(addr)}'
    finally:
        monkeypatch.setattr(hep, 'getaddresses', original)


def test_extract_recipients_with_empty_tuple_addr(monkeypatch):
    """Test malformed addr: empty tuple as returned by getaddresses().

    Verifies that extract_recipients() handles the edge case where
    getaddresses() returns an empty tuple as the addr value, safely
    coercing it to None instead of passing a tuple to EmailRecipient.
    """
    import app.services.email_processing.header_extractor as hep

    original = hep.getaddresses

    def mock_getaddresses_empty_tuple(values):
        # Empty tuple as addr — edge case from the bug report
        return [('Name', ())]

    monkeypatch.setattr(hep, 'getaddresses', mock_getaddresses_empty_tuple)

    try:
        msg = MagicMock()
        msg.get.return_value = 'test header'
        result = extract_recipients(msg, 'To')

        # Should return 1 recipient with empty-tuple addr
        assert len(result) == 1

        # email_address should be safely None (not a tuple)
        assert result[0].email_address is None

        # Critical: email_address must never be a tuple
        addr = result[0].email_address
        assert not isinstance(addr, tuple), f'email_address is a tuple! Got {addr!r}'
        assert isinstance(addr, (str, type(None))), f'email_address is {type(addr)}'
    finally:
        monkeypatch.setattr(hep, 'getaddresses', original)


def test_extract_recipients_with_multi_element_tuple_addr(monkeypatch):
    """Test malformed addr: multi-element tuple as returned by getaddresses().

    Verifies that extract_recipients() handles the edge case where
    getaddresses() returns a multi-element tuple as the addr value, safely
    coercing it to None instead of passing a tuple to EmailRecipient.
    """
    import app.services.email_processing.header_extractor as hep

    original = hep.getaddresses

    def mock_getaddresses_multi_element(values):
        # Multi-element tuple as addr (unusual but possible with edge headers)
        return [('Name', ('a@b.com', 'extra'))]

    monkeypatch.setattr(hep, 'getaddresses', mock_getaddresses_multi_element)

    try:
        msg = MagicMock()
        msg.get.return_value = 'test header'
        result = extract_recipients(msg, 'To')

        # Should return 1 recipient with multi-element-tuple addr
        assert len(result) == 1

        # email_address should be safely None (not a tuple)
        assert result[0].email_address is None

        # Critical: email_address must never be a tuple
        addr = result[0].email_address
        assert not isinstance(addr, tuple), f'email_address is a tuple! Got {addr!r}'
        assert isinstance(addr, (str, type(None))), f'email_address is {type(addr)}'
    finally:
        monkeypatch.setattr(hep, 'getaddresses', original)
