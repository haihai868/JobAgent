from contextlib import contextmanager
from contextvars import ContextVar
from typing import Callable, Generator, Iterator, Optional, Tuple
from sqlalchemy import JSON, create_engine, event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from app.core.config import settings

# Cross-dialect JSON type supporting JSONB on PostgreSQL and JSON on SQLite
JsonType = JSON().with_variant(JSONB(), "postgresql")

_ACTIVE_DB_SESSION: ContextVar[Optional[Session]] = ContextVar("_ACTIVE_DB_SESSION", default=None)
_DB_SESSION_PROVIDER: Optional[Callable[[], Session]] = None


def set_db_session_provider(provider: Optional[Callable[[], Session]]) -> None:
    """Register or clear a global DB session provider (used by test fixtures without importing app.main)."""
    global _DB_SESSION_PROVIDER
    _DB_SESSION_PROVIDER = provider


@contextmanager
def use_db_session(db: Session) -> Iterator[Session]:
    """Bind a scoped DB session to ContextVar so agent tools/memory reuse it safely."""
    token = _ACTIVE_DB_SESSION.set(db)
    try:
        yield db
    finally:
        _ACTIVE_DB_SESSION.reset(token)


def acquire_db_session() -> Tuple[Session, bool]:
    """
    Acquire an active SQLAlchemy Session.
    Returns `(session, should_close)` where `should_close` is True only for freshly opened SessionLocal().
    """
    ctx_db = _ACTIVE_DB_SESSION.get()
    if ctx_db is not None:
        return ctx_db, False
    if _DB_SESSION_PROVIDER is not None:
        return _DB_SESSION_PROVIDER(), False
    return SessionLocal(), True


def release_db_session(db: Optional[Session], should_close: bool) -> None:
    """Close session only when opened locally (never closes HTTP or test-injected sessions)."""
    if db is not None and should_close:
        db.close()


def _enable_sqlite_foreign_keys(target_engine) -> None:
    """Enforce SQLite foreign_keys pragma on every connection so CASCADE deletes work."""
    @event.listens_for(target_engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


# Database connection engine configuration
# Supports both SQLite (for local dev/testing) and PostgreSQL per tech stack
connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True
)
if settings.DATABASE_URL.startswith("sqlite"):
    _enable_sqlite_foreign_keys(engine)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """Dependency providing a database session for each request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
