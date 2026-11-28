import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class CheckpointAdapter:
    """Thread-safe adapter over LangGraph compiled graph and SqliteSaver checkpointer API."""

    def __init__(self, graph_obj: Any = None, checkpointer_obj: Any = None) -> None:
        self._graph = graph_obj
        self._checkpointer = checkpointer_obj

    def bind(self, graph_obj: Any, checkpointer_obj: Any) -> None:
        self._graph = graph_obj
        self._checkpointer = checkpointer_obj

    def list_thread_ids(self) -> List[str]:
        """List distinct thread_ids via official checkpointer.list(None) API (no raw SQL)."""
        if self._checkpointer is None:
            return []
        seen: set[str] = set()
        try:
            for cp_tuple in self._checkpointer.list(None):
                cfg = getattr(cp_tuple, "config", None) or {}
                tid = (cfg.get("configurable") or {}).get("thread_id")
                if tid:
                    seen.add(str(tid))
        except Exception as exc:
            logger.debug("checkpoint_list_threads_failed err=%s", exc)
        return list(seen)

    def get_snapshot(self, thread_id: str) -> Any:
        if self._graph is None or not thread_id:
            return None
        try:
            return self._graph.get_state({"configurable": {"thread_id": thread_id}})
        except Exception as exc:
            logger.debug("checkpoint_get_snapshot_failed thread_id=%s err=%s", thread_id, exc)
            return None

    def get_state_values(self, thread_id: str) -> Dict[str, Any]:
        snap = self.get_snapshot(thread_id)
        if snap and getattr(snap, "values", None):
            return dict(snap.values)
        return {}

    def update_state(
        self,
        thread_id: str,
        updates: Dict[str, Any],
        as_node: Optional[str] = "supervisor",
    ) -> None:
        if self._graph is None or not thread_id:
            return
        try:
            cfg = {"configurable": {"thread_id": thread_id}}
            if as_node:
                self._graph.update_state(cfg, updates, as_node=as_node)
            else:
                self._graph.update_state(cfg, updates)
        except Exception as exc:
            logger.debug("checkpoint_update_state_failed thread_id=%s err=%s", thread_id, exc)

    def delete_thread(self, thread_id: str) -> None:
        """Delete thread checkpoints cleanly using SqliteSaver.delete_thread API."""
        if self._checkpointer is None or not thread_id:
            return
        try:
            self._checkpointer.delete_thread(thread_id)
        except Exception as exc:
            logger.warning("checkpoint_delete_thread_failed thread_id=%s err=%s", thread_id, exc)


_checkpoint_adapter = CheckpointAdapter()


def register_checkpoint_adapter(graph_obj: Any, checkpointer_obj: Any) -> CheckpointAdapter:
    _checkpoint_adapter.bind(graph_obj, checkpointer_obj)
    return _checkpoint_adapter


def get_checkpoint_adapter() -> CheckpointAdapter:
    return _checkpoint_adapter
