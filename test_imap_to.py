from imap_tools import MailMessage

# Case 1: Single recipient string
msg_str = b'From: test@example.com\r\nTo: single@example.com\r\nSubject: test\r\nDate: 01 Jan 2024\r\n\r\nHello'
mm = MailMessage(fetch_data=[msg_str, [], []])
to_val = mm.to
print(f'Case 1 - Single string: to = {to_val!r} (type={type(to_val).__name__})')

# Case 2: Recipient with display name
msg_str2 = b'From: test@example.com\r\nTo: "Display Name" <two@example.com>\r\nSubject: test\r\nDate: 01 Jan 2024\r\n\r\nHello'
mm2 = MailMessage(fetch_data=[msg_str2, [], []])
to_val2 = mm2.to
print(f'Case 2 - Display name: to = {to_val2!r} (type={type(to_val2).__name__})')

# Case 3: Multiple recipients (comma-separated)
msg_str3 = b'From: test@example.com\r\nTo: one@example.com, two@example.com\r\nSubject: test\r\nDate: 01 Jan 2024\r\n\r\nHello'
mm3 = MailMessage(fetch_data=[msg_str3, [], []])
to_val3 = mm3.to
print(f'Case 3 - Multiple: to = {to_val3!r} (type={type(to_val3).__name__})')

# Case 4: Empty/no to
msg_str4 = b'From: test@example.com\r\nSubject: test\r\nDate: 01 Jan 2024\r\n\r\nHello'
mm4 = MailMessage(fetch_data=[msg_str4, [], []])
to_val4 = mm4.to
print(f'Case 4 - No To: to = {to_val4!r} (type={type(to_val4).__name__})')
