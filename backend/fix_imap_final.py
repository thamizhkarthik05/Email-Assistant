#!/usr/bin/env python
import sys
import os

# Read the file
 filepath = os.path.join(os.path.expanduser('~'), '')  # just to use home dir
# Actually, use absolute path
 target_file = r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend\app\services\email\imap_service.py'

with open(target_file, 'r') as f:
    content = f.read()

# The function _message_to_metadata needs to be completely rewritten
# Find where it starts and ends
func_start = content.find('def _message_to_metadata')
if func_start == -1:
    print('Function not found')
    sys.exit(1)

# Find the end - look for the next function at same indentation level
# or a blank line followed by another function
rest = content[func_start:]
# Find next 'def ' at the class level (4 spaces)
import re
match = re.search(r'^\s+def \w+', rest, re.MULTILINE)
if match:
    func_end = match.start()
else:
    func_end = len(rest)

# Extract current function
func_text = rest[:func_end]

# Build the corrected function
new_func = '''    def _message_to_metadata(self, msg) -> EmailMetadata:
    \"\"\"Convert an imap-tools MailMessage to EmailMetadata.\"\"\"
    headers = getattr(msg, \"headers\", {}) or {}
    message_id = None
    if isinstance(headers, dict):
        message_id = headers.get(\"Message-ID\") or headers.get(\"Message-Id\")
    if not message_id:
        message_id = getattr(msg, \"message_id\", None)

    # Normalize recipient: msg.to can be a string, 1-tuple, 2-tuple (name, email),
    # or None. Extract the email string safely; reject malformed values.
    raw_recipient = getattr(msg, \"to\", None)
    if isinstance(raw_recipient, tuple):
        # Take the last element if it is a string, otherwise None
        recipient = raw_recipient[-1] if raw_recipient and isinstance(raw_recipient[-1], str) else None
    else:
        recipient = raw_recipient
    
    return EmailMetadata(
        uid=getattr(msg, \"uid\", \"\") or \"\",
        message_id=message_id,
        sender=getattr(msg, \"from_\", None),
        recipient=recipient,
        subject=getattr(msg, \"subject\", None),
        date=getattr(msg, \"date_str\", None)
        or (getattr(msg, \"date\", None).isoformat() if getattr(msg, \"date\", None) else None),
        read=\"\\\\Seen\" in (getattr(msg, \"flags\", []) or []),
    )'''

# Replace the function
new_content = content[:func_start] + new_func + content[func_end:]

with open(target_file, 'w') as f:
    f.write(new_content)

print('Function rewritten successfully')
" 2>&1