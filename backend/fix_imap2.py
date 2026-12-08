#!/usr/bin/env python
import sys
sys.path.insert(0, r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend')

with open('app/services/email/imap_service.py', 'r') as f:
    lines = f.readlines()

# Remove lines 365-375 (the first broken normalization block) and lines 398-403 (the second broken block)
# Keep lines 356-364 (before the first block) and lines 375-397 (the second block cleaned up)

new_lines = []
skip_until = None

for i, line in enumerate(lines):
    line_num = i + 1
    
    # Skip the first broken block (lines 366-374, 0-indexed 365-374)
    if 365 <= line_num <= 375:
        # But keep line 365 (the blank line before the block) if needed
        if line_num == 365:
            new_lines.append(line)  # Keep the blank line
        continue
    
    # Skip the second broken block (lines 398-403, 0-indexed 397-403)
    # But keep the second block's content, just fix it
    if 398 <= line_num <= 403:
        # Keep this line if it's the recipient=recipient, line or later
        if line_num >= 398 and 'recipient=recipient,' in line:
            # Keep from this line onward in the second block
            # But we need to restructure everything
            pass
        continue
    
    new_lines.append(line)

# Now we need to completely rewrite the function
# Let's just rewrite the whole file's _message_to_metadata section

with open('app/services/email/imap_service.py', 'w') as f:
    # Write a completely corrected function
    f.write('''    def _message_to_metadata(self, msg) -> EmailMetadata:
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
        )''')

print('File rewritten')