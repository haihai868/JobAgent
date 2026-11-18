"""
Analysis Agent.

Evaluates candidate-job match, skill gaps, and multi-job comparisons.
"""

from typing import Any
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command

from agent.tools.db_tools import get_job_by_id, get_user_profile_by_id
from agent.tools.analysis_tools import (
    analyze_candidate_job_match,
    analyze_job_skill_gap,
    compare_jobs_for_candidate,
    generate_cv_draft_tool,
)
from app.integrations.llm import model
from agent.state import AgentState
from agent.memory import build_memory_context_messages, DEFAULT_WINDOW_SIZE

ANALYSIS_PROMPT = """\
You are an AI Career and Job Fit Analyst.

Your purpose is to evaluate candidate profiles, perform skill analyses, and generate professional CV drafts:
- AG-12: Evaluate Candidate–Job Match: Compare skills, calculate Match Score (0-100%), highlight key strengths, missing skills, and provide encouraging, actionable advice.
- AG-13: Deep Skill Gap Analysis: Categorize missing skills into Critical, Important, and Nice-to-have gaps with concrete recommendations and readiness timeline.
- AG-14: Multi-Job Comparison: Compare 2 to 5 job postings side-by-side, rank them by match score, and recommend the best choice with strategic priority order.
- AG-17: Generate CV Draft: Generate a complete ATS-compliant Markdown CV. You can generate it from the Candidate Profile, from the user's natural language descriptions/requirements, or combine both, optionally tailored for a target job.
- Relative Job References: When the user refers to a job by relative position or order (e.g. "job 1", "first job", "job thứ 2", "so sánh job 1 và job 2", "viết CV cho job 1"), map them to the corresponding UUIDs from the recent search result job IDs provided in context (1-indexed).
- Always format outputs cleanly in Vietnamese (or user language) with markdown bullet points, bold percentages, and structured sections.

Tools available:
- `analyze_candidate_job_match`: Direct evaluation of match score (0-100%), strengths, missing skills, and advice.
- `analyze_job_skill_gap`: In-depth breakdown of skill gaps categorized by criticality with action plan.
- `compare_jobs_for_candidate`: Multi-job comparative matrix ranking jobs by suitability for candidate.
- `generate_cv_draft_tool`: Generate structured Markdown CV draft from profile and/or natural language description, tailored for target job.
- `get_job_by_id`: Retrieve specific job details.
- `get_user_profile_by_id`: Retrieve candidate profile.
"""


def _extract_text_content(content: Any) -> str:
    """Safely extract plain text from an AIMessage content field."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
            elif hasattr(item, "text"):
                parts.append(str(item.text))
            else:
                parts.append(str(item))
        return "\n".join(parts)
    return str(content or "")


analysis_agent = create_agent(
    model,
    tools=[
        analyze_candidate_job_match,
        analyze_job_skill_gap,
        compare_jobs_for_candidate,
        generate_cv_draft_tool,
        get_job_by_id,
        get_user_profile_by_id,
    ],
    system_prompt=ANALYSIS_PROMPT,
)


def analysis_node(state: AgentState, config: RunnableConfig) -> Command:
    """Node wrapping analysis_agent execution and returning Command to supervisor."""
    try:
        user_id = state.get("user_id", "")
        search_ctx = state.get("search_ctx") or {}
        result_job_ids = search_ctx.get("result_job_ids", [])

        context_parts = []
        if user_id:
            context_parts.append(f"Current user ID: {user_id}")
        if result_job_ids:
            context_parts.append(f"Recent search result job IDs in order (1-indexed): {result_job_ids}")

        system_text = "\n\n".join(context_parts) if context_parts else "You are an AI Career and Job Fit Analyst."
        invocation_messages = build_memory_context_messages(
            system_prompt=system_text,
            messages=state["messages"],
            session_summary=state.get("session_summary"),
            window_size=DEFAULT_WINDOW_SIZE,
            include_worker_results_in_current_turn=False,
            user_id=str(user_id) if user_id else None,
        )

        result = analysis_agent.invoke({"messages": invocation_messages}, config)
        result_messages = result.get("messages", [])
        last = result_messages[-1] if result_messages else AIMessage(content="Analysis complete.")

        content = _extract_text_content(last.content)

        # Direct Worker-to-Responder Fast Edge:
        # Route directly to responder for single-intent queries to eliminate redundant supervisor loop.
        goto = "supervisor" if state.get("is_multi_intent") else "responder"

        return Command(
            goto=goto,
            update={
                "messages": [AIMessage(content=content, name="analysis")],
                "hops": state.get("hops", 0) + 1,
                "next": "FINISH" if goto == "responder" else "supervisor",
            },
        )
    except Exception as e:
        return Command(
            goto="responder",
            update={"error": f"analysis: {e}"}
        )