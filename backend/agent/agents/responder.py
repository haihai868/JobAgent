from langgraph.prebuilt import create_react_agent
from langchain_core.messages import AIMessage, SystemMessage, HumanMessage, BaseMessage
from langgraph.types import Command

from app.integrations.llm import model
from agent.state import AgentState
from agent.memory import (
    filter_dialogue_messages,
    partition_messages_for_window,
    summarize_conversation_turns,
    DEFAULT_WINDOW_SIZE,
)

import logging
logger = logging.getLogger(__name__)


RESPONDER_PROMPT = """You are an AI Job Search & Career Assistant. Write the final response to the user.

Rules:
- Respond in the exact language the user is communicating in.
- If RESULT information is provided from worker tools:
  - ONLY use information from the RESULT section. Do not fabricate jobs, companies, salaries, or IDs.
  - Synthesize results into a coherent response; do not mention internal agent or tool names.
  - Job list: up to 5 jobs, each on one line formatted as: Job Title – Company – Location.
  - If any step was incomplete, clearly explain what was accomplished and what could not be completed.
  - End with at most ONE concise next-step suggestion.
- If NO RESULT is provided (general inquiry, greeting, or direct message):
  - For greetings or capability questions (e.g., "Hi", "Hello", "What can you do?"): Warmly greet the user and briefly introduce your core features (searching jobs by criteria or profile, viewing details, saving jobs, managing candidate profile).
  - For out-of-domain or off-topic requests (e.g. poetry, general coding, trivia): Politely explain that you are dedicated to job search and career assistance, and guide the user back to finding jobs or managing their profile.
"""

ERROR_PROMPT = """A system processing step encountered an error. Write a brief message to the user:
apologize briefly, mention what was accomplished (if present in the RESULT), and suggest trying again
(e.g., rephrasing the request or trying again in a few moments). DO NOT mention technical details, function names, or stack traces.
Respond in the language of the user."""

STATIC_FALLBACK = "Sorry, the system is experiencing technical difficulties. Please try again in a moment."

# Agents whose output is already formatted and can bypass the responder LLM
PASSTHROUGH = {"job_search", "write_db_agent", "write_agent", "saved_jobs", "profile", "analysis"}

responder_llm = model.with_config(tags=["final_answer"])


def current_turn(messages: list[BaseMessage]) -> list[BaseMessage]:
    human_indices = [i for i, m in enumerate(messages) if m.type == "human"]
    last_human = max(human_indices) if human_indices else 0
    return messages[last_human:]


def agent_outputs(turn: list[AIMessage]) -> list[AIMessage]:
    # AIMessages pushed by worker nodes, excluding prior responder turns
    return [m for m in turn[1:] if m.type == "ai" and m.name and m.name != "responder"]


def responder(state: AgentState) -> dict:
    turn = current_turn(state["messages"])
    user_msg = turn[0] if turn else HumanMessage(content="")
    outputs = agent_outputs(turn)
    error = state.get("error")

    for m in reversed(turn):
        if m.type == "ai" and m.name == "responder":
            return {"final_answer": str(m.content)}

    # Log error if present
    if error:
        logger.error("agent_error thread_user=%s error=%s", state.get("user_id"), error)

    # If only 1 worker agent responded and is in passthrough list, skip redundant LLM call
    if not error and len(outputs) == 1 and outputs[0].name in PASSTHROUGH:
        return {"final_answer": str(outputs[0].content)}

    session_summary = state.get("session_summary")

    if len(outputs) == 0:
        if not error and user_msg.content:
            try:
                sys_prompt = RESPONDER_PROMPT
                if session_summary and session_summary.strip():
                    sys_prompt += f"\n\n[TÓM TẮT NGỮ CẢNH HỘI THOẠI TRƯỚC ĐÓ]:\n{session_summary.strip()}"
                reply = responder_llm.invoke([
                    SystemMessage(sys_prompt),
                    HumanMessage(content=user_msg.content),
                ])
                text = reply.content if isinstance(reply.content, str) else str(reply.content)
            except Exception:
                logger.exception("responder_llm_failed")
                text = STATIC_FALLBACK
            return {
                "messages": [AIMessage(content=text, name="responder")],
                "final_answer": text,
                "session_summary": session_summary,
            }
        else:
            logger.error("agent_error thread_user=%s error=%s", state.get("user_id"), error)
            fallback_msg = f"I am sorry, I did not understand your request or there is an error: {str(error)}"
            return {
                "messages": [AIMessage(content=fallback_msg, name="responder")],
                "final_answer": fallback_msg,
                "session_summary": session_summary,
            }

    facts = "\n\n".join(f"[{m.name}]\n{m.content}" for m in outputs)
    system = ERROR_PROMPT if error else RESPONDER_PROMPT
    if session_summary and session_summary.strip():
        system += f"\n\n[TÓM TẮT NGỮ CẢNH HỘI THOẠI TRƯỚC ĐÓ]:\n{session_summary.strip()}"

    try:
        reply = responder_llm.invoke([
            SystemMessage(system),
            HumanMessage(f"User request:\n{user_msg.content}\n\nRESULT:\n{facts}"),
        ])
        text = reply.content if isinstance(reply.content, str) else str(reply.content)
    except Exception:
        logger.exception("responder_llm_failed")
        text = STATIC_FALLBACK

    return {
        "messages": [AIMessage(content=text, name="responder")],
        "final_answer": text,
        "session_summary": session_summary,
    }