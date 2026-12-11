"""
Non-invasive execution tracing wrapper and Ragas context extraction helpers
for JobAgent Live Chatbot Evaluations (IMP-33C).
"""

from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Optional

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import HumanMessage, ToolMessage


@dataclass
class TurnTrace:
    """Captured graph trajectory, tool calls, and retrieved contexts for one chat turn."""

    route_sequence: List[str] = field(default_factory=list)
    executed_tools: List[str] = field(default_factory=list)
    tool_contexts: List[str] = field(default_factory=list)
    search_ctx_job_ids: List[str] = field(default_factory=list)
    raw_result_keys: List[str] = field(default_factory=list)


_OUTER_GRAPH_NODES = frozenset(
    {
        "supervisor",
        "job_search",
        "write_db_agent",
        "write_confirm",
        "analysis",
        "clarify",
        "responder",
    }
)


class _NodeAndToolTraceCallback(BaseCallbackHandler):
    """Thread-safe LangChain callback recording outer LangGraph node transitions and tool I/O."""

    def __init__(self) -> None:
        super().__init__()
        self._lock = threading.Lock()
        self.nodes: List[str] = []
        self.tools: List[str] = []
        self.tool_outputs: List[str] = []

    def on_chain_start(
        self,
        serialized: Dict[str, Any],
        inputs: Dict[str, Any],
        *,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        node = (metadata or {}).get("langgraph_node")
        if not node or str(node).startswith("__"):
            return
        node_name = str(node).strip()
        if node_name not in _OUTER_GRAPH_NODES:
            return
        with self._lock:
            if not self.nodes or self.nodes[-1] != node_name:
                self.nodes.append(node_name)

    def on_tool_start(
        self,
        serialized: Dict[str, Any],
        input_str: str,
        **kwargs: Any,
    ) -> None:
        tool_name = (serialized or {}).get("name")
        if not tool_name:
            return
        t_str = str(tool_name).strip()
        with self._lock:
            if t_str not in self.tools:
                self.tools.append(t_str)

    def on_tool_end(
        self,
        output: Any,
        **kwargs: Any,
    ) -> None:
        raw_content = getattr(output, "content", output)
        text_val = (
            raw_content
            if isinstance(raw_content, str)
            else json.dumps(raw_content, ensure_ascii=False, default=str)
        )
        if text_val and text_val.strip():
            with self._lock:
                self.tool_outputs.append(text_val.strip())


class TracingGraphWrapper:
    """
    Thin wrapper around compiled LangGraph (`graph` or `stateless_graph`) passed into
    `AgentChatService.handle_chat(..., graph_runner=..., stateless_runner=...)`.
    Records per-invocation node route_sequence, executed tools, and ToolMessage contexts
    without altering production code.
    """

    def __init__(self, compiled_graph: Any) -> None:
        self._graph = compiled_graph
        self.last_trace: Optional[TurnTrace] = None
        self.traces: List[TurnTrace] = []

    def invoke(self, input_data: Any, config: Optional[Dict[str, Any]] = None) -> Any:
        trace_cb = _NodeAndToolTraceCallback()
        merged_config: Dict[str, Any] = dict(config or {})
        existing_callbacks = list(merged_config.get("callbacks") or [])
        existing_callbacks.append(trace_cb)
        merged_config["callbacks"] = existing_callbacks

        result = self._graph.invoke(input_data, merged_config)

        tool_contexts: List[str] = list(trace_cb.tool_outputs)
        executed_tools: List[str] = list(trace_cb.tools)
        search_ctx_ids: List[str] = []
        result_keys: List[str] = []

        if isinstance(result, dict):
            result_keys = list(result.keys())
            messages = result.get("messages") or []
            # Collect ToolMessages occurring in the most recent HumanMessage turn
            last_human_idx = -1
            for idx, msg in enumerate(messages):
                if isinstance(msg, HumanMessage) or getattr(msg, "type", "") == "human":
                    last_human_idx = idx
            turn_msgs = messages[last_human_idx + 1 :] if last_human_idx >= 0 else messages
            for msg in turn_msgs:
                if isinstance(msg, ToolMessage) or getattr(msg, "type", "") == "tool":
                    t_name = getattr(msg, "name", None)
                    if t_name and str(t_name) not in executed_tools:
                        executed_tools.append(str(t_name))
                    content = getattr(msg, "content", None)
                    text_val = (
                        content
                        if isinstance(content, str)
                        else json.dumps(content, ensure_ascii=False, default=str)
                    )
                    if text_val and text_val.strip():
                        tool_contexts.append(text_val.strip())

            s_ctx = result.get("search_ctx")
            if isinstance(s_ctx, dict):
                search_ctx_ids = [str(jid) for jid in (s_ctx.get("result_job_ids") or []) if jid]

        turn_trace = TurnTrace(
            route_sequence=list(trace_cb.nodes),
            executed_tools=executed_tools,
            tool_contexts=tool_contexts,
            search_ctx_job_ids=search_ctx_ids,
            raw_result_keys=result_keys,
        )
        self.last_trace = turn_trace
        self.traces.append(turn_trace)
        return result

    def get_state(self, config: Dict[str, Any]) -> Any:
        return self._graph.get_state(config)

    def update_state(self, *args: Any, **kwargs: Any) -> Any:
        return self._graph.update_state(*args, **kwargs)

    def __getattr__(self, item: str) -> Any:
        return getattr(self._graph, item)


def build_retrieved_contexts(
    turn_trace: Optional[TurnTrace],
    chat_response: Any,
    max_chars_per_context: int = 4000,
    saved_jobs_contexts: Optional[List[str]] = None,
) -> List[str]:
    """
    Build Ragas-compatible `retrieved_contexts` from `ToolMessage` payloads,
    `ChatResponse.search_context_jobs`, `saved_jobs_contexts`, and structured analysis artifacts.
    """
    raw_items: List[str] = []

    if turn_trace and turn_trace.tool_contexts:
        raw_items.extend(turn_trace.tool_contexts)

    if saved_jobs_contexts:
        raw_items.extend(str(s) for s in saved_jobs_contexts if str(s or "").strip())

    ctx_jobs = getattr(chat_response, "search_context_jobs", None) or []
    for opt in ctx_jobs:
        d = opt.model_dump() if hasattr(opt, "model_dump") else (dict(opt) if isinstance(opt, dict) else {})
        if not d:
            continue
        snippet = (
            f"[Job ID: {d.get('id', '')}] {d.get('title', '')} @ {d.get('company', '')} "
            f"| Location: {d.get('location', '')} | Employment Type: {d.get('employment_type') or 'Full-time'} "
            f"| Salary: {d.get('salary_range') or 'Thỏa thuận'} "
            f"| Snippet: {d.get('description_snippet') or ''}"
        ).strip()
        raw_items.append(snippet)

    for artifact_field in ("fit_analysis", "skill_gap_analysis", "job_comparison", "cv_draft"):
        val = getattr(chat_response, artifact_field, None)
        if isinstance(val, dict) and val:
            serialized = json.dumps(val, ensure_ascii=False, default=str)
            raw_items.append(f"[{artifact_field}] {serialized}")

    # Deduplicate while preserving order and enforce char bound
    seen = set()
    cleaned: List[str] = []
    for item in raw_items:
        trimmed = str(item or "").strip()[:max_chars_per_context]
        if not trimmed or trimmed in seen:
            continue
        seen.add(trimmed)
        cleaned.append(trimmed)
    return cleaned


@contextmanager
def patch_tavily_fixture(tavily_client: Any) -> Iterator[None]:
    """
    Temporarily patch `app.services.job_service.TavilyJobProvider` so `/websearch` and
    `search_jobs_on_web` read deterministically from `FixtureTavilyClient` without network calls.
    """
    import app.services.job_service as job_service_mod

    orig_cls = job_service_mod.TavilyJobProvider

    class _FixtureBoundTavilyProvider(orig_cls):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            kwargs.setdefault("tavily_client", tavily_client)
            kwargs.setdefault("api_key", "eval-fixture-key")
            super().__init__(*args, **kwargs)

    job_service_mod.TavilyJobProvider = _FixtureBoundTavilyProvider
    try:
        yield
    finally:
        job_service_mod.TavilyJobProvider = orig_cls
