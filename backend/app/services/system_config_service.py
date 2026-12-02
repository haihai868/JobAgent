from dataclasses import dataclass
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import BadRequestError
from app.models.admin import SystemConfig
from app.models.user import User
from app.services.audit_service import AuditService

_VALID_LLM_PROVIDERS = {
    "gemini",
    "openai",
    "openrouter",
    "anthropic",
    "groq",
    "mistral",
    "9router",
    "mock",
}


@dataclass(frozen=True)
class ConfigSpec:
    key: str
    value_type: str  # string | int | float | bool
    description: str
    default_getter: Callable[[], Any]
    validator: Callable[[Any], Any]


def _validate_provider(val: Any) -> str:
    if not isinstance(val, str):
        raise BadRequestError("llm.provider phải là chuỗi hợp lệ.")
    cleaned = val.strip().lower()
    if cleaned not in _VALID_LLM_PROVIDERS:
        raise BadRequestError(
            f"llm.provider không hợp lệ '{val}'. Hỗ trợ: {', '.join(sorted(_VALID_LLM_PROVIDERS))}."
        )
    return cleaned


def _validate_str_max(max_len: int) -> Callable[[Any], str]:
    def _inner(val: Any) -> str:
        if not isinstance(val, str):
            raise BadRequestError("Giá trị cấu hình phải là chuỗi.")
        cleaned = val.strip()
        if len(cleaned) > max_len:
            raise BadRequestError(f"Độ dài chuỗi vượt quá giới hạn {max_len} ký tự.")
        return cleaned
    return _inner


def _validate_int_range(lo: int, hi: int) -> Callable[[Any], int]:
    def _inner(val: Any) -> int:
        if isinstance(val, bool) or not isinstance(val, int):
            raise BadRequestError(f"Giá trị cấu hình phải là số nguyên trong khoảng [{lo}, {hi}].")
        if val < lo or val > hi:
            raise BadRequestError(f"Giá trị cấu hình phải nằm trong khoảng [{lo}, {hi}].")
        return val
    return _inner


def _validate_float_range(lo: float, hi: float) -> Callable[[Any], float]:
    def _inner(val: Any) -> float:
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise BadRequestError(f"Giá trị cấu hình phải là số thực trong khoảng [{lo}, {hi}].")
        fval = float(val)
        if fval < lo or fval > hi:
            raise BadRequestError(f"Giá trị cấu hình phải nằm trong khoảng [{lo}, {hi}].")
        return fval
    return _inner


def _validate_bool(val: Any) -> bool:
    if not isinstance(val, bool):
        raise BadRequestError("Giá trị cấu hình phải là boolean (true/false).")
    return val


ALLOWED_SYSTEM_CONFIG_SPECS: Dict[str, ConfigSpec] = {
    "llm.provider": ConfigSpec(
        key="llm.provider",
        value_type="string",
        description="Nhà cung cấp LLM mặc định cho toàn hệ thống.",
        default_getter=lambda: settings.LLM_PROVIDER,
        validator=_validate_provider,
    ),
    "llm.model": ConfigSpec(
        key="llm.model",
        value_type="string",
        description="Tên model LLM ghi đè cho provider đang kích hoạt.",
        default_getter=lambda: settings.LLM_MODEL,
        validator=_validate_str_max(120),
    ),
    "llm.temperature": ConfigSpec(
        key="llm.temperature",
        value_type="float",
        description="Độ sáng tạo (temperature) mặc định của mô hình LLM (0.0 - 1.0).",
        default_getter=lambda: settings.LLM_TEMPERATURE,
        validator=_validate_float_range(0.0, 1.0),
    ),
    "llm.timeout_sec": ConfigSpec(
        key="llm.timeout_sec",
        value_type="int",
        description="Thời gian chờ tối đa (giây) cho mỗi lời gọi LLM (5 - 180).",
        default_getter=lambda: settings.LLM_TIMEOUT,
        validator=_validate_int_range(5, 180),
    ),
    "cv.max_upload_size_mb": ConfigSpec(
        key="cv.max_upload_size_mb",
        value_type="int",
        description="Dung lượng tối đa (MB) cho mỗi file CV tải lên (1 - 50).",
        default_getter=lambda: settings.MAX_UPLOAD_SIZE_MB,
        validator=_validate_int_range(1, 50),
    ),
    "agent.rate_limit_per_minute": ConfigSpec(
        key="agent.rate_limit_per_minute",
        value_type="int",
        description="Giới hạn số lượt gọi Chatbot AI mỗi phút trên mỗi tài khoản/IP (5 - 300).",
        default_getter=lambda: settings.RATE_LIMIT_CHAT_PER_MINUTE,
        validator=_validate_int_range(5, 300),
    ),
    "system.maintenance_mode": ConfigSpec(
        key="system.maintenance_mode",
        value_type="bool",
        description="Bật/tắt chế độ bảo trì hệ thống.",
        default_getter=lambda: False,
        validator=_validate_bool,
    ),
    "system.maintenance_message": ConfigSpec(
        key="system.maintenance_message",
        value_type="string",
        description="Thông điệp hiển thị cho người dùng khi hệ thống bảo trì.",
        default_getter=lambda: "",
        validator=_validate_str_max(500),
    ),
    "taxonomy.auto_learning_enabled": ConfigSpec(
        key="taxonomy.auto_learning_enabled",
        value_type="bool",
        description="Bật/tắt cơ chế tự học kỹ năng mới (AI_EXTRACTED) vào Open Taxonomy.",
        default_getter=lambda: True,
        validator=_validate_bool,
    ),
}


def mask_secret_value(raw_value: Optional[str]) -> Optional[str]:
    """Return a masked preview (e.g. '***...abcd') without exposing the secret."""
    if not raw_value:
        return None
    cleaned = str(raw_value).strip()
    if not cleaned:
        return None
    if len(cleaned) < 8:
        return "***"
    return f"***...{cleaned[-4:]}"


class SystemConfigService:
    """
    Hybrid DB + .env runtime configuration reader/writer with a 30s thread-safe TTL cache.
    Strictly whitelists non-secret keys and masks .env secrets for read-only inspection.
    """

    CACHE_TTL_SECONDS: float = 30.0
    _cache_lock = threading.Lock()
    _cache_entry: Optional[Tuple[int, float, Dict[str, Any]]] = None  # (bind_id, expires_at, values)

    @classmethod
    def invalidate_cache(cls) -> None:
        with cls._cache_lock:
            cls._cache_entry = None

    @classmethod
    def _load_db_overrides(cls, db: Session) -> Dict[str, Any]:
        bind_id = id(db.get_bind())
        now = time.monotonic()
        with cls._cache_lock:
            if (
                cls._cache_entry is not None
                and cls._cache_entry[0] == bind_id
                and cls._cache_entry[1] > now
            ):
                return dict(cls._cache_entry[2])

        rows = db.query(SystemConfig).all()
        overrides = {row.key: row.value_json for row in rows}
        with cls._cache_lock:
            cls._cache_entry = (bind_id, now + cls.CACHE_TTL_SECONDS, dict(overrides))
        return overrides

    @classmethod
    def get_value(cls, db: Session, key: str) -> Any:
        spec = ALLOWED_SYSTEM_CONFIG_SPECS.get(key)
        if spec is None:
            raise BadRequestError(f"Khóa cấu hình không được hỗ trợ: '{key}'.")
        overrides = cls._load_db_overrides(db)
        if key in overrides:
            return overrides[key]
        return spec.default_getter()

    @classmethod
    def get_all_effective(cls, db: Session) -> List[Dict[str, Any]]:
        overrides = cls._load_db_overrides(db)
        rows_by_key = {row.key: row for row in db.query(SystemConfig).all()}
        result: List[Dict[str, Any]] = []
        for key, spec in ALLOWED_SYSTEM_CONFIG_SPECS.items():
            row = rows_by_key.get(key)
            is_overridden = key in overrides
            result.append(
                {
                    "key": key,
                    "value": overrides[key] if is_overridden else spec.default_getter(),
                    "default_value": spec.default_getter(),
                    "value_type": spec.value_type,
                    "description": row.description if (row and row.description) else spec.description,
                    "source": "db_override" if is_overridden else "env_default",
                    "updated_by": str(row.updated_by) if (row and row.updated_by) else None,
                    "updated_at": row.updated_at.isoformat() if (row and row.updated_at) else None,
                }
            )
        return result

    @classmethod
    def set_config(
        cls,
        db: Session,
        *,
        key: str,
        value: Any,
        actor: User,
        ip_address: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> SystemConfig:
        spec = ALLOWED_SYSTEM_CONFIG_SPECS.get(key)
        if spec is None:
            raise BadRequestError(
                f"Khóa cấu hình '{key}' không nằm trong danh sách được phép chỉnh sửa."
            )

        validated = spec.validator(value)
        existing = db.query(SystemConfig).filter(SystemConfig.key == key).first()
        before_state = {
            "key": key,
            "value": existing.value_json if existing is not None else spec.default_getter(),
            "source": "db_override" if existing is not None else "env_default",
        }

        if existing is None:
            record = SystemConfig(
                key=key,
                value_json=validated,
                value_type=spec.value_type,
                description=spec.description,
                updated_by=actor.id,
            )
            db.add(record)
        else:
            existing.value_json = validated
            existing.value_type = spec.value_type
            existing.updated_by = actor.id
            record = existing

        AuditService.record(
            db,
            admin_user_id=actor.id,
            action="SYSTEM_CONFIG_UPDATE",
            resource_type="system_config",
            resource_id=key,
            before_state=before_state,
            after_state={"key": key, "value": validated, "source": "db_override"},
            ip_address=ip_address,
            request_id=request_id,
            commit=False,
        )
        db.commit()
        db.refresh(record)
        cls.invalidate_cache()
        return record

    @staticmethod
    def get_masked_service_statuses() -> List[Dict[str, Any]]:
        """Read-only status of .env API keys and endpoints with raw secrets strictly masked."""
        secret_items = [
            ("GEMINI_API_KEY", settings.GEMINI_API_KEY, True),
            ("OPENAI_API_KEY", settings.OPENAI_API_KEY, True),
            ("OPENROUTER_API_KEY", settings.OPENROUTER_API_KEY, True),
            ("ANTHROPIC_API_KEY", settings.ANTHROPIC_API_KEY, True),
            ("GROQ_API_KEY", settings.GROQ_API_KEY, True),
            ("MISTRAL_API_KEY", settings.MISTRAL_API_KEY, True),
            ("NINEROUTER_API_KEY", settings.NINEROUTER_API_KEY, True),
            ("NINEROUTER_BASE_URL", settings.NINEROUTER_BASE_URL, False),
            ("TAVILY_API_KEY", settings.TAVILY_API_KEY, True),
            ("LIGHTCAST_CLIENT_ID", settings.LIGHTCAST_CLIENT_ID, True),
            ("LIGHTCAST_CLIENT_SECRET", settings.LIGHTCAST_CLIENT_SECRET, True),
        ]
        statuses: List[Dict[str, Any]] = []
        for name, raw_val, is_secret in secret_items:
            cleaned = (raw_val or "").strip()
            statuses.append(
                {
                    "name": name,
                    "is_configured": bool(cleaned),
                    "preview": mask_secret_value(cleaned) if is_secret else (cleaned or None),
                }
            )
        return statuses
