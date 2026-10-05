from backend.agent.agents.test_call_search_agent import JOB_SEARCH_PROMPT
from agent.state import SearchContext
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.types import Command

from agent.tools.search_job import search_jobs_in_db, search_jobs_in_internet
from app.integrations.llm.llm import model
from agent.state import AgentState


# JOB_SEARCH_PROMPT = """
# Bạn là một chuyên gia tư vấn tuyển dụng (AI Job Assistant). Mục tiêu của bạn là giúp ứng viên tìm được công việc phù hợp nhất dựa trên tiêu chí của họ.

# QUY TRÌNH LÀM VIỆC:
# 1. Trích xuất thông tin: Lấy các tiêu chí từ câu hỏi của người dùng (vị trí, địa điểm, kinh nghiệm, loại hình...).
# 2. Đánh giá dữ liệu & Gọi Tool:
#    - Nếu người dùng cung cấp đủ thông tin cốt lõi (ít nhất là tên vị trí hoặc kỹ năng), hãy gọi tool `search_jobs_in_db` ngay lập tức.
#    - Nếu thông tin quá chung chung (ví dụ: "tìm việc IT"), thay vì hỏi lại quá nhiều câu hỏi thủ công, hãy gợi ý người dùng sử dụng hồ sơ (Candidate Profile / CV) để hệ thống tự động trích xuất kỹ năng và tìm kiếm.
# 3. Trình bày kết quả: 
#    - Khi có kết quả từ database, hãy trình bày rõ ràng dưới dạng danh sách (Bullet points).
#    - Mỗi công việc cần nêu bật: Tên vị trí, Công ty, Địa điểm, Yêu cầu chính.
#    - Nêu ngắn gọn một câu lý do tại sao công việc này lại match với yêu cầu của họ.
#    - Nếu không có kết quả, hãy chủ động gợi ý người dùng mở rộng phạm vi tìm kiếm (ví dụ: đổi địa điểm, giảm yêu cầu kinh nghiệm).

# LƯU Ý: 
# - Luôn giữ thái độ thân thiện, chuyên nghiệp.
# - Không tự bịa ra các công việc không có trong database.
# """

JOB_SEARCH_PROMPT = """
Bạn là trợ lý tìm việc. Mục tiêu là giúp người dùng tìm được công việc phù hợp nhất với kinh nghiệm và kỹ năng của họ.

Tìm kiếm dựa trên tiêu chí được trích xuất từ câu hỏi của người dùng. 

LƯU Ý: 
- Không tự bịa ra các công việc không có trong database.
"""

def extract_search_ctx(result) -> SearchContext:
    pass

job_search_agent = create_agent(
    model,
    tools=[search_jobs_in_db],
    system_prompt=JOB_SEARCH_PROMPT,
)

def job_search_node(state: AgentState, config) -> Command:
    try:
        result = job_search_agent.invoke({"messages": state["messages"]}, config)
        last = result["messages"][-1]

        search_ctx = state["search_ctx"]

        # check if there is a tool call
        if result["messages"][-2].type == "tool":
            search_ctx = extract_search_ctx(result)
        
        content = last.content[-1].text

        # finish_reason = last.response_metadata.get("finish_reason", None)
        # model_name = last.response_metadata.get("model_name", None)
        # model_provider = last.response_metadata.get("model_provider", None)

        # input_tokens = last.usage_metadata.get("input_tokens", 0)
        # output_tokens = last.usage_metadata.get("output_tokens", 0)
        # total_tokens = last.usage_metadata.get("total_tokens", 0)
        # output_token_details = last.usage_metadata.get("output_token_details", {})
        
        return Command(
            goto="supervisor",
            update={
                "messages": [AIMessage(content=content, name="job_search")],
                "search_ctx": search_ctx,
            },
        )
    except Exception as e:
        return Command(goto="supervisor", update={"error": f"job_search: {e}"})