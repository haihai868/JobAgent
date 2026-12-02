from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError
from app.models.user import User, UserRole

_VALID_ROLES = {UserRole.USER.value, UserRole.ADMIN.value}


class AntiLockoutGuard:
    """Enforces non-negotiable admin safety invariants against self-lockout and zero-admin state."""

    @staticmethod
    def count_active_admins(db: Session) -> int:
        return (
            db.query(User)
            .filter(User.role == UserRole.ADMIN.value, User.is_active.is_(True))
            .count()
        )

    @classmethod
    def assert_can_change_user_status(
        cls,
        db: Session,
        actor: User,
        target: User,
        new_is_active: bool,
    ) -> None:
        if actor.id == target.id and not new_is_active:
            raise BadRequestError("Bạn không thể tự khóa tài khoản quản trị của chính mình.")

        target_role = (target.role or UserRole.USER.value).strip().upper()
        if target_role == UserRole.ADMIN.value and target.is_active and not new_is_active:
            if cls.count_active_admins(db) <= 1:
                raise ConflictError(
                    "Hệ thống bắt buộc phải duy trì tối thiểu 01 tài khoản quản trị đang hoạt động."
                )

    @classmethod
    def assert_can_change_user_role(
        cls,
        db: Session,
        actor: User,
        target: User,
        new_role: str,
    ) -> str:
        normalized = (new_role or "").strip().upper()
        if normalized not in _VALID_ROLES:
            raise BadRequestError(
                f"Vai trò không hợp lệ '{new_role}'. Chỉ chấp nhận: USER hoặc ADMIN."
            )

        if actor.id == target.id and normalized != UserRole.ADMIN.value:
            raise BadRequestError("Bạn không thể tự hạ quyền quản trị của chính mình.")

        target_role = (target.role or UserRole.USER.value).strip().upper()
        if (
            target_role == UserRole.ADMIN.value
            and target.is_active
            and normalized != UserRole.ADMIN.value
        ):
            if cls.count_active_admins(db) <= 1:
                raise ConflictError(
                    "Không thể hạ quyền quản trị viên hoạt động cuối cùng của hệ thống."
                )

        return normalized
