import os
import shutil
import sys
import tempfile
from pathlib import Path

# Prepare an isolated temporary workspace BEFORE importing app/agent modules
# so import-time singletons (engine, SessionLocal, STORAGE_DIR, SqliteSaver,
# PersistentLongTermStore) never touch real backend/jobagent.db, chat_history.sqlite, or storage/.
_TEST_TMP_DIR = Path(tempfile.mkdtemp(prefix="jobagent_pytest_"))
_TEST_DB_PATH = _TEST_TMP_DIR / "test_jobagent.db"
_TEST_MEMORY_DB_PATH = _TEST_TMP_DIR / "test_chat_history.sqlite"
_TEST_STORAGE_DIR = _TEST_TMP_DIR / "storage"
_TEST_STORAGE_DIR.mkdir(parents=True, exist_ok=True)

os.environ["TESTING"] = "1"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB_PATH.as_posix()}"
os.environ["STORAGE_DIR"] = str(_TEST_STORAGE_DIR)
os.environ["AGENT_MEMORY_DB_PATH"] = str(_TEST_MEMORY_DB_PATH)

# Ensure backend module can be imported regardless of working directory
backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

import pytest
from fastapi.testclient import TestClient
from app.core.database import Base, SessionLocal, engine, get_db, set_db_session_provider
from app.main import app

TEST_DB_URL = os.environ["DATABASE_URL"]
test_engine = engine
TestingSessionLocal = SessionLocal


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()
    try:
        from agent.graph import conn as checkpointer_conn
        checkpointer_conn.close()
    except Exception:
        pass
    try:
        from agent.memory import long_term_store
        if getattr(long_term_store, "_conn", None) is not None:
            long_term_store._conn.close()
    except Exception:
        pass
    shutil.rmtree(_TEST_TMP_DIR, ignore_errors=True)


@pytest.fixture
def db_session():
    session = TestingSessionLocal()
    set_db_session_provider(lambda: session)
    try:
        yield session
    finally:
        set_db_session_provider(None)
        session.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    set_db_session_provider(lambda: db_session)
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        set_db_session_provider(None)
        app.dependency_overrides.clear()
