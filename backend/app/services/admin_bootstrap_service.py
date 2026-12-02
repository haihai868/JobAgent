import logging
from typing import Optional, Tuple
from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import BadRequestError
from app.core.security import get_password_hash
from app.models.profile import CandidateProfile
from app.models.user import User, UserRole
from app.services.audit_service import AuditService

logger = logging.getLogger(__name__)
_EMAIL_ADAPTER = TypeAdapter(EmailStr)


def _validate_bootstrap_password(password: str) -> str:
    if len(password) < 6:
        raise BadRequestError("Mật khẩu quản trị viên phải có ít nhất 6 ký tự.")
    if len(password.encode("utf-8")) > 72:
        raise BadRequestError("Mật khẩu không được vượt quá 72 bytes UTF-8.")
    return password


def bootstrap_admin_account(
    db: Session,
    *,
    email: str,
    password: Optional[str] = None,
    full_name: Optional[str] = None,
    promote_existing: bool = True,
    source: str = "cli",
) -> Tuple[User, str]:
    """
    Idempotently create or promote an ADMIN account and record an audit entry.

    Returns (user, status) where status is one of: 'created', 'promoted', 'unchanged'.
    """
    normalized_email = (email or "").strip().lower()
    try:
        _EMAIL_ADAPTER.validate_python(normalized_email)
    except ValidationError:
        raise BadRequestError(
            f"Email quản trị viên '{email}' không hợp lệ (tránh tên miền dành riêng như .local; nên dùng .com / .dev / .vn)."
        )

    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing is not None:
        current_role = (existing.role or UserRole.USER.value).strip().upper()
        if current_role == UserRole.ADMIN.value and existing.is_active:
            return existing, "unchanged"
        if not promote_existing:
            raise BadRequestError(
                f"Tài khoản '{normalized_email}' đã tồn tại và không bật chế độ --promote."
            )

        before_state = {"email": existing.email, "role": current_role, "is_active": existing.is_active}
        existing.role = UserRole.ADMIN.value
        existing.is_active = True
        AuditService.record(
            db,
            admin_user_id=None,
            action="ADMIN_BOOTSTRAP_PROMOTE",
            resource_type="user",
            resource_id=str(existing.id),
            before_state=before_state,
            after_state={"email": existing.email, "role": UserRole.ADMIN.value, "is_active": True},
            ip_address=source,
            commit=False,
        )
        db.commit()
        db.refresh(existing)
        return existing, "promoted"

    if not password:
        raise BadRequestError(
            f"Không tìm thấy tài khoản '{normalized_email}'. Cần cung cấp --password để tạo mới quản trị viên."
        )
    _validate_bootstrap_password(password)

    new_admin = User(
        email=normalized_email,
        password_hash=get_password_hash(password),
        full_name=(full_name or settings.INITIAL_ADMIN_FULL_NAME or "System Administrator").strip()[:255],
        role=UserRole.ADMIN.value,
        is_active=True,
    )
    db.add(new_admin)
    db.flush()

    # Preserve 1-1 User -> CandidateProfile invariant
    db.add(
        CandidateProfile(
            user_id=new_admin.id,
            summary="",
            target_roles=[],
            educations=[],
            skills=[],
            experiences=[],
            projects=[],
            certifications=[],
            languages=[],
        )
    )
    AuditService.record(
        db,
        admin_user_id=None,
        action="ADMIN_BOOTSTRAP_CREATE",
        resource_type="user",
        resource_id=str(new_admin.id),
        before_state=None,
        after_state={"email": new_admin.email, "role": UserRole.ADMIN.value, "is_active": True},
        ip_address=source,
        commit=False,
    )
    db.commit()
    db.refresh(new_admin)
    return new_admin, "created"


def bootstrap_initial_admin_from_env(db: Session) -> Optional[Tuple[User, str]]:
    """Run optional startup admin bootstrap when INITIAL_ADMIN_EMAIL & INITIAL_ADMIN_PASSWORD are set."""
    email = (settings.INITIAL_ADMIN_EMAIL or "").strip()
    password = settings.INITIAL_ADMIN_PASSWORD or ""
    if not email or not password:
        return None

    user, status = bootstrap_admin_account(
        db,
        email=email,
        password=password,
        full_name=settings.INITIAL_ADMIN_FULL_NAME,
        promote_existing=True,
        source="startup_bootstrap",
    )
    logger.info("admin_startup_bootstrap status=%s email=%s", status, user.email)
    return user, status
