import sqlite3, os
db_path = r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend\mailmind.db'
print(f'DB exists: {os.path.exists(db_path)}')
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Check sync_states
cursor.execute('SELECT * FROM sync_states')
rows = cursor.fetchall()
print(f'sync_states rows: {len(rows)}')
for row in rows:
    print(f'  {row}')

# Check processed_emails count
cursor.execute('SELECT COUNT(*) FROM processed_emails')
count = cursor.fetchone()[0]
print(f'processed_emails count: {count}')

# List all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print(f'Tables: {[t[0] for t in tables]}')

# Check each table's count
for table in [t[0] for t in tables]:
    try:
        cursor.execute(f'SELECT COUNT(*) FROM {table}')
        c = cursor.fetchone()[0]
        print(f'  {table} count: {c}')
    except Exception as e:
        print(f'  {table} error: {e}')

conn.close()
