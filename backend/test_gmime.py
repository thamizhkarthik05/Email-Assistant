from email.message import EmailMessage
from email.utils import getaddresses

# Test with EmailMessage
msg = EmailMessage()
msg["To"] = "kaarthik.m2005@gmail.com"
msg["Cc"] = "other@example.com"
msg["From"] = "sender@example.com"

raw = msg.as_string()
print("Raw message:")
print(raw)
print()

# Parse the message
from email.parser import Parser
parsed = Parser().parsebytes(raw.encode())

# Get the To header
to_header = parsed["To"]
print(f"To header: {to_header!r}")

decoded = msg["To"]  # simplified
print(f"decoded To: {decoded!r}")

pairs = getaddresses([decoded])
print(f"getaddresses result: {pairs}")

for name, addr in pairs:
    print(f"  name={name!r}, addr={addr!r}, type(addr)={type(addr).__name__}")
