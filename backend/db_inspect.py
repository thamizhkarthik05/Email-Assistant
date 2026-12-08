import sqlite3, os

db_path = r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend\mailmind.db'
print(f'DB exists: {os.path.exists(db_path)}')
print(f'DB size: {os.path.getsize(db_path)} bytes')

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

cursor.execute('SELECT name FROM sqlite_master WHERE type="table"')
tables = cursor.fetchall()
print(f'Tables: {tables}')

for table in tables:
    tname = table[0]
    cursor.execute(f'SELECT COUNT(*) FROM {tname}')
    count = cursor.fetchone()[0]
    print(f'  {tname}: {count} rows')
    cursor.execute(f'SELECT sql FROM sqlite_master WHERE name="{tname}"')
    schema = cursor.fetchone()[0]
    print(f'  Schema: {schema[:200]}...')

# Show sync state details
cursor.execute('SELECT * FROM sync_states')
rows = cursor.fetchall()
print(f'Sync state rows: {rows}')
if rows:
    row = rows[0]
    print(f'  account_id: {row[1]}')
    print(f'  mailbox: {row[2]}')
    print(f'  uid_validity: {row[3]}')
    print(f'  last_processed_uid: {row[4]}')
    print(f'  last_sync_at: {row[5]}')
    print(f'  sync_status: {row[6]}')
    print(f'  error_message: {row[7]}')

conn.close()