import sys
sys.path.insert(0, r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend')

with open(r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend\app\services\email\imap_service.py', 'r') as f:
    content = f.read()

# Find the _message_to_metadata function and rewrite it completely
# We need to:
# 1. Add recipient normalization before the return
# 2. Ensure proper indentation

# The current broken state has duplicate code and indentation issues
# Let's rebuild the function from scratch

# Find function start
func_start = content.find('def _message_to_metadata')
if func_start == -1:
    print("Could not find function")
    sys.exit(1)

# Find function end (next function at same class level)
func_end = content.find('\n\n', func_start)
if func_end == -1:
    func_end = func_start + 2000

# Extract current function
func_section = content[func_start:func_end]

# Build the new function
new_func = '''def _message_to_metadata(self, msg) -> EmailMetadata:
    """Convert an imap-tools MailMessage to EmailMetadata."""
    headers = getattr(msg, "headers", {}) or {}
    message_id = None
    if isinstance(headers, dict):
        message_id = headers.get("Message-ID") or headers.get("Message-Id")
    if not message_id:
        message_id = getattr(msg, "message_id", None)

    # Normalize recipient: msg.to can be a string, 1-tuple, 2-tuple (name, email),
    # or None. Extract the email string safely; reject malformed values.
    raw_recipient = getattr(msg, "to", None)
    if isinstance(raw_recipient, tuple):
        # Take the last element if it is a string, otherwise None
        recipient = raw_recipient[-1] if raw_recipient and isinstance(raw_recipient[-1], str) else None
    else:
        recipient = raw_recipient
    
    return EmailMetadata(
        uid=getattr(msg, "uid", "") or "",
        message_id=message_id,
        sender=getattr(msg, "from_", None),
        recipient=recipient,
        subject=getattr(msg, "subject", None),
        date=getattr(msg, "date_str", None)
        or (getattr(msg, "date", None).isoformat() if getattr(msg, "date", None) else None),
        read="\\Seen" in (getattr(msg, "flags", []) or []),
    )'''

# Replace the function in the content
new_content = content[:func_start] + new_func + content[func_end:]

with open(r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend\app\services\email\imap_service.py', 'w') as f:
    f.write(new_content)

print("Function rewritten successfully")
" 2>&1