import requests

# Let's trace the exact backend state flow

# 1. Check current backend state
print('=== 1. Current backend state ===')
r = requests.get('http://127.0.0.1:8000/api/email/status')
status = r.json()
print(f'   configured: {status["configured"]}')
print(f'   email_address: {status["email_address"]}')
print(f'   provider: {status["provider"]}')
print(f'   imap_connected: {status["imap_connected"]}')
print(f'   smtp_connected: {status["smtp_connected"]}')

# 2. What happens if we test IMAP (requires configured state)
print()
print('=== 2. Test IMAP (requires configured) ===')
try:
    r = requests.post('http://127.0.0.1:8000/api/email/test/imap')
    print(f'   IMAP test: {r.status_code}, {r.json()}')
except Exception as e:
    print(f'   IMAP test error: {e}')

# 3. What about test SMTP
print()
print('=== 3. Test SMTP (requires configured) ===')
try:
    r = requests.post('http://127.0.0.1:8000/api/email/test/smtp')
    print(f'   SMTP test: {r.status_code}, {r.json()}')
except Exception as e:
    print(f'   SMTP test error: {e}')

# 4. Check current status
print()
print('=== 4. Final status check ===')
r = requests.get('http://127.0.0.1:8000/api/email/status')
s = r.json()
print(f'   configured: {s["configured"]}')
print(f'   email_address: {s["email_address"]}')
print(f'   provider: {s["provider"]}')
