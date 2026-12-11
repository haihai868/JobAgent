import contextlib
import logging
import math
import os
import threading
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, Iterator, List, Literal, Optional, Tuple

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.runnables.config import var_child_runnable_config
from sqlalchemy import asc, desc, func, or_
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.core.exceptions import ForbiddenError, NotFoundError, UnauthorizedError
from app.models.ai_log import AIAgentLog, AIErrorType, AIExecutionStatus
from app.models.user import User
from app.schemas.admin import AdminAITelemetrySummary
from app.schemas.admin_ai import (
    AdminAIDailyTrendPoint,
    AdminAIErrorBreakdownItem,
    AdminAIFeedbackAnalytics,
    AdminAIHITLAnalytics,
    AdminAIHITLToolStat,
    AdminAILogItem,
    AdminAILogListResponse,
    AdminAIMetricsResponse,
    AdminAIMetricsSummary,
    AdminAIProviderStat,
    AdminAIRouteStat,
    AgentFeedbackResponse,
    AIToolCallMetric,
)
from app.services.audit_service import sanitize_audit_payload

logger = logging.getLogger(__name__)


def _to_utc_date_key(dt: datetime) -> str:
    if dt.tzinfo is None:
        return dt.strftime("%Y-%m-%d")
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d")


def compute_percentile(values: List[int], percentile: float) -> float:
    """Compute deterministic percentile (0..100) identically across SQLite and PostgreSQL."""
    if not values:
        return 0.0
    ordered = sorted(int(v) for v in values)
    if len(ordered) == 1:
        return float(ordered[0])
    rank = (percentile / 100.0) * (len(ordered) - 1)
    low = int(math.floor(rank))
    high = int(math.ceil(rank))
    if low == high:
        return float(ordered[low])
    weight = rank - low
    return round(ordered[low] * (1.0 - weight) + ordered[high] * weight, 1)


def classify_ai_exception(exc: BaseException, *, is_hitl: bool = False) -> Tuple[str, str]:
    """Classify runtime LLM/LangGraph/HITL exception into normalized AIErrorType + safe message."""
    raw_msg = str(exc).strip() or exc.__class__.__name__
    lowered = f"{exc.__class__.__name__} {raw_msg}".lower()

    if "429" in lowered or "rate limit" in lowered or "quota" in lowered or "resource_exhausted" in lowered:
        err_type = AIErrorType.RATE_LIMIT_429.value
    elif "timeout" in lowered or "timed out" in lowered or "deadline" in lowered:
        err_type = AIErrorType.LLM_TIMEOUT.value
    elif "validationerror" in lowered or "jsondecodeerror" in lowered or "structured output" in lowered or "outputparser" in lowered:
        err_type = AIErrorType.INVALID_STRUCTURED_OUTPUT.value
    elif is_hitl:
        err_type = AIErrorType.HITL_VALIDATION_ERROR.value
    elif "tool" in lowered:
        err_type = AIErrorType.TOOL_ERROR.value
    else:
        err_type = AIErrorType.GRAPH_ERROR.value

    return err_type, raw_msg[:1000]


def _extract_tokens_from_mapping(data: Any) -> Tuple[int, int, int]:
    """Extract (input_tokens, output_tokens, total_tokens) from any provider usage dict/object."""
    if data is None:
        return 0, 0, 0

    def _get(key: str) -> Optional[int]:
        val = data.get(key) if isinstance(data, dict) else getattr(data, key, None)
        if val is None or isinstance(val, bool):
            return None
        try:
            return max(0, int(val))
        except (TypeError, ValueError):
            return None

    inp = (
        _get("input_tokens")
        if _get("input_tokens") is not None
        else (_get("prompt_tokens") if _get("prompt_tokens") is not None else _get("prompt_token_count"))
    )
    out = (
        _get("output_tokens")
        if _get("output_tokens") is not None
        else (
            _get("completion_tokens")
            if _get("completion_tokens") is not None
            else _get("candidates_token_count")
        )
    )
    tot = _get("total_tokens") if _get("total_tokens") is not None else _get("total_token_count")

    inp_i = inp or 0
    out_i = out or 0
    tot_i = tot if tot is not None else (inp_i + out_i)
    if tot_i == 0 and (inp_i > 0 or out_i > 0):
        tot_i = inp_i + out_i
    return inp_i, out_i, tot_i


def _extract_model_from_metadata(meta: Any) -> Optional[str]:
    if not isinstance(meta, dict):
        return None
    for key in ("model_name", "model", "model_id"):
        val = meta.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()[:128]
    return None


def _build_optional_langsmith_url(run_id: Optional[str]) -> Optional[str]:
    tracing_enabled = (
        os.getenv("LANGCHAIN_TRACING_V2", "").strip().lower() == "true"
        or os.getenv("LANGSMITH_TRACING", "").strip().lower() == "true"
    )
    if not tracing_enabled or not run_id:
        return None
    base = (os.getenv("LANGSMITH_WEB_URL") or "https://smith.langchain.com").rstrip("/")
    return f"{base}/r/{run_id}"


class AITelemetryCallback(BaseCallbackHandler):
    """
    Thread-safe LangChain callback handler collecting accurate token counts, model name,
    per-tool latency/status, and LLM errors with run_id deduplication.
    """

    def __init__(self) -> None:
        super().__init__()
        self._lock = threading.Lock()
        self._seen_llm_runs: set[str] = set()
        self._seen_tool_end_runs: set[str] = set()
        self._tool_starts: Dict[str, Tuple[str, float]] = {}

        self.llm_call_count: int = 0
        self.input_tokens: int = 0
        self.output_tokens: int = 0
        self.total_tokens: int = 0
        self.detected_model: Optional[str] = None
        self.tool_calls: List[Dict[str, Any]] = []
        self.last_error: Optional[BaseException] = None
        self.root_run_id: Optional[str] = None

    def _record_usage(self, inp: int, out: int, tot: int) -> None:
        self.input_tokens += inp
        self.output_tokens += out
        self.total_tokens += tot

    def on_chain_start(
        self,
        serialized: Dict[str, Any],
        inputs: Dict[str, Any],
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        **kwargs: Any,
    ) -> None:
        if parent_run_id is None:
            with self._lock:
                if self.root_run_id is None:
                    self.root_run_id = str(run_id)

    def on_llm_end(
        self,
        response: Any,
        *,
        run_id: uuid.UUID,
        **kwargs: Any,
    ) -> None:
        rid = str(run_id)
        with self._lock:
            if rid in self._seen_llm_runs:
                return
            self._seen_llm_runs.add(rid)
            self.llm_call_count += 1

            gen_tokens_found = False
            generations = getattr(response, "generations", None) or []
            for gen_group in generations:
                for gen in gen_group or []:
                    msg = getattr(gen, "message", None)
                    if msg is None:
                        continue
                    usage = getattr(msg, "usage_metadata", None)
                    inp, out, tot = _extract_tokens_from_mapping(usage)
                    resp_meta = getattr(msg, "response_metadata", None)
                    if self.detected_model is None:
                        self.detected_model = _extract_model_from_metadata(resp_meta)
                    if tot == 0 and isinstance(resp_meta, dict):
                        for key in ("token_usage", "usage", "usage_metadata"):
                            if resp_meta.get(key):
                                inp, out, tot = _extract_tokens_from_mapping(resp_meta.get(key))
                                if tot > 0:
                                    break
                    if tot > 0 or inp > 0 or out > 0:
                        self._record_usage(inp, out, tot)
                        gen_tokens_found = True

            llm_output = getattr(response, "llm_output", None)
            if isinstance(llm_output, dict):
                if self.detected_model is None:
                    self.detected_model = _extract_model_from_metadata(llm_output)
                if not gen_tokens_found:
                    for key in ("token_usage", "usage", "usage_metadata"):
                        if llm_output.get(key):
                            inp, out, tot = _extract_tokens_from_mapping(llm_output.get(key))
                            if tot > 0 or inp > 0 or out > 0:
                                self._record_usage(inp, out, tot)
                                break

    def on_llm_error(
        self,
        error: BaseException,
        *,
        run_id: uuid.UUID,
        **kwargs: Any,
    ) -> None:
        with self._lock:
            self.last_error = error

    def on_tool_start(
        self,
        serialized: Dict[str, Any],
        input_str: str,
        *,
        run_id: uuid.UUID,
        **kwargs: Any,
    ) -> None:
        rid = str(run_id)
        tool_name = str((serialized or {}).get("name") or kwargs.get("name") or "unknown_tool")[:64]
        with self._lock:
            if rid not in self._tool_starts:
                self._tool_starts[rid] = (tool_name, time.perf_counter())

    def on_tool_end(
        self,
        output: Any,
        *,
        run_id: uuid.UUID,
        **kwargs: Any,
    ) -> None:
        rid = str(run_id)
        with self._lock:
            if rid in self._seen_tool_end_runs:
                return
            self._seen_tool_end_runs.add(rid)
            tool_name, started = self._tool_starts.pop(rid, ("unknown_tool", time.perf_counter()))
            dur_ms = max(1, int((time.perf_counter() - started) * 1000))
            status_val = "error" if (isinstance(output, dict) and "error" in output) else "ok"
            self.tool_calls.append({"name": tool_name, "status": status_val, "duration_ms": dur_ms})

    def on_tool_error(
        self,
        error: BaseException,
        *,
        run_id: uuid.UUID,
        **kwargs: Any,
    ) -> None:
        rid = str(run_id)
        with self._lock:
            if rid in self._seen_tool_end_runs:
                return
            self._seen_tool_end_runs.add(rid)
            tool_name, started = self._tool_starts.pop(rid, ("unknown_tool", time.perf_counter()))
            dur_ms = max(1, int((time.perf_counter() - started) * 1000))
            self.tool_calls.append({"name": tool_name, "status": "error", "duration_ms": dur_ms})
            if self.last_error is None:
                self.last_error = error

    def ingest_graph_result_if_needed(self, result: Any, prev_msg_count: int = 0) -> None:
        """
        Fallback extractor for mocked/stubbed graphs that return AIMessage/ToolMessage objects
        without triggering live LangChain callbacks. Runs only when live callbacks captured 0 LLM calls.
        """
        if not isinstance(result, dict):
            return
        msgs = result.get("messages") or []
        new_msgs = msgs[prev_msg_count:] if prev_msg_count < len(msgs) else []
        if not new_msgs:
            return

        with self._lock:
            should_extract_tokens = self.llm_call_count == 0
            should_extract_tools = len(self.tool_calls) == 0

            for msg in new_msgs:
                if should_extract_tokens and isinstance(msg, AIMessage):
                    usage = getattr(msg, "usage_metadata", None)
                    inp, out, tot = _extract_tokens_from_mapping(usage)
                    resp_meta = getattr(msg, "response_metadata", None)
                    if self.detected_model is None:
                        self.detected_model = _extract_model_from_metadata(resp_meta)
                    if tot == 0 and isinstance(resp_meta, dict):
                        for key in ("token_usage", "usage", "usage_metadata"):
                            if resp_meta.get(key):
                                inp, out, tot = _extract_tokens_from_mapping(resp_meta.get(key))
                                if tot > 0:
                                    break
                    if tot > 0 or inp > 0 or out > 0:
                        self.llm_call_count += 1
                        self._record_usage(inp, out, tot)
                elif should_extract_tools and isinstance(msg, ToolMessage):
                    t_name = str(getattr(msg, "name", None) or "tool")[:64]
                    t_status = "error" if getattr(msg, "status", None) == "error" else "ok"
                    self.tool_calls.append({"name": t_name, "status": t_status, "duration_ms": 1})

    def snapshot_tokens(self) -> Tuple[Optional[int], Optional[int], Optional[int]]:
        with self._lock:
            if self.llm_call_count == 0 and self.total_tokens == 0 and self.input_tokens == 0 and self.output_tokens == 0:
                return None, None, None
            return self.input_tokens, self.output_tokens, self.total_tokens


@contextlib.contextmanager
def telemetry_callback_context(cb: AITelemetryCallback) -> Iterator[None]:
    """Attach AITelemetryCallback to LangChain's ContextVar so nested LLM calls report tokens too."""
    prev_cfg = var_child_runnable_config.get()
    merged = dict(prev_cfg) if isinstance(prev_cfg, dict) else {}
    existing_cbs = merged.get("callbacks")
    if isinstance(existing_cbs, list):
        merged["callbacks"] = [*existing_cbs, cb]
    elif existing_cbs is None:
        merged["callbacks"] = [cb]
    else:
        # CallbackManager instance: keep existing as-is, explicit config still carries cb
        merged["callbacks"] = existing_cbs
    token = var_child_runnable_config.set(merged)
    try:
        yield
    finally:
        var_child_runnable_config.reset(token)


class AITelemetryService:
    """
    Fail-safe internal telemetry recorder, user feedback handler, and Admin AI analytics aggregator.
    """

    @staticmethod
    def record_log(
        *,
        route_type: str,
        latency_ms: int,
        ttft_ms: Optional[int] = None,
        status: str = AIExecutionStatus.SUCCESS.value,
        request_id: Optional[str] = None,
        thread_id: Optional[str] = None,
        user_id: Optional[uuid.UUID] = None,
        command_or_intent: Optional[str] = None,
        llm_provider: Optional[str] = None,
        llm_model: Optional[str] = None,
        tool_calls: Optional[List[Dict[str, Any]]] = None,
        input_tokens: Optional[int] = None,
        output_tokens: Optional[int] = None,
        total_tokens: Optional[int] = None,
        error_type: Optional[str] = None,
        error_message: Optional[str] = None,
        hitl_tool_name: Optional[str] = None,
        hitl_decision: Optional[str] = None,
        langsmith_run_id: Optional[str] = None,
        langsmith_run_url: Optional[str] = None,
        session_factory: Optional[Callable[[], Session]] = None,
    ) -> Optional[uuid.UUID]:
        """Persist one privacy-first AIAgentLog using an isolated DB session (never raises)."""
        factory = session_factory or SessionLocal
        db: Optional[Session] = None
        try:
            safe_tools: List[Dict[str, Any]] = []
            for tc in (tool_calls or [])[:30]:
                if isinstance(tc, dict):
                    safe_tools.append(
                        {
                            "name": str(tc.get("name") or "tool")[:64],
                            "status": "error" if str(tc.get("status", "")).lower() == "error" else "ok",
                            "duration_ms": max(0, int(tc.get("duration_ms") or 0)),
                        }
                    )

            clean_err_msg = None
            if error_message:
                sanitized = sanitize_audit_payload(str(error_message))
                clean_err_msg = str(sanitized)[:1000]

            effective_ls_url = langsmith_run_url or _build_optional_langsmith_url(langsmith_run_id)

            db = factory()
            entry = AIAgentLog(
                request_id=str(request_id)[:64] if request_id else None,
                thread_id=str(thread_id)[:128] if thread_id else None,
                user_id=user_id,
                route_type=str(route_type)[:32],
                command_or_intent=str(command_or_intent)[:64] if command_or_intent else None,
                llm_provider=str(llm_provider).strip().lower()[:32] if llm_provider else None,
                llm_model=str(llm_model).strip()[:128] if llm_model else None,
                tool_calls=safe_tools,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=total_tokens,
                latency_ms=max(1, int(latency_ms)),
                ttft_ms=max(1, int(ttft_ms)) if ttft_ms is not None else None,
                status=str(status).strip().upper()[:32],
                error_type=str(error_type).strip().upper()[:64] if error_type else None,
                error_message=clean_err_msg,
                hitl_tool_name=str(hitl_tool_name).strip()[:64] if hitl_tool_name else None,
                hitl_decision=str(hitl_decision).strip().upper()[:32] if hitl_decision else None,
                langsmith_run_url=effective_ls_url[:512] if effective_ls_url else None,
            )
            db.add(entry)
            db.commit()
            return entry.id
        except Exception as exc:
            logger.warning("ai_telemetry_persist_failed route=%s err=%s", route_type, exc)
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
    def submit_feedback(
        cls,
        db: Session,
        *,
        log_id: uuid.UUID,
        rating: Literal["UP", "DOWN"],
        comment: Optional[str],
        current_user: Optional[User],
    ) -> AgentFeedbackResponse:
        log = db.query(AIAgentLog).filter(AIAgentLog.id == log_id).first()
        if not log:
            raise NotFoundError("Không tìm thấy lượt phản hồi để đánh giá.")

        if log.user_id is not None:
            if current_user is None:
                raise UnauthorizedError(
                    "Vui lòng đăng nhập để gửi đánh giá cho phiên hội thoại này.",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            if current_user.id != log.user_id:
                raise ForbiddenError("Bạn không có quyền gửi đánh giá cho phiên hội thoại của người khác.")

        now = datetime.now(timezone.utc)
        log.feedback_rating = rating
        log.feedback_comment = comment.strip()[:500] if comment and comment.strip() else None
        log.feedback_at = now
        db.commit()
        db.refresh(log)

        return AgentFeedbackResponse(
            log_id=log.id,
            rating=rating,
            comment=log.feedback_comment,
            feedback_at=log.feedback_at or now,
            message="Cảm ơn bạn đã gửi phản hồi cho Chatbot AI.",
        )

    @classmethod
    def get_dashboard_telemetry_summary(
        cls,
        db: Session,
        *,
        window_start: datetime,
    ) -> AdminAITelemetrySummary:
        rows = (
            db.query(AIAgentLog.total_tokens, AIAgentLog.latency_ms, AIAgentLog.status)
            .filter(AIAgentLog.created_at >= window_start)
            .all()
        )
        total_calls = len(rows)
        if total_calls == 0:
            return AdminAITelemetrySummary(
                enabled=True,
                total_tokens=0,
                avg_latency_ms=0.0,
                p95_latency_ms=0.0,
                error_rate_pct=0.0,
            )

        total_tokens = sum(int(r[0] or 0) for r in rows)
        latencies = [int(r[1] or 0) for r in rows]
        error_calls = sum(1 for r in rows if (r[2] or "").upper() == AIExecutionStatus.ERROR.value)

        return AdminAITelemetrySummary(
            enabled=True,
            total_tokens=total_tokens,
            avg_latency_ms=round(sum(latencies) / total_calls, 1),
            p95_latency_ms=compute_percentile(latencies, 95),
            error_rate_pct=round((error_calls / total_calls) * 100.0, 1),
        )

    @classmethod
    def get_metrics(
        cls,
        db: Session,
        *,
        window_days: int = 7,
        provider: Optional[str] = None,
    ) -> AdminAIMetricsResponse:
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        window_start = today_start - timedelta(days=window_days - 1)

        query = db.query(AIAgentLog).filter(AIAgentLog.created_at >= window_start)
        clean_provider = provider.strip().lower() if provider and provider.strip() else None
        if clean_provider:
            query = query.filter(func.lower(AIAgentLog.llm_provider) == clean_provider)

        logs: List[AIAgentLog] = query.all()

        total_calls = len(logs)
        success_calls = 0
        interrupted_calls = 0
        error_calls = 0
        cancelled_calls = 0
        total_input_tokens = 0
        total_output_tokens = 0
        total_tokens = 0
        latencies: List[int] = []
        ttft_values: List[int] = []

        prov_acc: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {"calls": 0, "error_calls": 0, "total_tokens": 0, "lat_sum": 0}
        )
        route_acc: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"calls": 0, "lat_sum": 0})
        error_acc: Dict[str, int] = defaultdict(int)
        hitl_tool_acc: Dict[str, Dict[str, int]] = defaultdict(lambda: {"approved": 0, "cancelled": 0})
        approved_count = 0
        cancelled_count = 0
        up_count = 0
        down_count = 0

        day_keys = [
            (window_start + timedelta(days=offset)).strftime("%Y-%m-%d")
            for offset in range(window_days)
        ]
        day_acc: Dict[str, Dict[str, Any]] = {
            dk: {"calls": 0, "errors": 0, "total_tokens": 0, "lat_sum": 0}
            for dk in day_keys
        }

        for item in logs:
            st = (item.status or "").upper()
            if st == AIExecutionStatus.SUCCESS.value:
                success_calls += 1
            elif st == AIExecutionStatus.INTERRUPTED.value:
                interrupted_calls += 1
            elif st == AIExecutionStatus.CANCELLED.value:
                cancelled_calls += 1
            elif st == AIExecutionStatus.ERROR.value:
                error_calls += 1
                err_key = (item.error_type or AIErrorType.GRAPH_ERROR.value).upper()
                error_acc[err_key] += 1

            inp = int(item.input_tokens or 0)
            out = int(item.output_tokens or 0)
            tot = int(item.total_tokens if item.total_tokens is not None else (inp + out))
            lat = int(item.latency_ms or 0)

            total_input_tokens += inp
            total_output_tokens += out
            total_tokens += tot
            latencies.append(lat)
            if item.ttft_ms is not None:
                ttft_values.append(max(1, int(item.ttft_ms)))

            prov_key = (item.llm_provider or "deterministic").lower()
            prov_acc[prov_key]["calls"] += 1
            prov_acc[prov_key]["total_tokens"] += tot
            prov_acc[prov_key]["lat_sum"] += lat
            if st == AIExecutionStatus.ERROR.value:
                prov_acc[prov_key]["error_calls"] += 1

            r_key = (item.route_type or "unknown").lower()
            route_acc[r_key]["calls"] += 1
            route_acc[r_key]["lat_sum"] += lat

            # Count HITL final decisions only (APPROVED / CANCELLED) to prevent double-counting PENDING
            h_dec = (item.hitl_decision or "").upper()
            if h_dec in {"APPROVED", "CANCELLED"}:
                t_key = item.hitl_tool_name or "unknown_tool"
                if h_dec == "APPROVED":
                    approved_count += 1
                    hitl_tool_acc[t_key]["approved"] += 1
                else:
                    cancelled_count += 1
                    hitl_tool_acc[t_key]["cancelled"] += 1

            fb = (item.feedback_rating or "").upper()
            if fb == "UP":
                up_count += 1
            elif fb == "DOWN":
                down_count += 1

            if item.created_at is not None:
                dk = _to_utc_date_key(item.created_at)
                if dk in day_acc:
                    day_acc[dk]["calls"] += 1
                    day_acc[dk]["total_tokens"] += tot
                    day_acc[dk]["lat_sum"] += lat
                    if st == AIExecutionStatus.ERROR.value:
                        day_acc[dk]["errors"] += 1

        avg_latency = round(sum(latencies) / total_calls, 1) if total_calls > 0 else 0.0
        error_rate_pct = round((error_calls / total_calls) * 100.0, 1) if total_calls > 0 else 0.0

        total_decisions = approved_count + cancelled_count
        approval_rate_pct = (
            round((approved_count / total_decisions) * 100.0, 1) if total_decisions > 0 else 0.0
        )

        total_feedback = up_count + down_count
        satisfaction_rate_pct = (
            round((up_count / total_feedback) * 100.0, 1) if total_feedback > 0 else 0.0
        )

        by_provider = sorted(
            [
                AdminAIProviderStat(
                    provider=prov,
                    calls=d["calls"],
                    error_calls=d["error_calls"],
                    total_tokens=d["total_tokens"],
                    avg_latency_ms=round(d["lat_sum"] / d["calls"], 1) if d["calls"] > 0 else 0.0,
                )
                for prov, d in prov_acc.items()
            ],
            key=lambda x: x.calls,
            reverse=True,
        )

        by_route = sorted(
            [
                AdminAIRouteStat(
                    route_type=rt,
                    calls=d["calls"],
                    avg_latency_ms=round(d["lat_sum"] / d["calls"], 1) if d["calls"] > 0 else 0.0,
                )
                for rt, d in route_acc.items()
            ],
            key=lambda x: x.calls,
            reverse=True,
        )

        error_breakdown = sorted(
            [AdminAIErrorBreakdownItem(error_type=et, count=cnt) for et, cnt in error_acc.items()],
            key=lambda x: x.count,
            reverse=True,
        )

        by_tool = sorted(
            [
                AdminAIHITLToolStat(
                    tool_name=tn,
                    approved=d["approved"],
                    cancelled=d["cancelled"],
                )
                for tn, d in hitl_tool_acc.items()
            ],
            key=lambda x: x.approved + x.cancelled,
            reverse=True,
        )

        daily_trends = [
            AdminAIDailyTrendPoint(
                date=dk,
                calls=day_acc[dk]["calls"],
                errors=day_acc[dk]["errors"],
                total_tokens=day_acc[dk]["total_tokens"],
                avg_latency_ms=(
                    round(day_acc[dk]["lat_sum"] / day_acc[dk]["calls"], 1)
                    if day_acc[dk]["calls"] > 0
                    else 0.0
                ),
            )
            for dk in day_keys
        ]

        return AdminAIMetricsResponse(
            window_days=window_days,
            provider_filter=clean_provider,
            generated_at=now,
            summary=AdminAIMetricsSummary(
                total_calls=total_calls,
                success_calls=success_calls,
                interrupted_calls=interrupted_calls,
                error_calls=error_calls,
                cancelled_calls=cancelled_calls,
                error_rate_pct=error_rate_pct,
                total_input_tokens=total_input_tokens,
                total_output_tokens=total_output_tokens,
                total_tokens=total_tokens,
                avg_latency_ms=avg_latency,
                p50_latency_ms=compute_percentile(latencies, 50),
                p95_latency_ms=compute_percentile(latencies, 95),
                ttft_p50_ms=compute_percentile(ttft_values, 50) if ttft_values else None,
                ttft_p95_ms=compute_percentile(ttft_values, 95) if ttft_values else None,
            ),
            by_provider=by_provider,
            by_route=by_route,
            error_breakdown=error_breakdown,
            hitl_analytics=AdminAIHITLAnalytics(
                total_decisions=total_decisions,
                approved_count=approved_count,
                cancelled_count=cancelled_count,
                approval_rate_pct=approval_rate_pct,
                by_tool=by_tool,
            ),
            feedback_analytics=AdminAIFeedbackAnalytics(
                total_feedback=total_feedback,
                up_count=up_count,
                down_count=down_count,
                satisfaction_rate_pct=satisfaction_rate_pct,
            ),
            daily_trends=daily_trends,
        )

    @classmethod
    def list_logs(
        cls,
        db: Session,
        *,
        page: int = 1,
        page_size: int = 20,
        days: Optional[int] = None,
        status: Optional[str] = None,
        route_type: Optional[str] = None,
        llm_provider: Optional[str] = None,
        error_type: Optional[str] = None,
        hitl_decision: Optional[str] = None,
        feedback_rating: Optional[str] = None,
        search: Optional[str] = None,
        sort_by: Literal["created_at", "latency_ms", "total_tokens"] = "created_at",
        sort_order: Literal["asc", "desc"] = "desc",
    ) -> AdminAILogListResponse:
        query = db.query(AIAgentLog, User.email).outerjoin(User, User.id == AIAgentLog.user_id)

        if days is not None:
            since = datetime.now(timezone.utc) - timedelta(days=days)
            query = query.filter(AIAgentLog.created_at >= since)
        if status and status.strip():
            query = query.filter(AIAgentLog.status == status.strip().upper())
        if route_type and route_type.strip():
            query = query.filter(AIAgentLog.route_type == route_type.strip().lower())
        if llm_provider and llm_provider.strip():
            query = query.filter(func.lower(AIAgentLog.llm_provider) == llm_provider.strip().lower())
        if error_type and error_type.strip():
            query = query.filter(AIAgentLog.error_type == error_type.strip().upper())
        if hitl_decision and hitl_decision.strip():
            query = query.filter(AIAgentLog.hitl_decision == hitl_decision.strip().upper())
        if feedback_rating and feedback_rating.strip():
            query = query.filter(AIAgentLog.feedback_rating == feedback_rating.strip().upper())
        if search and search.strip():
            term = f"%{search.strip()}%"
            query = query.filter(
                or_(
                    AIAgentLog.request_id.ilike(term),
                    AIAgentLog.thread_id.ilike(term),
                    AIAgentLog.command_or_intent.ilike(term),
                    AIAgentLog.hitl_tool_name.ilike(term),
                    User.email.ilike(term),
                )
            )

        total_items = query.count()
        total_pages = max(1, math.ceil(total_items / page_size)) if total_items > 0 else 1

        sort_col_map = {
            "created_at": AIAgentLog.created_at,
            "latency_ms": AIAgentLog.latency_ms,
            "total_tokens": func.coalesce(AIAgentLog.total_tokens, -1),
        }
        sort_col = sort_col_map.get(sort_by, AIAgentLog.created_at)
        order_fn = asc if sort_order == "asc" else desc

        rows = (
            query.order_by(order_fn(sort_col), desc(AIAgentLog.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        items: List[AdminAILogItem] = []
        for log_obj, email in rows:
            parsed_tools = [
                AIToolCallMetric(
                    name=str(tc.get("name") or "tool"),
                    status="error" if str(tc.get("status", "")).lower() == "error" else "ok",
                    duration_ms=max(0, int(tc.get("duration_ms") or 0)),
                )
                for tc in (log_obj.tool_calls or [])
                if isinstance(tc, dict)
            ]
            items.append(
                AdminAILogItem(
                    id=log_obj.id,
                    request_id=log_obj.request_id,
                    thread_id=log_obj.thread_id,
                    user_id=log_obj.user_id,
                    user_email=email,
                    route_type=log_obj.route_type,
                    command_or_intent=log_obj.command_or_intent,
                    llm_provider=log_obj.llm_provider,
                    llm_model=log_obj.llm_model,
                    tool_calls=parsed_tools,
                    input_tokens=log_obj.input_tokens,
                    output_tokens=log_obj.output_tokens,
                    total_tokens=log_obj.total_tokens,
                    latency_ms=int(log_obj.latency_ms or 0),
                    ttft_ms=int(log_obj.ttft_ms) if log_obj.ttft_ms is not None else None,
                    status=log_obj.status,
                    error_type=log_obj.error_type,
                    error_message=log_obj.error_message,
                    hitl_tool_name=log_obj.hitl_tool_name,
                    hitl_decision=log_obj.hitl_decision,
                    feedback_rating=log_obj.feedback_rating,
                    feedback_comment=log_obj.feedback_comment,
                    feedback_at=log_obj.feedback_at,
                    langsmith_run_url=log_obj.langsmith_run_url,
                    created_at=log_obj.created_at,
                )
            )

        return AdminAILogListResponse(
            items=items,
            total_items=total_items,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
