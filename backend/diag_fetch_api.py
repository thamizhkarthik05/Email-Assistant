import sys
sys.path.insert(0, r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend')
import imap_tools
import inspect

# Get the full fetch method source
source = inspect.getsource(imap_tools.MailBox.fetch)
print(imap_tools.__version__)
print("=" * 70)
print(source)