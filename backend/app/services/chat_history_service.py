import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from agent.checkpoint_adapter import get_checkpoint_adapter
from app.core.exceptions import NotFoundError
from app.models.chat_history import ConversationMessage, ConversationThread
from app.services.smart_job_resolver import SmartJobResolver

logger = logging.getLogger(__name__)
_SYNCED_LEGACY_USERS: set[uuid.UUID] = set()


def clear_legacy_sync_cache() -> None:
    """Clear per-user cache tracking legacy checkpoint backfill."""
    _SYNCED_LEGACY_USERS.clear()


class ChatHistoryService:
    """Persists and retrieves per-user Chatbot AI conversation threads, messages, and search_ctx."""

    @classmethod
    def clear_legacy_sync_cache(cls) -> None:
        """Reset cached user IDs for legacy SqliteSaver thread backfill."""
        clear_legacy_sync_cache()

    @staticmethod
    def _build_thread_title(query: str) -> str:
        clean = " ".join((query or "").strip().split())
        if not clean:
            return "Cuộc trò chuyện mới"
        if len(clean) <= 72:
            return clean
        return clean[:69].rstrip() + "..."

    @classmethod
    def record_turn(
        cls,
        db: Session,
        user_id: Optional[uuid.UUID],
        thread_id: Optional[str],
        user_query: str,
        response_payload: Dict[str, Any],
        search_ctx: Optional[Dict[str, Any]] = None,
        clear_search_ctx: bool = False,
    ) -> None:
        """Persist a single user <-> assistant turn for an authenticated user and thread_id."""
        if not user_id or not thread_id:
            return

        thread = (
            db.query(ConversationThread)
            .filter(ConversationThread.thread_id == thread_id)
            .first()
        )
        if thread is not None and thread.user_id != user_id:
            # Never overwrite or read another user's thread_id
            return

        now = datetime.now(timezone.utc)
        if thread is None:
            thread = ConversationThread(
                thread_id=thread_id,
                user_id=user_id,
                title=cls._build_thread_title(user_query),
                search_ctx_json=search_ctx if not clear_search_ctx else None,
                created_at=now,
                updated_at=now,
            )
            db.add(thread)
            db.flush()
        else:
            if clear_search_ctx:
                thread.search_ctx_json = {"criteria": {}, "result_job_ids": [], "source": "user", "items": []}
            elif search_ctx is not None:
                thread.search_ctx_json = search_ctx
            thread.updated_at = now

        user_msg = ConversationMessage(
            thread_ref_id=thread.id,
            role="user",
            content=user_query,
            created_at=now,
        )
        assistant_msg = ConversationMessage(
            thread_ref_id=thread.id,
            role="assistant",
            content=str(response_payload.get("final_answer") or ""),
            payload_json=response_payload,
            created_at=now,
        )
        db.add_all([user_msg, assistant_msg])
        db.commit()

    @classmethod
    def record_resume(
        cls,
        db: Session,
        user_id: Optional[uuid.UUID],
        thread_id: Optional[str],
        confirmed: bool,
        final_answer: str,
    ) -> None:
        """Update pending_action state in the thread history and append the resume outcome."""
        if not user_id or not thread_id:
            return

        thread = (
            db.query(ConversationThread)
            .filter(
                ConversationThread.thread_id == thread_id,
                ConversationThread.user_id == user_id,
            )
            .first()
        )
        if thread is None:
            return

        now = datetime.now(timezone.utc)
        recent_msgs = (
            db.query(ConversationMessage)
            .filter(
                ConversationMessage.thread_ref_id == thread.id,
                ConversationMessage.role == "assistant",
            )
            .order_by(ConversationMessage.created_at.desc())
            .limit(5)
            .all()
        )
        for msg in recent_msgs:
            payload = dict(msg.payload_json or {})
            if payload.get("pending_action") and not payload.get("hitl_state"):
                payload["hitl_state"] = "confirmed" if confirmed else "cancelled"
                msg.payload_json = payload
                break

        thread.updated_at = now
        db.add(
            ConversationMessage(
                thread_ref_id=thread.id,
                role="assistant",
                content=final_answer,
                payload_json={"final_answer": final_answer},
                created_at=now,
            )
        )
        db.commit()

    @classmethod
    def sync_legacy_checkpoints_for_user(
        cls,
        db: Session,
        user_id: uuid.UUID,
    ) -> None:
        """Backfill older LangGraph SqliteSaver threads belonging strictly to `user_id` (once per user)."""
        if user_id in _SYNCED_LEGACY_USERS:
            return
        try:
            from agent.memory import filter_dialogue_messages

            adapter = get_checkpoint_adapter()
            target_variants = {str(user_id).lower(), user_id.hex.lower()}
            existing_tids = {
                row[0] for row in db.query(ConversationThread.thread_id).all()
            }
            candidate_tids = [
                tid for tid in adapter.list_thread_ids() if tid and tid not in existing_tids
            ]
            if not candidate_tids:
                _SYNCED_LEGACY_USERS.add(user_id)
                return

            imported = False
            now = datetime.now(timezone.utc)
            for tid in candidate_tids:
                vals = adapter.get_state_values(tid)
                raw_uid = vals.get("user_id")
                if not raw_uid:
                    continue

                matched_user = str(raw_uid).strip().lower() in target_variants
                if not matched_user:
                    try:
                        matched_user = uuid.UUID(str(raw_uid).strip()) == user_id
                    except (ValueError, TypeError):
                        matched_user = False
                if not matched_user:
                    continue

                msgs = filter_dialogue_messages(vals.get("messages") or [])
                if not msgs:
                    continue

                first_human = next(
                    (str(getattr(m, "content", "")) for m in msgs if getattr(m, "type", "") == "human"),
                    "Hội thoại trước đây",
                )
                thread = ConversationThread(
                    thread_id=tid,
                    user_id=user_id,
                    title=cls._build_thread_title(first_human),
                    search_ctx_json=vals.get("search_ctx"),
                    created_at=now,
                    updated_at=now,
                )
                db.add(thread)
                db.flush()

                for idx, m in enumerate(msgs):
                    role = "user" if getattr(m, "type", "") == "human" else "assistant"
                    content = str(getattr(m, "content", "") or "")
                    ts = now + timedelta(milliseconds=idx)
                    db.add(
                        ConversationMessage(
                            thread_ref_id=thread.id,
                            role=role,
                            content=content,
                            payload_json={"final_answer": content} if role == "assistant" else None,
                            created_at=ts,
                        )
                    )
                imported = True

            if imported:
                db.commit()
            _SYNCED_LEGACY_USERS.add(user_id)
        except Exception:
            logger.warning("Failed to sync legacy checkpoints for user_id=%s", user_id, exc_info=True)
            db.rollback()

    @classmethod
    def list_threads(
        cls,
        db: Session,
        user_id: uuid.UUID,
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        """List recent conversation threads belonging exclusively to `user_id`."""
        cls.sync_legacy_checkpoints_for_user(db, user_id)
        threads = (
            db.query(ConversationThread)
            .filter(ConversationThread.user_id == user_id)
            .order_by(ConversationThread.updated_at.desc())
            .limit(limit)
            .all()
        )

        out: List[Dict[str, Any]] = []
        for th in threads:
            msgs = th.messages or []
            last_preview = msgs[-1].content[:100] if msgs else ""
            ctx_ids = (th.search_ctx_json or {}).get("result_job_ids") or []
            out.append(
                {
                    "thread_id": th.thread_id,
                    "title": th.title,
                    "message_count": len(msgs),
                    "context_job_count": len(ctx_ids),
                    "last_message_preview": last_preview,
                    "updated_at": th.updated_at,
                    "created_at": th.created_at,
                }
            )
        return out

    @classmethod
    def get_thread_detail(
        cls,
        db: Session,
        user_id: uuid.UUID,
        thread_id: str,
    ) -> Dict[str, Any]:
        """Return full conversation messages and live search_context_jobs for an owned thread."""
        thread = (
            db.query(ConversationThread)
            .filter(
                ConversationThread.thread_id == thread_id,
                ConversationThread.user_id == user_id,
            )
            .first()
        )
        if thread is None:
            raise NotFoundError("Không tìm thấy đoạn hội thoại này.")

        ctx = thread.search_ctx_json
        ctx_jobs = SmartJobResolver.load_jobs_in_ctx(db, ctx) if ctx else []
        ctx_options = SmartJobResolver.to_picker_options(db, ctx_jobs, user_id=user_id)
        ctx_source = (ctx or {}).get("source") if ctx_options else None

        messages = [
            {
                "id": str(msg.id),
                "role": msg.role,
                "content": msg.content,
                "payload": msg.payload_json,
                "created_at": msg.created_at,
            }
            for msg in (thread.messages or [])
        ]

        return {
            "thread_id": thread.thread_id,
            "title": thread.title,
            "messages": messages,
            "search_ctx": ctx,
            "search_context_jobs": [opt.model_dump(mode="json") for opt in ctx_options],
            "search_context_source": ctx_source,
            "updated_at": thread.updated_at,
        }

    @classmethod
    def delete_thread(
        cls,
        db: Session,
        user_id: uuid.UUID,
        thread_id: str,
    ) -> None:
        """Delete an owned conversation thread, its messages, and any legacy checkpoint rows."""
        thread = (
            db.query(ConversationThread)
            .filter(
                ConversationThread.thread_id == thread_id,
                ConversationThread.user_id == user_id,
            )
            .first()
        )
        if thread is None:
            raise NotFoundError("Không tìm thấy đoạn hội thoại này.")
        db.delete(thread)
        db.commit()

        try:
            get_checkpoint_adapter().delete_thread(thread_id)
        except Exception:
            logger.warning("Failed to delete checkpointer state for thread_id=%s", thread_id, exc_info=True)
