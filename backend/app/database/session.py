"""SQLAlchemy engine, session, and schema management for MailMind AI.

Design goals (Phase 3):
- Single local SQLite database file (no cloud database).
- Safe initialization: tables are created only if missing; existing files
  are never deleted or dropped during schema changes.
- Schema evolution: ``create_all()`` creates new tables; ``migrate_schema()``
  adds missing columns to existing tables via ALTER TABLE so upgrades are
  non-destructive.
- Stable account identification: accounts are keyed by a SHA-256 hash of
  the normalized email address. Credentials are never stored in the DB.
- Session management: thread-safe session factory; callers are responsible
  for closing sessions (use as a context manager).
"""

import hashlib
import logging
import os
from contextlib import contextmanager
from typing import Generator, Optional

from sqlalchemy import (
    create_engine,
    event,
    inspect,
    text,
)
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

logger = logging.getLogger("mailmind.database")

# Declarative base shared by all database models.
Base = declarative_base()

# Module-level engine and session factory (initialized by init_db).
_engine: Optional[Engine] = None
_session_factory: Optional[sessionmaker] = None

# Default database file location: backend/mailmind.db
DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "mailmind.db")
DEFAULT_DB_PATH = os.path.abspath(DEFAULT_DB_PATH)


def stable_account_id(email_address: str) -> str:
    """Return a stable, credential-free account identifier.

    The identifier is a SHA-256 hash of the lowercased, stripped email
    address. It is stable across restarts and does not require storing
    the email address or any credential in the database.
    """
    normalized = email_address.strip().lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _database_url(db_path: str) -> str:
    """Build a SQLAlchemy SQLite URL for the given file path."""
    # Use absolute path; check_same_thread=False allows use across
    # FastAPI request threads (sessions are short-lived and not shared).
    return f"sqlite:///{db_path}?check_same_thread=False"


def _enable_sqlite_pragmas(dbapi_connection, connection_record) -> None:
    """Apply safe SQLite pragmas on each new connection.

    - WAL mode: better concurrent read performance, single writer.
    - foreign_keys: enforce referential integrity.
    - busy_timeout: wait briefly for lock contention instead of failing.
    """
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
    finally:
        cursor.close()


def init_db(db_path: Optional[str] = None) -> Engine:
    """Initialize the database engine and session factory.

    Creates the database file if it does not exist. Existing files are
    preserved. Tables are created only if they are missing
    (``create_all`` never drops tables).

    Returns the SQLAlchemy engine.
    """
    global _engine, _session_factory

    path = db_path or DEFAULT_DB_PATH
    directory = os.path.dirname(path)
    if directory and not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)

    url = _database_url(path)
    engine = create_engine(url, echo=False, pool_pre_ping=True)
    event.listen(engine, "connect", _enable_sqlite_pragmas)

    # Create tables that are missing; never drop or alter existing tables.
    Base.metadata.create_all(engine)

    _engine = engine
    _session_factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    logger.info("Database initialized at %s", path)
    return engine


def get_engine() -> Engine:
    """Return the initialized engine, initializing with defaults if needed."""
    global _engine
    if _engine is None:
        return init_db()
    return _engine


def get_session_factory() -> sessionmaker:
    """Return the initialized session factory."""
    global _session_factory
    if _session_factory is None:
        init_db()
    assert _session_factory is not None
    return _session_factory


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Provide a transactional scope around a series of operations.

    Commits on success, rolls back on exception, and always closes the
    session.
    """
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def migrate_schema() -> None:
    """Evolve the schema non-destructively.

    For each model table, inspects existing columns and adds any columns
    declared on the model but missing from the database via ALTER TABLE.
    Tables and existing columns are never dropped or modified.

    This is intended for additive schema changes between Phase 3
    releases. Destructive changes (dropping tables/columns) are out of
    scope for this phase and must be handled manually.
    """
    engine = get_engine()
    inspector = inspect(engine)

    for table in Base.metadata.tables.values():
        table_name = table.name
        existing_columns = {
            col["name"] for col in inspector.get_columns(table_name)
        }

        for column in table.columns:
            if column.name in existing_columns:
                continue

            # Build an ALTER TABLE ADD COLUMN statement. SQLite supports
            # adding a column with a type and optional DEFAULT.
            col_type = column.type.compile(engine.dialect)
            default_clause = ""
            if column.default is not None and column.default.is_scalar:
                default_clause = f" DEFAULT {column.default.arg}"

            sql = text(
                f"ALTER TABLE {table_name} "
                f"ADD COLUMN {column.name} {col_type}{default_clause}"
            )
            with engine.begin() as conn:
                conn.execute(sql)
            logger.info(
                "Added missing column %s.%s (%s)", table_name, column.name, col_type
            )


import tempfile

def reset_engine_for_tests() -> None:
    """Test helper: reinitialize the engine to a fresh test database.

    Uses a temporary file (not :memory:) so that all connections share
    the same database. This is needed because TestClient creates separate
    request contexts, each with its own connection.

    Only used by tests; never in production.
    """
    global _engine, _session_factory
    _engine = None
    _session_factory = None
    # Use a temp file so that all connections share the same database.
    # The file is not deleted so that subsequent connections can access it.
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    init_db(path)
