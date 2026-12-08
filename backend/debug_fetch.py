import sys
sys.path.insert(0, r'.')

from app.services.email.imap_service import IMAPService
from app.services.email_processing.email_fetcher import EmailFetcher
from unittest.mock import MagicMock, patch

# Create a test sync service
from app.database.session import reset_engine_for_tests
from app.database.repositories import EmailRepository, AttachmentRepository, SyncRepository
from app.services.email_processing.deduplication_service import DeduplicationService
reset_engine_for_tests()

svc = SyncService(
    email_repository=EmailRepository(),
    attachment_repository=AttachmentRepository(),
    sync_repository=SyncRepository(),
    deduplication_service=DeduplicationService(EmailRepository()),
)

# Mock the IMAP service
imap_instance = MagicMock()
imap_instance.is_connected.return_value = True
imap_instance.get_uid_validity.return_value = '1'
imap_instance.connect.return_value = None

# Mock fetch_recent to return some UIDs
mock_uids = ['101', '102', '103']
imap_instance.fetch_recent.return_value = [
    MagicMock(uid=uid) for uid in mock_uids
]

fetcher_instance = MagicMock()
fetcher_instance.list_recent_uids.return_value = mock_uids

# Patch the classes
with patch('app.services.email_processing.sync_service.IMAPService', return_value=imap_instance), \
     patch('app.services.email_processing.sync_service.EmailFetcher', return_value=fetcher_instance):
    
    result = svc.sync(
        account_id='user@example.com',
        mailbox='INBOX',
        batch_size=50
    )
    
    print('Sync Result:')
    print(f'  sync_status: {result.sync_status}')
    print(f'  messages_found: {result.messages_found}')
    print(f'  messages_new: {result.messages_new}')
    print(f'  messages_skipped: {result.messages_skipped}')
    print(f'  error_message: {result.error_message}')
    print()
    
    # DB check
    from app.database.session import session_scope
    from app.database.repositories import EmailRepository as ER
    with session_scope() as session:
        repo = ER(session)
        emails = repo.list_emails(session, 'user@example.com', 'INBOX')
        print(f'Email count in DB: {len(emails)}')
        for email in emails:
            print(f'  Email uid: {email.uid}, subject: {email.subject}')
    
    from app.database.repositories import SyncRepository as SR
    with session_scope() as session:
        sync_r = SR(session)
        state = sync_r.get_sync_state(session, 'user@example.com', 'INBOX')
        print(f'Sync state: last_processed_uid={state.last_processed_uid}, uid_validity={state.uid_validity}, sync_status={state.sync_status}')
"