from typing import Literal, Optional, TypedDict
from pydantic import BaseModel, Field

# ---------- Output của LLM ----------
class RequirementCheck(BaseModel):
    requirement: str                                  # copy nguyên từ danh sách yêu cầu đưa vào
    importance: Literal["required", "nice_to_have"]
    status: Literal["met", "partial", "missing"]
    evidence: str = Field(description="Trích ngắn từ CV/profile chứng minh. Rỗng nếu missing.")
    suggestion: str = Field(default="", description="Gợi ý bổ sung, chỉ khi partial/missing.")

class JudgeOutput(BaseModel):
    checks: list[RequirementCheck]
    experience_fit: Literal["low", "medium", "high"]
    summary: str = Field(description="2-3 câu nhận xét tổng quan, bám vào checks.")

# ---------- Kết quả cuối (sau khi code tính điểm) ----------
class MatchResult(BaseModel):
    job_id: int
    job_title: str
    score: int                      # 0-100, do code tính
    checks: list[RequirementCheck]
    experience_fit: str
    summary: str

# ---------- State nội bộ của subgraph ----------
class AnalysisState(TypedDict, total=False):
    user_id: int
    job_id: Optional[int]
    mode: Literal["match", "gap", "both"]

    candidate: dict
    job: dict

    judge: JudgeOutput
    result: MatchResult
    missing_fields: list[str]
    error: Optional[str]
    output_text: str