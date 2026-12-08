import sys
sys.path.insert(0, r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend')

try:
    from app.services.email.imap_service import IMAPService
    print('Import successful')
except Exception as e:
    print(f'Import failed: {e}')
    import traceback
    traceback.print_exc()