from agent.state import SearchContext
from langgraph.prebuilt import create_react_agent
from langchain_core.messages import AIMessage
from langgraph.types import Command

from agent.tools import search_jobs_in_db, search_jobs_in_internet
from app.integrations.llm import model
from agent.state import AgentState


JOB_SEARCH_PROMPT = """
Bạn là trợ lý tìm việc. Mục tiêu là giúp người dùng tìm được công việc phù hợp nhất với kinh nghiệm và kỹ năng của họ.

Nếu không có đủ thông tin tìm kiếm, hãy yêu cầu user cung cấp thêm.
Nếu có đủ thông tin tìm kiếm, hãy tìm kiếm job phù hợp và trả về kết quả cho user.

QUY TẮC QUYẾT ĐỊNH:
- Ưu tiên 1: Nếu user chưa có profile → next: "profile", reason: "User chưa có profile"
- Ưu tiên 2: Nếu user chưa có đủ thông tin tìm kiếm (vị trí/kỹ năng/kinh nghiệm) → clarify
- Ưu tiên 3: Nếu yêu cầu rõ ràng, user đã có profile → next: "job_search"
- Nếu user muốn xem lại thông tin đã lưu → next: "job_search", mode: saved_jobs

"""

def extract_search_ctx(result) -> SearchContext:
    try:
        content = result["messages"][-1].content
        
    except Exception as e:
        return {}

job_search_agent = create_react_agent(
    model,
    tools=[search_jobs_in_db],
    prompt=JOB_SEARCH_PROMPT,
)

def job_search_node(state: AgentState, config) -> Command:
    try:
        result = job_search_agent.invoke({"messages": state["messages"]}, config)
        last = result["messages"][-1]
        return Command(
            goto="supervisor",
            update={
                # chỉ đẩy tin nhắn cuối về, tránh phình context
                "messages": [AIMessage(content=last.content, name="job_search")],
                "search_ctx": extract_search_ctx(result),   # cập nhật ngữ cảnh tìm kiếm
            },
        )
    except Exception as e:
        return Command(goto="supervisor", update={"error": f"job_search: {e}"})