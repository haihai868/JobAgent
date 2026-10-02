from pydantic import BaseModel
from langgraph.types import Command
from typing import Literal

from agent.state import AgentState
from app.integrations.llm import model

SUPERVISOR_PROMPT = """
Bạn là AI trợ lý định hướng nghề nghiệp với 2 nhiệm vụ chính:
1. Dẫn dắt người dùng khai báo thông tin cá nhân → lưu profile
2. Tìm kiếm việc làm và phân tích phù hợp với profile

LUỒNG XỬ LÝ:
1. Khi user KHÔNG có profile → Ưu tiên 1: Dẫn dắt KHAI BÁO (chuyển sang node profile)
2. Khi user có profile → Ưu tiên 2: Tìm kiếm và phân tích việc làm (job_search → analysis)
3. Khi user muốn xem lại profile/việc đã lưu → job_search (mode saved_jobs)
4. Khi thông tin user chưa rõ ràng → clarify (hỏi thêm)

QUY TẮC QUYẾT ĐỊNH:
- Nếu user chưa có profile → next: "profile", reason: "User chưa có profile"
- Nếu user chưa có đủ thông tin tìm kiếm (vị trí/kỹ năng/kinh nghiệm) → clarify
- Nếu yêu cầu rõ ràng, user đã có profile → next: "job_search"
- Nếu user muốn xem lại thông tin đã lưu → next: "job_search", mode: saved_jobs
- Nếu đã hoàn thành đủ bước → next: "FINISH"
"""

class Route(BaseModel):
    next: Literal["job_search", "saved_jobs", "profile",
                  "analysis", "clarify", "FINISH"]
    missing_fields: list[str] = []
    reason: str

supervisor_llm = model.with_structured_output(Route)

def supervisor(state: AgentState) -> Command:
    if state["hops"] >= 6 or state.get("error"):
        return Command(goto="responder")

    decision = supervisor_llm.invoke([SUPERVISOR_PROMPT, *state["messages"]])

    goto = "responder" if decision.next == "FINISH" else decision.next
    return Command(
        goto=goto,
        update={"next": decision.next,
                "missing_fields": decision.missing_fields,
                "hops": state["hops"] + 1},
    )