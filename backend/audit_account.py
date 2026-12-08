import sqlite3
import sys
sys.path.insert(0, r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend')

from app.database.session import stable_account_id
from app.services.email.email_account_service import email_account_service

# Get the current configured account status
status = email_account_service.get_status()
print('Configured:', status.configured)
print('Email address:', status.email_address)
print('Provider:', status.provider)

if status.email_address:
    account_id = stable_account_id(status.email_address)
    print()
    print('Computed account_id (SHA-256 of normalized email):')
    print(account_id)
    print()
    print('Email address normalized:', status.email_address.strip().lower())
else:
    print()
    print('No account currently configured in memory.')
    print()
    # Check the database directly
    conn = sqlite3.connect(r'C:\Users\kaart\OneDrive\Documents\ACADEMICS\SEMESTER 8\PROJECTS\EMAIL ASSISSTANT\backend\mailmind.db')
    cursor = conn.cursor()
    
    # List all tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    print('Database tables:', tables)
    
    # Check processed_emails table
    for table in tables:
        table_name = table[0]
        cursor.execute(f'PRAGMA table_info({table_name})')
        columns = cursor.fetchall()
        print(f'\nTable: {table_name} columns:', [c[1] for c in columns])
        
        # Get row count
        cursor.execute(f'SELECT COUNT(*) FROM {table_name}')
        count = cursor.fetchone()[0]
        print(f'Row count: {count}')
        
        if count > 0:
            cursor.execute(f'SELECT account_id FROM {table_name} LIMIT 3')
            rows = cursor.fetchall()
            print(f'Sample account_ids:')
            for row in rows:
                print(f'  {row[0]}')
    
    conn.close()