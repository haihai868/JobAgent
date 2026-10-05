from langchain.agents import create_agent

from agent.tools.search_job import search_jobs_in_db, search_jobs_in_internet
from app.integrations.llm.llm import model


JOB_SEARCH_PROMPT = """
Bạn là trợ lý tìm việc. Mục tiêu là giúp người dùng tìm được công việc phù hợp nhất với kinh nghiệm và kỹ năng của họ.

Tìm kiếm dựa trên tiêu chí được trích xuất từ câu hỏi của người dùng. 

LƯU Ý: 
- Không tự bịa ra các công việc không có trong database.
"""

job_search_agent = create_agent(
    model,
    tools=[search_jobs_in_db],
    system_prompt=JOB_SEARCH_PROMPT,
)

result = job_search_agent.invoke({
    "messages": [
        {"role": "user", "content": "Tìm cho tôi 1 job front-end developer"}
    ]
})

print(type(result))
print(result)