from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator, Optional

_ACTIVE_AGENT_USER_ID: ContextVar[Optional[str]] = ContextVar("_ACTIVE_AGENT_USER_ID", default=None)
_IN_AGENT_EXECUTION: ContextVar[bool] = ContextVar("_IN_AGENT_EXECUTION", default=False)


@contextmanager
def agent_user_scope(user_id: Optional[str]) -> Iterator[None]:
    """Bind the authoritative state user_id for tools invoked inside an agent node."""
    normalized = str(user_id).strip() if user_id and str(user_id).strip() else None
    tok_active = _IN_AGENT_EXECUTION.set(True)
    tok_uid = _ACTIVE_AGENT_USER_ID.set(normalized)
    try:
        yield
    finally:
        _ACTIVE_AGENT_USER_ID.reset(tok_uid)
        _IN_AGENT_EXECUTION.reset(tok_active)


def is_in_agent_execution() -> bool:
    return _IN_AGENT_EXECUTION.get()


def get_active_agent_user_id() -> Optional[str]:
    return _ACTIVE_AGENT_USER_ID.get()
