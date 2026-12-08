import sys
sys.path.insert(0, r'.')

from app.services.email_processing.email_fetcher import EmailFetcher
import inspect
source = inspect.getsource(EmailFetcher.list_recent_uids)
print(source)