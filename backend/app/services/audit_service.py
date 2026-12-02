import uuid
from datetime import date, datetime
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models.admin import AuditLog

_SENSITIVE_KEY_TOKENS = (
    "password",
    "password_hash",
    "secret",
    "api_key",
    "apikey",
    "access_token",
    "refresh_token",
    "authorization",
    "private_key",
    "client_secret",
    "token",
)
_MAX_STRING_LEN = 4000
_REDACTED = "[REDACTED]"


def _is_sensitive_key(key: str) -> bool:
    lowered = str(key).strip().lower()
    return any(tok in lowered for tok in _SENSITIVE_KEY_TOKENS)


def sanitize_audit_payload(payload: Any) -> Any:
    """Recursively redact sensitive keys and coerce values into JSON-safe structures."""
    if payload is None:
        return None
    if isinstance(payload, dict):
        cleaned: Dict[str, Any] = {}
        for raw_key, raw_val in payload.items():
            key_str = str(raw_key)
            if _is_sensitive_key(key_str):
                cleaned[key_str] = _REDACTED
            else:
                cleaned[key_str] = sanitize_audit_payload(raw_val)
        return cleaned
    if isinstance(payload, (list, tuple, set)):
        return [sanitize_audit_payload(item) for item in payload]
    if isinstance(payload, uuid.UUID):
        return str(payload)
    if isinstance(payload, (datetime, date)):
        return payload.isoformat()
    if isinstance(payload, str):
        if len(payload) > _MAX_STRING_LEN:
            return payload[:_MAX_STRING_LEN] + "...[truncated]"
        return payload
    if isinstance(payload, (int, float, bool)):
        return payload
    text = str(payload)
    return text[:_MAX_STRING_LEN] + "...[truncated]" if len(text) > _MAX_STRING_LEN else text


class AuditService:
    """
    Append-only audit trail service.

    Intentionally provides no update or delete methods to enforce audit immutability.
    By default `commit=False` so the AuditLog participates in the caller's atomic transaction.
    """

    @staticmethod
    def record(
        db: Session,
        *,
        admin_user_id: Optional[uuid.UUID],
        action: str,
        resource_type: str,
        resource_id: Optional[str] = None,
        before_state: Optional[Dict[str, Any]] = None,
        after_state: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
        commit: bool = False,
    ) -> AuditLog:
        entry = AuditLog(
            admin_user_id=admin_user_id,
            action=(action or "").strip().upper()[:100],
            resource_type=(resource_type or "").strip().lower()[:64],
            resource_id=str(resource_id)[:128] if resource_id is not None else None,
            before_state=sanitize_audit_payload(before_state),
            after_state=sanitize_audit_payload(after_state),
            ip_address=str(ip_address)[:64] if ip_address else None,
            request_id=str(request_id)[:64] if request_id else None,
        )
        db.add(entry)
        if commit:
            db.commit()
            db.refresh(entry)
        return entry
