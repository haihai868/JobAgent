import re
import uuid
import unicodedata
from dataclasses import dataclass, field
from typing import Any, List, Literal, Optional, Tuple
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.job import Job, JobStatus
from app.models.saved_job import SavedJob
from app.services.job_service import JobService


class JobPickerOption(BaseModel):
    """Compact 1-indexed job option exposed to UI cards and slash popovers."""
    ordinal: int
    id: str
    title: str
    company: str
    location: Optional[str] = None
    is_remote: bool = False
    employment_type: Optional[str] = None
    salary_range: Optional[str] = None
    required_skills: List[str] = Field(default_factory=list)
    is_saved: bool = False


class JobPickerPayload(BaseModel):
    """Interactive picker payload when a slash command needs user job selection."""
    command: Literal["/match", "/gap", "/compare"]
    picker_source: Literal["search_ctx", "saved", "random"]
    message: str
    multi_select: bool = False
    min_select: int = 1
    max_select: int = 5
    items: List[JobPickerOption] = Field(default_factory=list)


@dataclass
class SmartResolutionResult:
    """Structured output returned by SmartJobResolver for slash commands."""
    status: Literal["resolved", "picker_required", "insufficient_compare", "empty_db"]
    resolved_jobs: List[Job] = field(default_factory=list)
    updated_search_ctx: Optional[dict[str, Any]] = None
    picker_payload: Optional[JobPickerPayload] = None
    message: str = ""


class SmartJobResolver:
    """
    Strictly resolves job references for /match, /gap, and /compare using only
    Chatbot AI's session search_ctx, with 2-tier fallback when search_ctx is empty:
      1. Most recently saved jobs (SavedJob.created_at DESC, max 5)
      2. Random jobs in DB (ORDER BY RANDOM(), max 5; also used for Guest mode)
    """

    DEFAULT_LIMIT = 5
    SUPPORTED_COMMANDS = {"/match", "/gap", "/compare"}

    @staticmethod
    def normalize_vn_text(text: str) -> str:
        """Lowercase and strip Vietnamese diacritics (including d/đ) for matching."""
        if not text:
            return ""
        replaced = text.replace("đ", "d").replace("Đ", "D")
        decomposed = unicodedata.normalize("NFD", replaced)
        without_marks = "".join(
            ch for ch in decomposed if unicodedata.category(ch) != "Mn"
        )
        return " ".join(without_marks.lower().split())

    @staticmethod
    def parse_slash_command(query: str) -> Optional[Tuple[str, str]]:
        """Extract normalized slash command and trailing args if query starts with '/'."""
        stripped = (query or "").strip()
        if not stripped.startswith("/"):
            return None
        parts = stripped.split(maxsplit=1)
        cmd = parts[0].lower()
        args = parts[1].strip() if len(parts) > 1 else ""
        return cmd, args

    @classmethod
    def to_picker_options(
        cls,
        db: Session,
        jobs: List[Job],
        user_id: Optional[uuid.UUID] = None,
    ) -> List[JobPickerOption]:
        """Serialize ordered Job models into 1-indexed JobPickerOption objects."""
        if not jobs:
            return []

        saved_ids: set[uuid.UUID] = set()
        if user_id is not None:
            job_ids = [j.id for j in jobs]
            saved_rows = (
                db.query(SavedJob.job_id)
                .filter(SavedJob.user_id == user_id, SavedJob.job_id.in_(job_ids))
                .all()
            )
            saved_ids = {row[0] for row in saved_rows}

        return [
            JobPickerOption(
                ordinal=idx,
                id=str(job.id),
                title=job.title,
                company=job.company,
                location=job.location,
                is_remote=bool(job.is_remote),
                employment_type=job.employment_type,
                salary_range=job.salary_range,
                required_skills=list(job.required_skills or [])[:3],
                is_saved=(job.id in saved_ids),
            )
            for idx, job in enumerate(jobs, 1)
        ]

    @classmethod
    def build_search_ctx_from_jobs(
        cls,
        jobs: List[Job],
        source: Literal["user", "cv", "saved", "random"],
        criteria: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Build canonical SearchContext dict preserving 1-indexed ordering."""
        items = [
            {
                "id": str(job.id),
                "title": job.title,
                "company": job.company,
                "location": job.location,
                "is_remote": bool(job.is_remote),
                "employment_type": job.employment_type,
                "salary_range": job.salary_range,
                "required_skills": list(job.required_skills or [])[:5],
            }
            for job in jobs
        ]
        return {
            "criteria": dict(criteria or {}),
            "result_job_ids": [str(job.id) for job in jobs],
            "source": source,
            "items": items,
        }

    @classmethod
    def load_jobs_in_ctx(
        cls,
        db: Session,
        search_ctx: Optional[dict[str, Any]],
    ) -> List[Job]:
        """Fetch Job ORM records for result_job_ids in search_ctx preserving exact order."""
        if not search_ctx:
            return []
        raw_ids = search_ctx.get("result_job_ids") or []
        if not raw_ids:
            return []

        ordered_uuids: List[uuid.UUID] = []
        for raw_id in raw_ids:
            try:
                parsed = uuid.UUID(str(raw_id))
                if parsed not in ordered_uuids:
                    ordered_uuids.append(parsed)
            except (ValueError, TypeError):
                continue

        if not ordered_uuids:
            return []

        rows = db.query(Job).filter(Job.id.in_(ordered_uuids)).all()
        by_id = {row.id: row for row in rows}
        return [by_id[jid] for jid in ordered_uuids if jid in by_id]

    @classmethod
    def fetch_fallback_jobs(
        cls,
        db: Session,
        user_id: Optional[uuid.UUID] = None,
        limit: int = DEFAULT_LIMIT,
    ) -> Tuple[List[Job], Literal["saved", "random"]]:
        """
        Fetch up to `limit` fallback jobs:
          1. Authenticated user's most recently saved jobs (SavedJob.created_at DESC)
          2. Otherwise (empty saved list or Guest), random jobs from DB
        """
        if user_id is not None:
            saved_jobs = (
                db.query(Job)
                .join(SavedJob, SavedJob.job_id == Job.id)
                .filter(SavedJob.user_id == user_id)
                .order_by(SavedJob.created_at.desc())
                .limit(limit)
                .all()
            )
            if saved_jobs:
                return saved_jobs, "saved"

        JobService._seed_initial_jobs_if_empty(db)
        random_jobs = (
            db.query(Job)
            .filter(Job.status == JobStatus.ACTIVE.value)
            .order_by(func.random())
            .limit(limit)
            .all()
        )
        return random_jobs, "random"

    @classmethod
    def _match_single_token(cls, token: str, ctx_jobs: List[Job]) -> List[Job]:
        """Match a single user reference (#1, title/company, or UUID) strictly within ctx_jobs."""
        clean = (token or "").strip()
        if not clean or not ctx_jobs:
            return []

        # Strip optional helper prefixes like "job 1", "vị trí #2"
        stripped_prefix = re.sub(
            r"^(?:job|vị\s*trí|vi\s*tri)\s+", "", clean, flags=re.IGNORECASE
        ).strip()

        norm_clean = cls.normalize_vn_text(stripped_prefix)
        if norm_clean in {"dau tien", "first", "moi nhat"}:
            return [ctx_jobs[0]]

        idx_match = re.fullmatch(r"#?(\d+)", stripped_prefix)
        if idx_match:
            idx = int(idx_match.group(1))
            if 1 <= idx <= len(ctx_jobs):
                return [ctx_jobs[idx - 1]]
            return []

        # Strip leading '@' if user kept mention syntax like '@MoMo'
        target_str = stripped_prefix.lstrip("@").strip()
        if not target_str:
            return []

        # Exact UUID match strictly inside ctx_jobs
        try:
            parsed_uuid = uuid.UUID(target_str)
            for job in ctx_jobs:
                if job.id == parsed_uuid:
                    return [job]
            return []
        except (ValueError, TypeError):
            pass

        norm_query = cls.normalize_vn_text(target_str)
        query_words = [w for w in norm_query.split() if len(w) >= 2]

        scored: List[Tuple[int, Job]] = []
        for job in ctx_jobs:
            norm_title = cls.normalize_vn_text(job.title or "")
            norm_company = cls.normalize_vn_text(job.company or "")
            norm_loc = cls.normalize_vn_text(job.location or "")
            combined = f"{norm_title} {norm_company} {norm_loc}"

            score = 0
            if norm_query == norm_company or norm_query == norm_title:
                score = 100
            elif norm_query in norm_company or norm_query in norm_title:
                score = 80
            elif query_words and all(w in combined for w in query_words):
                score = 60

            if score > 0:
                scored.append((score, job))

        if not scored:
            return []

        top_score = max(s for s, _ in scored)
        return [job for s, job in scored if s == top_score]

    @classmethod
    def _split_compare_tokens(cls, raw_args: str) -> List[str]:
        """Split compare arguments supporting comma/semicolon, 'và'/'vs', or spaces for numbers."""
        text = (raw_args or "").strip()
        if not text:
            return []

        if "," in text or ";" in text:
            return [t.strip() for t in re.split(r"[,;]+", text) if t.strip()]

        # Support natural separators like "1 và 2", "MoMo vs FPT"
        if re.search(r"\s+(?:và|va|vs|and)\s+", text, flags=re.IGNORECASE):
            return [
                t.strip()
                for t in re.split(r"\s+(?:và|va|vs|and)\s+", text, flags=re.IGNORECASE)
                if t.strip()
            ]

        # Space-separated ordinals like "/compare 1 2 3" or "#1 #2"
        parts = text.split()
        if len(parts) >= 2 and all(re.fullmatch(r"#?\d+", p) for p in parts):
            return parts

        return [text]

    @classmethod
    def resolve_jobs_for_command(
        cls,
        db: Session,
        user_id: Optional[uuid.UUID],
        command: Literal["/match", "/gap", "/compare"],
        raw_args: str,
        current_search_ctx: Optional[dict[str, Any]],
    ) -> SmartResolutionResult:
        """
        Resolve target Job(s) for /match, /gap, or /compare strictly inside `current_search_ctx`.
        When `current_search_ctx` is empty, fetches Saved Jobs -> Random Jobs (max 5),
        seeds `updated_search_ctx`, and returns a picker payload for 1-click / follow-up selection.
        """
        ctx_jobs = cls.load_jobs_in_ctx(db, current_search_ctx)

        # Branch 1: search_ctx is empty -> 2-tier fallback (Saved -> Random) & auto-seed search_ctx
        if not ctx_jobs:
            fb_jobs, fb_source = cls.fetch_fallback_jobs(db, user_id=user_id, limit=cls.DEFAULT_LIMIT)
            if not fb_jobs:
                msg = (
                    "Bối cảnh tìm kiếm hiện đang trống và hệ thống chưa có dữ liệu việc làm nào. "
                    "Bạn hãy thử tìm kiếm việc làm mới trên Web bằng lệnh `/websearch <từ khóa>`."
                )
                return SmartResolutionResult(status="empty_db", message=msg)

            seeded_ctx = cls.build_search_ctx_from_jobs(
                fb_jobs,
                source=fb_source,
                criteria={"fallback_source": fb_source},
            )
            options = cls.to_picker_options(db, fb_jobs, user_id=user_id)

            if fb_source == "saved":
                intro = (
                    f"Bối cảnh tìm kiếm hiện đang trống. Dưới đây là {len(fb_jobs)} việc làm bạn đã lưu gần nhất "
                    "(đã tự động nạp vào ngữ cảnh `#1..#" + f"{len(fb_jobs)}` — hãy bấm chọn bên dưới hoặc gõ lại lệnh kèm số thứ tự):"
                )
            else:
                intro = (
                    "Bối cảnh tìm kiếm hiện đang trống"
                    + (" và bạn chưa có việc làm đã lưu nào. " if user_id else " (chế độ khách). ")
                    + f"Dưới đây là {len(fb_jobs)} việc làm gợi ý ngẫu nhiên từ hệ thống "
                    + f"(đã nạp sẵn `#1..#{len(fb_jobs)}` — hãy bấm chọn bên dưới hoặc gõ lại lệnh kèm số thứ tự):"
                )

            if command == "/compare" and len(fb_jobs) < 2:
                return SmartResolutionResult(
                    status="insufficient_compare",
                    updated_search_ctx=seeded_ctx,
                    message=(
                        f"Hiện hệ thống mới có 1 công việc khả dụng ([#1] {fb_jobs[0].title} — {fb_jobs[0].company}). "
                        "Cần tối thiểu 2 công việc để so sánh — bạn hãy dùng `/websearch <từ khóa>` để nạp thêm."
                    ),
                )

            picker = JobPickerPayload(
                command=command,
                picker_source=fb_source,
                message=intro,
                multi_select=(command == "/compare"),
                min_select=2 if command == "/compare" else 1,
                max_select=min(5, len(fb_jobs)),
                items=options,
            )
            return SmartResolutionResult(
                status="picker_required",
                updated_search_ctx=seeded_ctx,
                picker_payload=picker,
                message=intro,
            )

        # Branch 2: search_ctx has jobs -> strictly stay within ctx_jobs
        options = cls.to_picker_options(db, ctx_jobs, user_id=user_id)
        cleaned_args = (raw_args or "").strip()

        if command in {"/match", "/gap"}:
            if not cleaned_args:
                if len(ctx_jobs) == 1:
                    return SmartResolutionResult(
                        status="resolved",
                        resolved_jobs=[ctx_jobs[0]],
                        updated_search_ctx=current_search_ctx,
                    )
                msg = (
                    f"Vui lòng chọn 1 công việc từ danh sách {len(ctx_jobs)} việc làm "
                    f"trong bối cảnh hiện tại để chạy `{command}`:"
                )
                return SmartResolutionResult(
                    status="picker_required",
                    updated_search_ctx=current_search_ctx,
                    picker_payload=JobPickerPayload(
                        command=command,
                        picker_source="search_ctx",
                        message=msg,
                        multi_select=False,
                        min_select=1,
                        max_select=len(ctx_jobs),
                        items=options,
                    ),
                    message=msg,
                )

            matches = cls._match_single_token(cleaned_args, ctx_jobs)
            if len(matches) == 1:
                return SmartResolutionResult(
                    status="resolved",
                    resolved_jobs=matches,
                    updated_search_ctx=current_search_ctx,
                )

            if len(matches) > 1:
                msg = (
                    f"Có {len(matches)} công việc cùng khớp với `{cleaned_args}` trong bối cảnh hiện tại. "
                    "Vui lòng chọn chính xác công việc bên dưới:"
                )
            else:
                msg = (
                    f"Không tìm thấy công việc `{cleaned_args}` trong danh sách {len(ctx_jobs)} việc làm "
                    "của phiên chat hiện tại (chỉ tra cứu trong bối cảnh tìm kiếm hiện tại). "
                    "Vui lòng chọn một công việc bên dưới hoặc chạy `/search` mới:"
                )

            return SmartResolutionResult(
                status="picker_required",
                updated_search_ctx=current_search_ctx,
                picker_payload=JobPickerPayload(
                    command=command,
                    picker_source="search_ctx",
                    message=msg,
                    multi_select=False,
                    min_select=1,
                    max_select=len(ctx_jobs),
                    items=options,
                ),
                message=msg,
            )

        # Branch 3: /compare strictly within ctx_jobs (requires >= 2 distinct jobs)
        if len(ctx_jobs) < 2:
            only_job = ctx_jobs[0]
            msg = (
                f"Hiện bối cảnh tìm kiếm chỉ có 1 công việc (`[#1] {only_job.title}` — {only_job.company}). "
                "Lệnh `/compare` cần tối thiểu 2 công việc để so sánh đa chiều — bạn hãy dùng `/search <từ khóa>` "
                "hoặc `/websearch <từ khóa>` để tìm thêm công việc."
            )
            return SmartResolutionResult(
                status="insufficient_compare",
                updated_search_ctx=current_search_ctx,
                message=msg,
            )

        if not cleaned_args:
            return SmartResolutionResult(
                status="resolved",
                resolved_jobs=ctx_jobs[:5],
                updated_search_ctx=current_search_ctx,
            )

        tokens = cls._split_compare_tokens(cleaned_args)
        selected: List[Job] = []
        failed_tokens: List[str] = []

        for tok in tokens:
            tok_matches = cls._match_single_token(tok, ctx_jobs)
            if len(tok_matches) == 1:
                job = tok_matches[0]
                if all(existing.id != job.id for existing in selected):
                    selected.append(job)
            else:
                failed_tokens.append(tok)

        if failed_tokens or len(selected) < 2:
            if failed_tokens:
                joined = ", ".join(f"`{t}`" for t in failed_tokens)
                msg = (
                    f"Không xác định chính xác tham chiếu {joined} trong {len(ctx_jobs)} công việc của bối cảnh hiện tại. "
                    "Vui lòng chọn từ 2 đến 5 công việc bên dưới để so sánh:"
                )
            else:
                msg = (
                    "Lệnh `/compare` cần ít nhất 2 công việc khác nhau. "
                    "Vui lòng chọn từ danh sách bên dưới:"
                )
            return SmartResolutionResult(
                status="picker_required",
                updated_search_ctx=current_search_ctx,
                picker_payload=JobPickerPayload(
                    command="/compare",
                    picker_source="search_ctx",
                    message=msg,
                    multi_select=True,
                    min_select=2,
                    max_select=min(5, len(ctx_jobs)),
                    items=options,
                ),
                message=msg,
            )

        return SmartResolutionResult(
            status="resolved",
            resolved_jobs=selected[:5],
            updated_search_ctx=current_search_ctx,
        )
