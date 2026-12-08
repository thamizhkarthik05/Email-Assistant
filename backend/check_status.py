from app.database.session import session_scope, stable_account_id, get_engine, init_db
from app.database.models.email_model import ProcessedEmail
from app.database.models.sync_state_model import SyncState
from sqlalchemy import select, func, inspect
import os

# Initialize DB if needed
engine = get_engine()

with session_scope() as session:
    # Check tables
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    print("Tables:", tables)
    
    # Check sync_states count
    try:
        count = session.execute(select(func.count()).select_from(SyncState)).scalar()
        print("SyncState rows:", count)
    except Exception as e:
        print("SyncState error:", e)
    
    # Check processed_emails count
    try:
        count = session.execute(select(func.count()).select_from(ProcessedEmail)).scalar()
        print("ProcessedEmail rows:", count)
    except Exception as e:
        print("ProcessedEmail error:", e)
    
    # List all SyncState rows
    try:
        rows = session.execute(select(SyncState)).scalars().all()
        print("SyncState rows:", [str(r) for r in rows])
    except Exception as e:
        print("SyncState list error:", e)
    
    # List all ProcessedEmail rows (just IDs)
    try:
        rows = session.execute(select(ProcessedEmail.id)).scalars().all()
        print("ProcessedEmail IDs:", list(rows))
    except Exception as e:
        print("ProcessedEmail list error:", e)

# Compute stable account ID for the likely Gmail address
email = "kaarthik.m2005@gmail.com"
aid = stable_account_id(email)
print(f"\nStable account ID for {email}: {aid}")
