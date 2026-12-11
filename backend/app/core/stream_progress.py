import contextlib
import logging
from contextvars import ContextVar
from typing import Callable, Iterator, Optional

logger = logging.getLogger(__name__)

ProgressEmitter = Callable[[str, str], None]

_progress_emitter_var: ContextVar[Optional[ProgressEmitter]] = ContextVar(
    "stream_progress_emitter",
    default=None,
)


def emit_stream_status(stage: str, message: str) -> None:
    """
    Emit a real-time SSE status event if a progress emitter is active in the current context.
    Becomes a 0ms no-op for blocking REST endpoints, CLI jobs, or eval suites.
    """
    emitter = _progress_emitter_var.get()
    if emitter is None:
        return
    try:
        emitter(str(stage), str(message))
    except Exception as exc:
        logger.debug("emit_stream_status_skipped stage=%s err=%s", stage, exc)


@contextlib.contextmanager
def stream_progress_context(emitter: Optional[ProgressEmitter]) -> Iterator[None]:
    """Bind an active SSE status emitter to the current execution context."""
    token = _progress_emitter_var.set(emitter)
    try:
        yield
    finally:
        _progress_emitter_var.reset(token)
