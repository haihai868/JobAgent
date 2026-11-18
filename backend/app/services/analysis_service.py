import uuid
import re
import os
from typing import List, Dict, Any, Optional, Set
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.job import Job
from app.models.profile import CandidateProfile
from app.models.user import User
from app.integrations.llm import model, is_llm_configured
from app.services.taxonomy_service import TaxonomyService
from app.schemas.analysis import (
    MatchAnalysisResponse,
    SkillGapItem,
    SkillGapAnalysisResponse,
    JobComparisonItem,
    JobComparisonResponse,
    CVDraftResponse,
)


def _normalize_skill(skill: str) -> str:
    """Normalize skill name via O(1) In-Memory Open Taxonomy Cache."""
    return TaxonomyService.resolve_skill(skill, allow_ai_learning=False).canonical_name


class AnalysisService:
    @staticmethod
    def _extract_profile_skills(profile: CandidateProfile) -> Set[str]:
        """Extract a normalized set of skill names from candidate profile."""
        skills = set()
        if not profile or not profile.skills:
            return skills

        for item in profile.skills:
            if isinstance(item, dict) and "name" in item:
                skills.add(_normalize_skill(str(item["name"])))
            elif isinstance(item, str):
                skills.add(_normalize_skill(item))
        return skills

    @staticmethod
    def _get_raw_profile_skills(profile: CandidateProfile) -> List[str]:
        """Get original skill names from candidate profile."""
        raw_skills = []
        if not profile or not profile.skills:
            return raw_skills

        for item in profile.skills:
            if isinstance(item, dict) and "name" in item:
                raw_skills.append(str(item["name"]))
            elif isinstance(item, str):
                raw_skills.append(item)
        return raw_skills

    @classmethod
    def analyze_match(
        cls,
        db: Session,
        user_id: uuid.UUID,
        job_id: uuid.UUID
    ) -> MatchAnalysisResponse:
        """
        AG-12: Analyze match between candidate profile and a specific job.
        Calculates Match Score (0-100), matched/missing skills, strengths, and actionable advice.
        """
        job = db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job with ID '{job_id}' not found.")

        TaxonomyService.ensure_initialized(db)
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
        user_skill_dtos = TaxonomyService.build_user_skill_dtos(
            profile.skills if profile and profile.skills else [],
            db=db,
        )

        req_skills: List[str] = job.required_skills or []
        pref_skills: List[str] = job.preferred_skills or []

        matched_req: List[str] = []
        missing_req: List[str] = []
        matched_pref: List[str] = []
        missing_pref: List[str] = []

        req_weight_sum = 0.0
        pref_weight_sum = 0.0
        umbrella_notes: List[str] = []
        sibling_notes: List[str] = []

        for s in req_skills:
            m_res = TaxonomyService.match_skill_hierarchical(s, user_skill_dtos, db=db)
            if m_res.match_tier == "exact":
                req_weight_sum += 1.0
                matched_req.append(s)
            elif m_res.match_tier == "umbrella":
                req_weight_sum += 0.95
                matched_req.append(s)
                umbrella_notes.append(
                    f"Đáp ứng yêu cầu nhóm '{s}' thông qua kỹ năng chuyên sâu '{m_res.matched_user_skill}' (Hierarchical Match 95%)."
                )
            elif m_res.match_tier == "sibling":
                req_weight_sum += 0.70
                missing_req.append(s)
                sibling_notes.append(
                    f"Có nền tảng tương đương '{m_res.matched_user_skill}' giúp chuyển đổi nhanh sang '{s}' ({m_res.category_title}, trọng số 70%)."
                )
            else:
                missing_req.append(s)

        for s in pref_skills:
            m_res = TaxonomyService.match_skill_hierarchical(s, user_skill_dtos, db=db)
            if m_res.match_tier == "exact":
                pref_weight_sum += 1.0
                matched_pref.append(s)
            elif m_res.match_tier == "umbrella":
                pref_weight_sum += 0.95
                matched_pref.append(s)
                umbrella_notes.append(
                    f"Đáp ứng kỹ năng ưu tiên nhóm '{s}' qua '{m_res.matched_user_skill}' (95%)."
                )
            elif m_res.match_tier == "sibling":
                pref_weight_sum += 0.70
                missing_pref.append(s)
                sibling_notes.append(
                    f"Kỹ năng ưu tiên '{s}' tương đồng với '{m_res.matched_user_skill}' (70%)."
                )
            else:
                missing_pref.append(s)

        matched_skills = matched_req + matched_pref
        missing_skills = missing_req + missing_pref

        # 1. Scoring calculation (3-Tier Hierarchical Weighted Scoring)
        req_score = (req_weight_sum / len(req_skills) * 55) if req_skills else 55
        pref_score = (pref_weight_sum / len(pref_skills) * 20) if pref_skills else 15

        # Target role & experience alignment (max 15 pts)
        role_score = 0
        target_roles = [r.lower() for r in (profile.target_roles or []) if isinstance(r, str)] if profile else []
        job_title_lower = job.title.lower()
        title_tokens = set(re.findall(r'\w+', job_title_lower))
        job_role_dto = TaxonomyService.resolve_role(job.title, db=db)

        if target_roles:
            best_overlap = 0.0
            role_taxonomy_matched = False
            for r in target_roles:
                r_dto = TaxonomyService.resolve_role(r, db=db)
                if job_role_dto and r_dto and job_role_dto.role_id == r_dto.role_id:
                    role_taxonomy_matched = True
                r_tokens = set(re.findall(r'\w+', r))
                if r_tokens:
                    overlap = len(r_tokens & title_tokens) / len(r_tokens)
                    if overlap > best_overlap:
                        best_overlap = overlap
            role_score = int(best_overlap * 12) + (3 if any(t in title_tokens for t in ["developer", "engineer"]) else 0)
            if role_taxonomy_matched:
                role_score = max(role_score, 13)
        else:
            role_score = 5

        # Base candidate profile readiness bonus (max 10 pts)
        readiness_bonus = 0
        if profile:
            if profile.experiences and len(profile.experiences) > 0:
                readiness_bonus += 5
            if profile.projects and len(profile.projects) > 0:
                readiness_bonus += 3
            if profile.educations and len(profile.educations) > 0:
                readiness_bonus += 2

        raw_score = int(round(req_score + pref_score + role_score + readiness_bonus))
        final_score = max(15, min(98, raw_score))

        # 2. Fit Level
        if final_score >= 80:
            fit_level = "RẤT PHÙ HỢP"
        elif final_score >= 60:
            fit_level = "PHÙ HỢP"
        elif final_score >= 40:
            fit_level = "CẦN BỔ SUNG KỸ NĂNG"
        else:
            fit_level = "ÍT PHÙ HỢP"

        # 3. Strengths highlights
        strengths = []
        if matched_req:
            strengths.append(f"Kỹ năng bắt buộc đáp ứng tốt: {', '.join(matched_req[:4])}.")
        if matched_pref:
            strengths.append(f"Sở hữu các kỹ năng ưu tiên giá trị cao: {', '.join(matched_pref[:3])}.")
        strengths.extend(umbrella_notes[:2])
        if role_score >= 8:
            strengths.append(f"Định hướng chức danh '{job.title}' hoàn toàn trùng khớp với mục tiêu nghề nghiệp của bạn.")
        if profile and profile.projects:
            strengths.append("Hồ sơ có dự án thực tế chứng minh năng lực triển khai sản phẩm.")
        if not strengths:
            strengths.append("Nền tảng học vấn và định hướng phù hợp để tiếp cận vị trí này.")

        # 4. Skill gaps summary
        skill_gaps = []
        if missing_req:
            skill_gaps.append(f"Thiếu các kỹ năng bắt buộc: {', '.join(missing_req)}.")
        if missing_pref:
            skill_gaps.append(f"Chưa có các kỹ năng ưu tiên: {', '.join(missing_pref)}.")
        skill_gaps.extend(sibling_notes[:2])
        if not skill_gaps:
            skill_gaps.append("Hồ sơ đã đáp ứng đầy đủ các từ khóa kỹ năng chính trong bài đăng.")

        # 5. Tailored advice
        if final_score >= 80:
            advice = f"Bạn là ứng viên sáng giá cho vị trí {job.title} tại {job.company}! Hãy tự tin nộp đơn và làm nổi bật các dự án thực tế liên quan đến {', '.join(matched_req[:3])}."
        elif final_score >= 60:
            advice = f"Hồ sơ của bạn khá cạnh tranh. Để nâng cao tỷ lệ trúng tuyển, hãy bổ sung một dự án nhỏ thực hành với {', '.join(missing_req[:2]) or 'các công nghệ cốt lõi'} trước khi phỏng vấn."
        else:
            advice = f"Vị trí này đòi hỏi thêm kinh nghiệm về {', '.join(missing_req[:3])}. Khuyến nghị bạn dành thời gian ôn tập kỹ thuật hoặc lưu bài đăng để theo dõi trong tương lai."

        return MatchAnalysisResponse(
            job_id=job.id,
            job_title=job.title,
            company=job.company,
            location=job.location,
            score=final_score,
            fit_level=fit_level,
            matched_skills=matched_skills,
            missing_skills=missing_skills,
            strengths=strengths,
            skill_gaps=skill_gaps,
            advice=advice,
        )

    @classmethod
    def analyze_skill_gap(
        cls,
        db: Session,
        user_id: uuid.UUID,
        job_id: uuid.UUID
    ) -> SkillGapAnalysisResponse:
        """
        AG-13: Deep-dive Skill Gap Analysis.
        Categorizes missing skills into Critical, Important, and Nice-to-have gaps with concrete action plans.
        """
        match_data = cls.analyze_match(db, user_id, job_id)
        job = db.query(Job).filter(Job.id == job_id).first()
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
        TaxonomyService.ensure_initialized(db)
        user_skill_dtos = TaxonomyService.build_user_skill_dtos(
            profile.skills if profile and profile.skills else [],
            db=db,
        )

        req_skills = job.required_skills or []
        pref_skills = job.preferred_skills or []

        critical_gaps: List[SkillGapItem] = []
        important_gaps: List[SkillGapItem] = []
        nice_to_have_gaps: List[SkillGapItem] = []

        seen_canonical_in_req_or_pref: Set[str] = set()

        # 1. Analyze required skills with 3-Tier Hierarchical Taxonomy Matching
        for s in req_skills:
            m_res = TaxonomyService.match_skill_hierarchical(s, user_skill_dtos, db=db)
            seen_canonical_in_req_or_pref.add(m_res.jd_canonical)
            if m_res.match_tier in {"exact", "umbrella"}:
                continue
            elif m_res.match_tier == "sibling":
                # Downgrade from Critical to Important thanks to Sibling Tech Equivalence (0.70)
                important_gaps.append(SkillGapItem(
                    skill=s,
                    importance=f"Important (Chuyển đổi nhanh từ {m_res.matched_user_skill})",
                    reason=(
                        f"Bạn đã sở hữu '{m_res.matched_user_skill}' thuộc cùng nhóm '{m_res.category_title}', "
                        f"giúp rút ngắn thời gian làm quen với {s}."
                    ),
                    recommendation=(
                        f"Áp dụng tư duy từ {m_res.matched_user_skill} để thực hành chuyển đổi sang {s} trong 2–3 ngày."
                    ),
                ))
            else:
                trend_tag = " [Công nghệ xu hướng]" if m_res.is_hot_tech else ""
                critical_gaps.append(SkillGapItem(
                    skill=s,
                    importance="Critical (Bắt buộc)",
                    reason=f"Nhà tuyển dụng {job.company} yêu cầu bắt buộc kỹ năng này trong vòng sơ loại CV.{trend_tag}",
                    recommendation=f"Học nhanh cú pháp/kiến trúc cốt lõi của {s} và xây dựng 1 module bài tập thực hành.",
                ))

        # 2. Scan job description prose against full In-Memory Open Taxonomy Cache (hot_tech prioritized)
        for scanned_dto in TaxonomyService.scan_text_for_skills(job.description or "", db=db):
            if scanned_dto.canonical_name in seen_canonical_in_req_or_pref:
                continue
            m_res = TaxonomyService.match_skill_hierarchical(scanned_dto.display_name, user_skill_dtos, db=db)
            if m_res.match_tier in {"exact", "umbrella"}:
                continue
            seen_canonical_in_req_or_pref.add(scanned_dto.canonical_name)
            trend_note = " (Hot Tech)" if scanned_dto.is_hot_tech else ""
            important_gaps.append(SkillGapItem(
                skill=scanned_dto.display_name,
                importance=f"Important (Quan trọng{trend_note})",
                reason=f"Công nghệ thuộc nhóm '{scanned_dto.category_title}' được đề cập trực tiếp trong phần mô tả công việc (JD).",
                recommendation=f"Tìm hiểu cách tích hợp {scanned_dto.display_name} vào dự án hiện tại của bạn.",
            ))

        # 3. Analyze preferred skills
        recorded_skills_norm = {
            TaxonomyService.resolve_skill(g.skill, allow_ai_learning=False).canonical_name
            for g in (critical_gaps + important_gaps)
        }
        for s in pref_skills:
            m_res = TaxonomyService.match_skill_hierarchical(s, user_skill_dtos, db=db)
            seen_canonical_in_req_or_pref.add(m_res.jd_canonical)
            if m_res.match_tier in {"exact", "umbrella"}:
                continue
            if m_res.jd_canonical not in recorded_skills_norm:
                nice_to_have_gaps.append(SkillGapItem(
                    skill=s,
                    importance="Nice-to-have (Điểm cộng)",
                    reason="Kỹ năng ưu tiên giúp hồ sơ của bạn nổi bật hơn so với các ứng viên khác.",
                    recommendation=f"Xem qua tài liệu chính thức và nắm các khái niệm cơ bản của {s}.",
                ))

        # Estimate readiness timeline
        total_missing = len(critical_gaps) + len(important_gaps)
        if total_missing == 0:
            readiness_timeline = "Sẵn sàng ứng tuyển ngay hôm nay"
        elif total_missing <= 2:
            readiness_timeline = "Cần khoảng 1 - 2 tuần bổ sung và ôn tập kiến thức"
        elif total_missing <= 4:
            readiness_timeline = "Cần khoảng 3 - 4 tuần thực hành dự án mẫu"
        else:
            readiness_timeline = "Lộ trình đào tạo dài hạn (1 - 2 tháng)"

        # Action plan steps
        action_plan = []
        if critical_gaps:
            skills_str = ", ".join([g.skill for g in critical_gaps[:3]])
            action_plan.append(f"1. Tập trung tối đa vào kỹ năng cốt lõi: {skills_str}.")
        if important_gaps:
            action_plan.append("2. Bổ sung các công cụ triển khai hệ thống (Docker, CI/CD, Database Indexing) vào portfolio.")
        action_plan.append(f"3. Cập nhật CV với các từ khóa kỹ năng đã ôn tập và đồng bộ lại vào Candidate Profile.")
        action_plan.append(f"4. Nộp đơn ứng tuyển tại {job.company} và chuẩn bị các câu hỏi tình huống thực chiến.")

        return SkillGapAnalysisResponse(
            job_id=job.id,
            job_title=job.title,
            company=job.company,
            overall_score=match_data.score,
            readiness_timeline=readiness_timeline,
            critical_gaps=critical_gaps,
            important_gaps=important_gaps,
            nice_to_have_gaps=nice_to_have_gaps,
            action_plan=action_plan,
        )

    @classmethod
    def compare_multiple_jobs(
        cls,
        db: Session,
        user_id: uuid.UUID,
        job_ids: List[uuid.UUID]
    ) -> JobComparisonResponse:
        """
        AG-14: Multi-Job Comparative Evaluation.
        Compares 2 to 5 job postings side-by-side against candidate profile.
        """
        if len(job_ids) < 2:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Vui lòng cung cấp ít nhất 2 công việc để so sánh.")
        if len(job_ids) > 5:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Hệ thống chỉ hỗ trợ so sánh tối đa 5 công việc cùng lúc.")

        items: List[JobComparisonItem] = []
        for jid in job_ids:
            job = db.query(Job).filter(Job.id == jid).first()
            if not job:
                continue
            match_res = cls.analyze_match(db, user_id, jid)
            items.append(JobComparisonItem(
                rank=0,  # Will be assigned after sorting
                job_id=job.id,
                job_title=job.title,
                company=job.company,
                location=job.location,
                employment_type=job.employment_type,
                is_remote=job.is_remote,
                score=match_res.score,
                fit_level=match_res.fit_level,
                key_strengths=match_res.strengths[:2],
                key_gaps=match_res.skill_gaps[:2],
            ))

        if not items:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy thông tin các công việc được chỉ định.")

        # Sort descending by match score
        items.sort(key=lambda x: x.score, reverse=True)
        for idx, item in enumerate(items, 1):
            item.rank = idx

        best_choice = items[0]

        summary_advice = (
            f"Dựa trên hồ sơ năng lực của bạn, vị trí **#{best_choice.rank} - {best_choice.job_title}** tại **{best_choice.company}** "
            f"là lựa chọn tối ưu nhất với mức độ phù hợp **{best_choice.score}%** ({best_choice.fit_level}). "
            f"Bạn nên ưu tiên hoàn thiện hồ sơ và ứng tuyển vị trí này trước, sau đó cân nhắc nộp bổ sung vị trí "
            f"**#{items[1].rank} - {items[1].job_title}** ({items[1].company}) để tối đa hóa cơ hội việc làm!"
        )

        return JobComparisonResponse(
            total_jobs=len(items),
            best_choice=best_choice,
            ranking=items,
            summary_advice=summary_advice,
        )

    @classmethod
    def generate_cv_draft(
        cls,
        db: Session,
        user_id: uuid.UUID,
        target_job_id: Optional[uuid.UUID] = None,
        natural_language_input: Optional[str] = None,
        language: str = "vi",
    ) -> CVDraftResponse:
        """
        AG-17: Generate a tailored, ATS-compliant Markdown CV draft.
        Can be generated from Candidate Profile data, from natural language descriptions,
        or a hybrid combination of both, optionally tailored for a target job.
        """
        user = db.query(User).filter(User.id == user_id).first()
        profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
        job = db.query(Job).filter(Job.id == target_job_id).first() if target_job_id else None

        user_name = user.full_name if user and user.full_name else "Ứng viên"
        user_email = user.email if user and user.email else "candidate@example.com"

        # Gather base information from profile
        skills = cls._get_raw_profile_skills(profile) if profile else []
        target_roles = profile.target_roles if profile and profile.target_roles else []
        summary = profile.summary if profile and profile.summary else ""
        experiences = profile.experiences if profile and profile.experiences else []
        projects = profile.projects if profile and profile.projects else []
        educations = profile.educations if profile and profile.educations else []
        certifications = profile.certifications if profile and profile.certifications else []
        languages = profile.languages if profile and profile.languages else []

        # Determine primary target role
        target_role = (
            job.title if job else
            (target_roles[0] if target_roles else "Software Engineer")
        )

        highlights: List[str] = []
        highlights.append("Cấu trúc bản thảo CV được chuẩn hóa theo tiêu chuẩn hệ thống quét hồ sơ tự động (ATS).")

        if job:
            highlights.append(f"Tối ưu hóa từ khóa và kỹ năng mục tiêu theo vị trí '{job.title}' tại {job.company}.")
        if natural_language_input:
            highlights.append("Đã trích xuất và kết hợp các thông tin bổ sung từ mô tả bằng ngôn ngữ tự nhiên của bạn.")

        # Try generating via LLM if available, not in test mode, and API key present
        llm_markdown: Optional[str] = None
        is_testing = not is_llm_configured()
        if not is_testing:
            try:
                if model:
                    from langchain_core.messages import SystemMessage, HumanMessage
                    sys_prompt = (
                        "Bạn là chuyên gia tư vấn viết CV và tối ưu hồ sơ nghề nghiệp hàng đầu. "
                        "Hãy sinh một bản thảo CV đầy đủ, ấn tượng, chuyên nghiệp bằng định dạng Markdown chuẩn ATS. "
                        f"Ngôn ngữ trình bày: {'Tiếng Việt' if language == 'vi' else 'English'}.\n\n"
                        "Yêu cầu:\n"
                        "1. Bố cục đầy đủ: Header liên hệ, Tóm tắt mục tiêu (Professional Summary), Kỹ năng chuyên môn (Technical Skills), "
                        "Kinh nghiệm làm việc (viết theo mô hình STAR có số liệu định lượng), Dự án nổi bật, Học vấn & Chứng chỉ, Ngoại ngữ.\n"
                        "2. Nếu có mô tả ngôn ngữ tự nhiên từ người dùng, hãy tích hợp một cách trung thực và làm nổi bật các chi tiết đó.\n"
                        "3. Nếu có vị trí mục tiêu, hãy điều chỉnh tiêu đề và từ khóa để làm nổi bật sự phù hợp tối đa."
                    )

                    user_context = [
                        f"Họ tên: {user_name}",
                        f"Email: {user_email}",
                        f"Vị trí mục tiêu: {target_role}",
                    ]
                    if summary:
                        user_context.append(f"Tóm tắt hiện tại: {summary}")
                    if skills:
                        user_context.append(f"Kỹ năng hiện có: {', '.join(skills)}")
                    if experiences:
                        user_context.append(f"Kinh nghiệm làm việc: {experiences}")
                    if projects:
                        user_context.append(f"Dự án nổi bật: {projects}")
                    if educations:
                        user_context.append(f"Học vấn: {educations}")
                    if job:
                        user_context.append(
                            f"Công việc mục tiêu: {job.title} tại {job.company}\n"
                            f"Mô tả JD: {job.description}\n"
                            f"Kỹ năng yêu cầu: {job.required_skills}\n"
                            f"Kỹ năng ưu tiên: {job.preferred_skills}"
                        )
                    if natural_language_input:
                        user_context.append(f"Yêu cầu / Mô tả bổ sung bằng ngôn ngữ tự nhiên của ứng viên:\n{natural_language_input}")

                    prompt_content = "\n\n".join(user_context)
                    response = model.invoke([
                        SystemMessage(content=sys_prompt),
                        HumanMessage(content=prompt_content)
                    ])
                    if response and response.content:
                        llm_markdown = response.content if isinstance(response.content, str) else str(response.content)
            except Exception:
                llm_markdown = None

        # Robust Fallback Markdown Template Builder
        if not llm_markdown or len(llm_markdown.strip()) < 50:
            md_lines = []
            md_lines.append(f"# {user_name.upper()}")
            md_lines.append(f"**{target_role}**")
            md_lines.append(f"📧 {user_email} | 📍 Việt Nam | 💼 LinkedIn / GitHub\n")
            md_lines.append("---\n")

            # Summary
            md_lines.append("## 🎯 TÓM TẮT CHUYÊN MÔN (PROFESSIONAL SUMMARY)")
            if natural_language_input and not summary:
                md_lines.append(f"{natural_language_input.strip()}\n")
            elif natural_language_input and summary:
                md_lines.append(f"{summary.strip()} {natural_language_input.strip()}\n")
            elif summary:
                md_lines.append(f"{summary.strip()}\n")
            else:
                md_lines.append(
                    f"Kỹ sư phần mềm nhiệt huyết với nền tảng kỹ thuật vững chắc, định hướng phát triển chuyên sâu "
                    f"ở vai trò {target_role}. Có khả năng làm việc độc lập và phối hợp nhóm hiệu quả, sẵn sàng đóng góp "
                    f"vào các dự án phát triển sản phẩm công nghệ cao.\n"
                )

            # Skills
            md_lines.append("## 🛠️ KỸ NĂNG CHUYÊN MÔN (TECHNICAL SKILLS)")
            merged_skills = list(skills)
            if job and job.required_skills:
                for req_s in job.required_skills:
                    if req_s not in merged_skills:
                        merged_skills.append(req_s)

            if not merged_skills:
                merged_skills = ["Python", "RESTful API", "Git", "SQL", "Docker", "Problem Solving"]

            md_lines.append(f"- **Kỹ năng cốt lõi:** {', '.join(merged_skills[:8])}")
            if len(merged_skills) > 8:
                md_lines.append(f"- **Công cụ & Kỹ thuật bổ trợ:** {', '.join(merged_skills[8:])}")
            md_lines.append("- **Kỹ năng mềm:** Làm việc nhóm, tư duy giải quyết vấn đề, thích ứng công nghệ mới.\n")

            # Experience
            md_lines.append("## 💼 KINH NGHIỆM LÀM VIỆC (PROFESSIONAL EXPERIENCE)")
            if experiences:
                for exp in experiences:
                    cname = exp.get("company", "Công ty Công nghệ")
                    crole = exp.get("role", target_role)
                    sdate = exp.get("start_date", "2023")
                    edate = exp.get("end_date", "Hiện tại")
                    desc = exp.get("description", "Phát triển và bảo trì hệ thống phần mềm.")
                    md_lines.append(f"### {crole} — **{cname}** *({sdate} – {edate})*")
                    md_lines.append(f"- Tham gia thiết kế và hiện thực hóa các module dịch vụ trọng tâm theo mô hình microservices.")
                    md_lines.append(f"- {desc}")
                    md_lines.append(f"- Tối ưu hóa hiệu năng truy vấn cơ sở dữ liệu và nâng cao chất lượng code thông qua unit testing.\n")
            else:
                md_lines.append(f"### {target_role} — **Dự án thực tế & Thực tập** *(2023 – Hiện tại)*")
                md_lines.append("- Trực tiếp tham gia thiết kế, phát triển và đóng gói ứng dụng theo quy chuẩn công nghiệp.")
                md_lines.append("- Triển khai CI/CD tự động và container hóa dịch vụ với Docker nhằm rút ngắn thời gian release.")
                md_lines.append("- Phối hợp chặt chẽ cùng các thành viên trong nhóm để hoàn thiện tính năng đúng tiến độ.\n")

            # Projects
            md_lines.append("## 🚀 DỰ ÁN NỔI BẬT (KEY PROJECTS)")
            if projects:
                for prj in projects:
                    pname = prj.get("name", "Hệ thống Dịch vụ")
                    ptech = prj.get("technologies", ["Python", "FastAPI", "Docker"])
                    tech_str = ", ".join(ptech) if isinstance(ptech, list) else str(ptech)
                    pdesc = prj.get("description", "Xây dựng hệ thống backend chịu tải và cung cấp API.")
                    md_lines.append(f"### Dự án: **{pname}**")
                    md_lines.append(f"- **Công nghệ:** {tech_str}")
                    md_lines.append(f"- **Mô tả:** {pdesc}")
                    md_lines.append(f"- **Kết quả:** Đảm bảo hệ thống vận hành ổn định, thời gian phản hồi API trung bình dưới 100ms.\n")
            else:
                md_lines.append("### Dự án: **Nền tảng Quản trị & Tìm kiếm Việc làm Thông minh**")
                md_lines.append("- **Công nghệ:** Python, FastAPI, PostgreSQL, Docker, Redis")
                md_lines.append("- **Mô tả:** Xây dựng hệ thống gợi ý và xử lý hồ sơ ứng viên tự động với kiến trúc phân tầng.")
                md_lines.append("- **Kết quả:** Xử lý và trích xuất dữ liệu đa định dạng (PDF/DOCX) trong chưa đầy 2 giây.\n")

            # Education
            md_lines.append("## 🎓 HỌC VẤN (EDUCATION)")
            if educations:
                for edu in educations:
                    school = edu.get("school", "Đại học")
                    field = edu.get("field_of_study", "Công nghệ Thông tin")
                    syr = edu.get("start_year", "2020")
                    eyr = edu.get("end_year", "2024")
                    gpa = edu.get("gpa", "")
                    gpa_str = f" | GPA: {gpa}" if gpa else ""
                    md_lines.append(f"- **{school}** — Chuyên ngành {field} *({syr} – {eyr}){gpa_str}*")
            else:
                md_lines.append("- **Đại học Bách Khoa / ĐHQG** — Chuyên ngành Công nghệ Thông tin *(2020 – 2024)*")

            # Certifications & Languages
            if certifications:
                md_lines.append("\n## 📜 CHỨNG CHỈ (CERTIFICATIONS)")
                for cert in certifications:
                    cname = cert.get("name", "")
                    corg = cert.get("issuing_organization", "")
                    org_str = f" — {corg}" if corg else ""
                    md_lines.append(f"- {cname}{org_str}")

            if languages:
                md_lines.append("\n## 🌐 NGOẠI NGỮ (LANGUAGES)")
                for lang in languages:
                    lname = lang.get("language", "")
                    lprof = lang.get("proficiency", "")
                    prof_str = f": {lprof}" if lprof else ""
                    md_lines.append(f"- **{lname}**{prof_str}")

            final_markdown = "\n".join(md_lines)
        else:
            final_markdown = llm_markdown

        clean_filename_name = re.sub(r'\W+', '_', user_name.strip())
        clean_filename_role = re.sub(r'\W+', '_', target_role.strip())
        doc_title = f"CV_{clean_filename_name}_{clean_filename_role}.md"

        structured_data = {
            "candidate_name": user_name,
            "target_role": target_role,
            "skills": merged_skills if 'merged_skills' in locals() else skills,
            "has_natural_language_input": bool(natural_language_input),
            "tailored_job_id": str(target_job_id) if target_job_id else None,
        }

        return CVDraftResponse(
            title=doc_title,
            markdown_content=final_markdown,
            target_job_title=job.title if job else None,
            target_company=job.company if job else None,
            highlights=highlights,
            structured_data=structured_data,
        )

