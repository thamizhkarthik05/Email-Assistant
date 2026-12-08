import sys
sys.path.insert(0, r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend')

# Read the file
with open(r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend\app\services\email\imap_service.py', 'r') as f:
    content = f.read()

# The old code
old_code = """    def fetch_message_raw(self, uid: str) -> Optional[bytes]:
        """Return raw RFC822 bytes for a message UID, or None if not found."""
        try:
            msg = self._mailbox.uid(uid)  # type: ignore[attr-defined]
            return msg.raw
        except Exception:
            return None"""

# The new code with diagnostics
new_code = """    def fetch_message_raw(self, uid: str) -> Optional[bytes]:
        """Return raw RFC822 bytes for a message UID, or None if not found.

        Captures diagnostic information about the fetch operation without
        exposing email content or credentials.
        """
        was_connected = self.is_connected()
        was_selected = self._selected_folder is not None

        try:
            # Use imap-tools fetch with uid_list instead of non-existent uid() method.
            # uid_list=[uid] causes the IMAP SEARCH to be bypassed and the
            # specific UIDs to be fetched directly.
            messages = list(self._mailbox.fetch(uid_list=[uid]))
            if messages:
                msg = messages[0]
                raw = getattr(msg, "raw", None)
                raw_len = len(raw) if raw else 0
                return raw
            return None
        except Exception as exc:
            # Log diagnostic information (never email content, bodies, or attachments)
            logger.warning(
                "fetch_message_raw uid=%s connected=%s selected=%s error=%s",
                uid, was_connected, was_selected, str(exc),
            )
            return None"""

if old_code in content:
    content = content.replace(old_code, new_code)
    with open(r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend\app\services\email\imap_service.py', 'w') as f:
        f.write(content)
    print("Patch applied successfully")
else:
    print("Old code not found - may already be patched or different")
    # Show what's actually there
    import re
    m = re.search(r'def fetch_message_raw.*?return None', content, re.DOTALL)
    if m:
        print("Current code:")
        print(m.group(0))
