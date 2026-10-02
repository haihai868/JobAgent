from langgraph.prebuilt import create_react_agent
from langchain_core.messages import AIMessage, SystemMessage, HumanMessage, BaseMessage
from langgraph.types import Command

from app.integrations.llm import model
from agent.state import AgentState

import logging
logger = logging.getLogger(__name__)


RESPONDER_PROMPT = """Bạn là trợ lý tìm việc. Viết câu trả lời cuối cùng cho người dùng.

Quy tắc:
- Trả lời bằng đúng ngôn ngữ người dùng đang viết.
- CHỈ dùng thông tin trong phần KẾT QUẢ. Không bịa job, công ty, mức lương, ID.
- Gộp kết quả nhiều nguồn thành một câu trả lời liền mạch; không nhắc tên agent hay tool.
- Danh sách job: tối đa 5, mỗi job một dòng: tên job – công ty – địa điểm.
- Nếu có bước chưa hoàn thành, nói rõ phần đã làm và phần chưa làm được.
- Kết thúc bằng tối đa MỘT gợi ý bước tiếp theo, ngắn gọn.
"""

ERROR_PROMPT = """Một bước xử lý của hệ thống bị lỗi. Viết lời nhắn ngắn cho người dùng:
xin lỗi ngắn gọn, nói phần nào đã làm được (nếu có trong KẾT QUẢ), và gợi ý cách thử lại
(ví dụ diễn đạt lại hoặc thử sau ít phút). KHÔNG nhắc chi tiết kỹ thuật, tên hàm hay stack trace.
Trả lời bằng ngôn ngữ của người dùng."""

STATIC_FALLBACK = "Xin lỗi, hệ thống đang gặp sự cố. Bạn thử lại sau ít phút nhé."

# agent nào đã trả lời thành phẩm thì có thể bỏ qua LLM (tiết kiệm 1 call)
PASSTHROUGH = {"job_search", "saved_jobs", "profile"}

responder_llm = model.with_config(tags=["final_answer"])   # dùng để lọc khi stream


def current_turn(messages: list[BaseMessage]) -> list[BaseMessage]:
    last_human = max(i for i, m in enumerate(messages) if m.type == "human")
    return messages[last_human:]

def agent_outputs(turn: list[AIMessage]) -> list[AIMessage]:
    # các AIMessage do node con đẩy về (có name), bỏ qua responder cũ
    return [m for m in turn[1:]
            if m.type == "ai" and m.name and m.name != "responder"]

def responder(state: AgentState) -> dict:
    turn = current_turn(state["messages"])
    user_msg = turn[0]
    outputs = agent_outputs(turn)
    error = state.get("error")

    # log error
    if error:
        logger.error("agent_error thread_user=%s error=%s", state["user_id"], error)

    # if only 1 agent has already answered, no need to call LLM
    if not error and len(outputs) == 1 and outputs[0].name in PASSTHROUGH:
        return {}

    if len(outputs) == 0:
        return {
            "messages": [AIMessage(content="I dont understand your question, try rephrasing it", name="responder")],
        }

    facts = "\n\n".join(f"[{m.name}]\n{m.content}" for m in outputs)
    system = ERROR_PROMPT if error else RESPONDER_PROMPT

    try:
        reply = responder_llm.invoke([
            SystemMessage(system),
            HumanMessage(f"Câu hỏi của người dùng:\n{user_msg.content}\n\nKẾT QUẢ:\n{facts}"),
        ])
        text = reply.content
    except Exception:
        logger.exception("responder_llm_failed")
        text = STATIC_FALLBACK

    return {
        "messages": [AIMessage(content=text, name="responder")],
    }