with open('C:\\Users\\kaart\\OneDrive\\Documents\\ACADEMICS\\SEMESTER 8\\PROJECTS\\EMAIL ASSISSTANT\\backend\\app\\services\\email\\imap_service.py', 'r') as f:
    content = f.read()
checks = [
    'raw_recipient = getattr(msg, "to", None)' in content,
    'isinstance(raw_recipient, tuple)' in content,
    'recipient=recipient,' in content,
]
for c in checks:
    print(f'{c}: {"YES" if c else "NO"}')
