import uuid
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class MatchAnalysisRequest(BaseModel):
    job_id: uuid.UUID = Field(..., description="UUID of the job to analyze against profile")


class SkillGapAnalysisRequest(BaseModel):
    job_id: uuid.UUID = Field(..., description="UUID of the job to analyze skill gaps for")


class JobComparisonRequest(BaseModel):
    job_ids: List[uuid.UUID] = Field(..., min_length=2, max_length=5, description="List of 2 to 5 job UUIDs to compare")


class ProjectEvidenceItem(BaseModel):
    source_type: str = Field(..., description="'project' hoặc 'experience'")
    source_name: str = Field(..., description="Tên dự án hoặc 'Chức danh @ Công ty'")
    matched_skills: List[str] = Field(default_factory=list, description="Các kỹ năng khớp với JD xuất hiện trong mục này")
    jd_requirement: str = Field(..., description="Yêu cầu tương ứng trong JD")
    alignment_explanation: str = Field(..., description="Giải thích cách dự án/kinh nghiệm này đáp ứng bài toán của JD")


class StructuredMatchInsight(BaseModel):
    """Schema dùng cho LLM with_structured_output ở Tầng 2 của analyze_match."""
    strengths: List[str]
    skill_gaps: List[str]
    advice: str
    evidence_mappings: List[ProjectEvidenceItem] = Field(default_factory=list)
    interview_talking_points: List[str] = Field(default_factory=list)


class MatchAnalysisResponse(BaseModel):
    job_id: uuid.UUID
    job_title: str
    company: str
    location: Optional[str] = None
    score: int = Field(..., ge=0, le=100, description="Match score from 0 to 100")
    fit_level: str
    matched_skills: List[str]
    missing_skills: List[str]
    strengths: List[str]
    skill_gaps: List[str]
    advice: str
    evidence_mappings: List[ProjectEvidenceItem] = Field(default_factory=list)
    interview_talking_points: List[str] = Field(default_factory=list)
    analysis_tier: str = Field(
        default="hybrid_deterministic",
        description="'hybrid_llm' hoặc 'hybrid_deterministic'"
    )


class SkillGapItem(BaseModel):
    skill: str
    importance: str  # Critical, Important, Nice-to-have
    reason: str
    recommendation: str
    existing_foundation: List[str] = Field(
        default_factory=list,
        description="Kỹ năng ứng viên đã có làm nền tảng bắc cầu"
    )
    bridge_strategy: Optional[str] = Field(
        None,
        description="Chiến lược học bắc cầu từ kỹ năng đã biết sang kỹ năng thiếu"
    )
    project_upgrade_suggestion: Optional[str] = Field(
        None,
        description="Gợi ý nâng cấp dự án hiện tại bằng kỹ năng này"
    )


class StructuredGapBridgeItem(BaseModel):
    skill: str
    reason: str
    recommendation: str
    existing_foundation: List[str] = Field(default_factory=list)
    bridge_strategy: str
    project_upgrade_suggestion: str


class StructuredSkillGapInsight(BaseModel):
    """Schema dùng cho LLM with_structured_output ở Tầng 2 của analyze_skill_gap."""
    bridge_items: List[StructuredGapBridgeItem] = Field(default_factory=list)
    capstone_project_idea: str
    action_plan: List[str] = Field(default_factory=list)


class SkillGapAnalysisResponse(BaseModel):
    job_id: uuid.UUID
    job_title: str
    company: str
    overall_score: int
    readiness_timeline: str
    critical_gaps: List[SkillGapItem]
    important_gaps: List[SkillGapItem]
    nice_to_have_gaps: List[SkillGapItem]
    action_plan: List[str]
    capstone_project_idea: Optional[str] = Field(
        None,
        description="Ý tưởng nâng cấp dự án thực tế trong hồ sơ để lấp đầy các lỗ hổng kỹ năng"
    )
    analysis_tier: str = Field(default="hybrid_deterministic")


class CareerTradeoffInsight(BaseModel):
    best_immediate_fit_job_id: uuid.UUID
    best_immediate_fit_title: str
    best_immediate_fit_reason: str
    best_long_term_growth_job_id: uuid.UUID
    best_long_term_growth_title: str
    best_long_term_growth_reason: str
    application_strategy: List[str] = Field(default_factory=list)


class StructuredComparisonInsight(BaseModel):
    """Schema dùng cho LLM with_structured_output ở Tầng 2 của compare_multiple_jobs."""
    best_immediate_fit_reason: str
    best_long_term_growth_reason: str
    application_strategy: List[str] = Field(default_factory=list)
    summary_advice: str


class JobComparisonItem(BaseModel):
    rank: int
    job_id: uuid.UUID
    job_title: str
    company: str
    location: Optional[str] = None
    employment_type: Optional[str] = None
    is_remote: bool = False
    score: int
    fit_level: str
    key_strengths: List[str]
    key_gaps: List[str]
    growth_skills: List[str] = Field(
        default_factory=list,
        description="Kỹ năng ưu tiên và kỹ năng thiếu có thể bắc cầu để mở rộng năng lực"
    )
    immediate_win_probability: str = Field(default="Trung bình")
    career_leverage_note: Optional[str] = None


class JobComparisonResponse(BaseModel):
    total_jobs: int
    best_choice: JobComparisonItem
    ranking: List[JobComparisonItem]
    summary_advice: str
    tradeoff_analysis: Optional[CareerTradeoffInsight] = None
    analysis_tier: str = Field(default="hybrid_deterministic")


class CVDraftRequest(BaseModel):
    target_job_id: Optional[uuid.UUID] = Field(None, description="Optional UUID of target job to tailor CV for")
    natural_language_input: Optional[str] = Field(None, description="Natural language description of skills, experiences, and background")
    language: Optional[str] = Field("vi", description="Language for generated CV: 'vi' or 'en'")


class ATSComplianceBreakdown(BaseModel):
    structure_score: int = Field(..., ge=0, le=30, description="Điểm cấu trúc & parser-safe (tối đa 30)")
    keyword_coverage_score: int = Field(..., ge=0, le=40, description="Điểm phủ từ khóa hợp lệ (tối đa 40)")
    star_action_score: int = Field(..., ge=0, le=20, description="Điểm mô tả XYZ/STAR & Action Verb (tối đa 20)")
    zero_hallucination_score: int = Field(..., ge=0, le=10, description="Điểm trung thực không bịa đặt (tối đa 10)")


class ATSComplianceReport(BaseModel):
    overall_ats_score: int = Field(..., ge=0, le=100, description="Tổng điểm chuẩn ATS (0-100)")
    keyword_coverage_pct: float = Field(..., ge=0.0, le=100.0, description="Tỷ lệ % từ khóa JD hợp lệ đã xuất hiện trong CV")
    matched_keywords_count: int = Field(default=0, ge=0)
    total_jd_keywords_count: int = Field(default=0, ge=0)
    format_safety_passed: bool = Field(default=True, description="True nếu 0 emoji header, 0 bảng đa cột, đúng chuẩn Section Header")
    zero_hallucination_passed: bool = Field(default=True, description="True nếu không có kỹ năng/dự án ngoài Profile + NL")
    emoji_count_in_headers: int = Field(default=0, ge=0)
    table_detected: bool = Field(default=False)
    violations: List[str] = Field(default_factory=list, description="Danh sách lỗi ATS hoặc cảnh báo cần sửa")
    breakdown: ATSComplianceBreakdown


class StructuredCVExperienceRewrite(BaseModel):
    anchor_index: int = Field(..., ge=0, description="Chỉ số phần tử gốc trong profile.experiences")
    bullets: List[str] = Field(default_factory=list, description="2-4 gạch đầu dòng theo công thức XYZ/STAR, dùng [X]% nếu thiếu số liệu")


class StructuredCVProjectRewrite(BaseModel):
    anchor_index: int = Field(..., ge=0, description="Chỉ số phần tử gốc trong profile.projects")
    bullets: List[str] = Field(default_factory=list, description="2-3 gạch đầu dòng theo công thức XYZ/STAR, không bịa công nghệ ngoài dự án/hồ sơ")


class StructuredCVDraft(BaseModel):
    """Schema dùng cho LLM with_structured_output ở Tầng 2 của generate_cv_draft."""
    professional_summary: str = Field(..., description="Đoạn tóm tắt 2-4 câu bám sát kinh nghiệm/kỹ năng có thật")
    rewritten_experiences: List[StructuredCVExperienceRewrite] = Field(default_factory=list)
    rewritten_projects: List[StructuredCVProjectRewrite] = Field(default_factory=list)
    tailoring_highlights: List[str] = Field(default_factory=list)


class CVDraftResponse(BaseModel):
    title: str
    markdown_content: str
    target_job_title: Optional[str] = None
    target_company: Optional[str] = None
    highlights: List[str]
    structured_data: Optional[Dict[str, Any]] = None
    ats_compliance_report: Optional[ATSComplianceReport] = None
    missing_keywords_warnings: List[str] = Field(default_factory=list)
    transferable_skills: List[str] = Field(default_factory=list)
    analysis_tier: str = Field(
        default="hybrid_deterministic",
        description="'hybrid_llm' hoặc 'hybrid_deterministic'",
    )

