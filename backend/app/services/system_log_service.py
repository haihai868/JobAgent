import logging
from typing import Any, Callable, Dict, Optional
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.admin import SystemLog
from app.services.audit_service import sanitize_audit_payload

logger = logging.getLogger(__name__)
_VALID_LEVELS = {"INFO", "WARNING", "ERROR", "CRITICAL"}


class SystemLogService:
    """
    Persists runtime errors and operational events using an isolated DB session
    so logging never interferes with (or gets lost during) caller transaction rollbacks.
    """

    @staticmethod
    def log(
        *,
        level: str,
        service: str,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        request_id: Optional[str] = None,
        session_factory: Optional[Callable[[], Session]] = None,
    ) -> Optional[SystemLog]:
        normalized_level = (level or "ERROR").strip().upper()
        if normalized_level not in _VALID_LEVELS:
            normalized_level = "ERROR"

        safe_context = sanitize_audit_payload(context or {})
        if not isinstance(safe_context, dict):
            safe_context = {"value": safe_context}

        factory = session_factory or SessionLocal
        db: Optional[Session] = None
        try:
            db = factory()
            entry = SystemLog(
                level=normalized_level,
                service=(service or "api").strip().lower()[:64],
                message=str(message or "")[:4000],
                context=safe_context,
                request_id=str(request_id)[:64] if request_id else None,
            )
            db.add(entry)
            db.commit()
            db.refresh(entry)
            return entry
        except Exception as exc:
            logger.error(
                "system_log_persist_failed service=%s level=%s request_id=%s err=%s",
                service,
                normalized_level,
                request_id,
                exc,
            )
            if db is not None:
                try:
                    db.rollback()
                except Exception:
                    pass
            return None
        finally:
            if db is not None:
                try:
                    db.close()
                except Exception:
                    pass

    @classmethod
    def log_error(
        cls,
        *,
        service: str,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        request_id: Optional[str] = None,
        session_factory: Optional[Callable[[], Session]] = None,
    ) -> Optional[SystemLog]:
        return cls.log(
            level="ERROR",
            service=service,
            message=message,
            context=context,
            request_id=request_id,
            session_factory=session_factory,
        )
