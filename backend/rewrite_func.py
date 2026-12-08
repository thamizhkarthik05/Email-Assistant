#!/usr/bin/env python
import sys

filepath = r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend\app\services\email\imap_service.py'

with open(filepath, 'r') as f:
    content = f.read()

func_start = content.find('def _message_to_metadata')
func_end = content.find('\n\ndef ', func_start)
if func_end == -1:
    func_end = content.find('\n\n', func_start)
if func_end == -1:
    func_end = len(content)

# Current function text
func_text = content[func_start:func_end]

# New function - compute recipient before return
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
        read="\Seen" in (getattr(msg, "flags", []) or []),
    )'''

new_content = content[:func_start] + new_func + content[func_end:]

with open(filepath, 'w') as f:
    f.write(new_content)

print("Function rewritten successfully")
