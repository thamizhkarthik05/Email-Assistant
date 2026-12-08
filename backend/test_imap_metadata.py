"""Production-boundary tests for IMAPService._message_to_metadata().

Tests the actual method with various recipient formats.
"""
import sys
sys.path.insert(0, r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend')

from unittest.mock import MagicMock, patch
from app.services.email.imap_service import IMAPService
from app.schemas.email import EmailMetadata


# Use a real simple class instead of MagicMock to avoid issues
class MockMsg:
    """A simple mock class for imap-tools MailMessage."""
    def __init__(self, to_value):
        self.uid = '1'
        self.from_ = 'sender@example.com'
        self.subject = 'Test Subject'
        self.date_str = '01 Jan 2024'
        self.flags = []
        self.message_id = None
        self.to = to_value


def test_string_recipient():
    """Test with a normal string recipient."""
    msg = MockMsg('test@example.com')
    service = IMAPService.__new__(IMAPService)
    result = IMAPService._message_to_metadata(service, msg)
    assert result.recipient == 'test@example.com', f"Expected 'test@example.com', got {result.recipient!r}"
    assert result.uid == '1'
    assert result.subject == 'Test Subject'
    print('PASS: test_string_recipient')


def test_one_element_tuple():
    """Test with a 1-tuple recipient (the original bug case)."""
    msg = MockMsg(('test@example.com',))
    service = IMAPService.__new__(IMAPService)
    result = IMAPService._message_to_metadata(service, msg)
    assert result.recipient == 'test@example.com', f"Expected 'test@example.com', got {result.recipient!r}"
    print('PASS: test_one_element_tuple')


def test_display_name_tuple():
    """Test with a (display_name, email) 2-tuple."""
    msg = MockMsg(('Display Name', 'test@example.com'))
    service = IMAPService.__new__(IMAPService)
    result = IMAPService._message_to_metadata(service, msg)
    assert result.recipient == 'test@example.com', f"Expected 'test@example.com', got {result.recipient!r}"
    print('PASS: test_display_name_tuple')


def test_none_recipient():
    """Test with no recipient."""
    msg = MockMsg(None)
    service = IMAPService.__new__(IMAPService)
    result = IMAPService._message_to_metadata(service, msg)
    assert result.recipient is None, f"Expected None, got {result.recipient!r}"
    print('PASS: test_none_recipient')


def test_empty_tuple():
    """Test with an empty tuple."""
    msg = MockMsg(())
    service = IMAPService.__new__(IMAPService)
    result = IMAPService._message_to_metadata(service, msg)
    assert result.recipient is None, f"Expected None, got {result.recipient!r}"
    print('PASS: test_empty_tuple')


def test_malformed_tuple():
    """Test with a non-string tuple (e.g., mixed types)."""
    msg = MockMsg(('test@example.com', 123))
    service = IMAPService.__new__(IMAPService)
    result = IMAPService._message_to_metadata(service, msg)
    assert result.recipient is None, f"Expected None for malformed tuple, got {result.recipient!r}"
    print('PASS: test_malformed_tuple')


def test_multiple_recipients_not_supported():
    """Test that multiple recipients (comma-separated) are handled."""
    msg = MockMsg('test1@example.com, test2@example.com')
    service = IMAPService.__new__(IMAPService)
    result = IMAPService._message_to_metadata(service, msg)
    assert result.recipient == 'test1@example.com, test2@example.com', \
        f"Expected raw string, got {result.recipient!r}"
    print('PASS: test_multiple_recipients_not_supported (no crash)')


def test_metadata_fields_preserved():
    """Verify that other metadata fields are preserved correctly."""
    msg = MockMsg('test@example.com')
    msg.message_id = '<msg123@test.com>'
    msg.uid = '3'
    service = IMAPService.__new__(IMAPService)
    result = IMAPService._message_to_metadata(service, msg)
    
    assert result.uid == '3', f"UID not preserved, got {result.uid}"
    assert result.message_id == '<msg123@test.com>', f"Message-ID not preserved, got {result.message_id}"
    assert result.subject == 'Test Subject', f"Subject not preserved, got {result.subject}"
    assert result.recipient == 'test@example.com', f"Recipient not preserved, got {result.recipient}"
    print('PASS: test_metadata_fields_preserved')


def run_all_tests():
    """Run all tests and report results."""
    tests = [
        test_string_recipient,
        test_one_element_tuple,
        test_display_name_tuple,
        test_none_recipient,
        test_empty_tuple,
        test_malformed_tuple,
        test_multiple_recipients_not_supported,
        test_metadata_fields_preserved,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f'FAIL: {test.__name__}: {e}')
            failed += 1
    
    print(f'\nResults: {passed} passed, {failed} failed out of {len(tests)} tests')
    return failed == 0


if __name__ == '__main__':
    success = run_all_tests()
    sys.exit(0 if success else 1)