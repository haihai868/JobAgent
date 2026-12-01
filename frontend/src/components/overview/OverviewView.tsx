import React, { useMemo, useState } from 'react';
import {
  ArrowRight,
  Bookmark,
  BookmarkCheck,
  Briefcase,
  CheckCircle2,
  Circle,
  FileCheck2,
  FileText,
  Layers,
  LogIn,
  MapPin,
  Search,
  Target,
  TrendingUp,
  UserCheck,
} from 'lucide-react';
import type {
  CandidateProfileResponse,
  CVResponse,
  JobItemResponse,
  SavedJobResponse,
  UserResponse,
} from '../../types/api';

export type OverviewTargetTab = 'overview' | 'jobs' | 'saved' | 'cvs' | 'profile';

interface OverviewViewProps {
  isAuthenticated: boolean;
  user: UserResponse | null;
  profile: CandidateProfileResponse | null;
  cvs: CVResponse[];
  savedJobs: SavedJobResponse[];
  jobs: JobItemResponse[];
  totalJobsCount: number;
  onNavigateTab: (tab: OverviewTargetTab) => void;
  onQuickSearch: (params: {
    query?: string;
    location?: string;
    remote?: boolean | null;
    useProfile?: boolean;
  }) => void;
  onOpenJobDetail: (jobId: string) => void;
  onToggleSaveJob: (jobId: string, currentlySaved: boolean) => void;
  onQuickAction: (action: 'match' | 'gap' | 'cv', job: JobItemResponse, index: number) => void;
  onRequireAuth: () => void;
}

const GUEST_QUICK_FILTERS = [
  { label: 'Python Backend', query: 'Python', remote: null },
  { label: 'Frontend React & TypeScript', query: 'React', remote: null },
  { label: 'AI / LLM Engineer', query: 'AI', remote: null },
  { label: 'DevOps & Cloud', query: 'Docker Kubernetes', remote: null },
  { label: 'Làm việc từ xa (Remote)', query: '', remote: true },
];

function computePreviewMatch(
  job: JobItemResponse,
  userSkillNorms: Set<string>,
  targetRolesLower: string[],
): { score: number; matched: string[]; missing: string[] } {
  const req = job.required_skills || [];
  const pref = job.preferred_skills || [];
  const matched: string[] = [];
  const missing: string[] = [];

  req.forEach((s) => {
    const key = s.trim().toLowerCase();
    if (userSkillNorms.has(key)) matched.push(s);
    else missing.push(s);
  });
  pref.forEach((s) => {
    const key = s.trim().toLowerCase();
    if (userSkillNorms.has(key) && !matched.includes(s)) matched.push(s);
  });

  const reqRatio = req.length > 0 ? matched.filter((m) => req.includes(m)).length / req.length : 0.7;
  const prefMatches = matched.filter((m) => pref.includes(m)).length;
  const prefRatio = pref.length > 0 ? prefMatches / pref.length : 0.5;
  const titleLower = job.title.toLowerCase();
  const roleMatched = targetRolesLower.some((r) => {
    const tokens = r.split(/\s+/).filter((t) => t.length >= 2);
    return tokens.some((t) => titleLower.includes(t));
  });

  const raw = Math.round(reqRatio * 62 + prefRatio * 20 + (roleMatched ? 15 : 4));
  return {
    score: Math.max(20, Math.min(96, raw)),
    matched,
    missing,
  };
}

export const OverviewView: React.FC<OverviewViewProps> = ({
  isAuthenticated,
  user,
  profile,
  cvs,
  savedJobs,
  jobs,
  totalJobsCount,
  onNavigateTab,
  onQuickSearch,
  onOpenJobDetail,
  onToggleSaveJob,
  onQuickAction,
  onRequireAuth,
}) => {
  const [guestQuery, setGuestQuery] = useState('');
  const [guestLocation, setGuestLocation] = useState('');

  const handleGuestSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const isRemote = guestLocation === '__remote__';
    onQuickSearch({
      query: guestQuery.trim(),
      location: isRemote ? '' : guestLocation,
      remote: isRemote ? true : null,
    });
  };

  // Profile completeness & grouped skill breakdown
  const checklist = useMemo(() => {
    const skillsLen = profile?.skills?.length || 0;
    const targetLen = profile?.target_roles?.length || 0;
    const expLen = profile?.experiences?.length || 0;
    const prjLen = profile?.projects?.length || 0;
    const eduLen = profile?.educations?.length || 0;
    const hasSummary = Boolean(profile?.summary && profile.summary.trim().length > 10);

    return [
      {
        key: 'summary',
        label: 'Tóm tắt chuyên môn',
        done: hasSummary,
        hint: 'Giúp nhà tuyển dụng nắm nhanh định hướng nghề nghiệp',
        tab: 'profile' as OverviewTargetTab,
      },
      {
        key: 'target_roles',
        label: 'Vị trí công việc mục tiêu',
        done: targetLen > 0,
        hint: targetLen > 0 ? profile?.target_roles.slice(0, 2).join(', ') : 'Thêm 1–3 chức danh bạn đang hướng tới',
        tab: 'profile' as OverviewTargetTab,
      },
      {
        key: 'skills',
        label: 'Kỹ năng chuyên môn (tối thiểu 3)',
        done: skillsLen >= 3,
        hint: skillsLen > 0 ? `Đã có ${skillsLen} kỹ năng trong hồ sơ` : 'Cần bổ sung kỹ năng để chấm điểm phù hợp',
        tab: 'profile' as OverviewTargetTab,
      },
      {
        key: 'experiences',
        label: 'Kinh nghiệm làm việc',
        done: expLen > 0,
        hint: expLen > 0 ? `${expLen} cột mốc kinh nghiệm` : 'Thêm thực tập hoặc kinh nghiệm dự án thực tế',
        tab: 'profile' as OverviewTargetTab,
      },
      {
        key: 'projects',
        label: 'Dự án nổi bật',
        done: prjLen > 0,
        hint: prjLen > 0 ? `${prjLen} dự án thực tế` : 'Hệ thống cần dự án để đối chiếu bằng chứng năng lực',
        tab: 'profile' as OverviewTargetTab,
      },
      {
        key: 'educations',
        label: 'Học vấn & Đào tạo',
        done: eduLen > 0,
        hint: eduLen > 0 ? `${eduLen} mục học vấn` : 'Hoàn thiện nền tảng học vấn chuẩn ATS',
        tab: 'profile' as OverviewTargetTab,
      },
    ];
  }, [profile]);

  const completedStepsCount = checklist.filter((c) => c.done).length;
  const completenessPct = Math.round((completedStepsCount / checklist.length) * 100);

  const skillCategories = useMemo(() => {
    const groups: Record<string, string[]> = {};
    (profile?.skills || []).forEach((s) => {
      const cat = s.category_title || (s.category === 'soft' ? 'Kỹ năng mềm' : 'Kỹ năng chuyên môn');
      if (!groups[cat]) groups[cat] = [];
      if (!groups[cat].includes(s.name)) groups[cat].push(s.name);
    });
    return Object.entries(groups).sort((a, b) => b[1].length - a[1].length);
  }, [profile]);

  const recommendedJobs = useMemo(() => {
    const userSkillNorms = new Set<string>();
    (profile?.skills || []).forEach((s) => {
      userSkillNorms.add(s.name.trim().toLowerCase());
      if (s.canonical_name) userSkillNorms.add(s.canonical_name.trim().toLowerCase());
    });
    const targetRolesLower = (profile?.target_roles || []).map((r) => r.toLowerCase());

    return jobs
      .map((job, idx) => ({
        job,
        originalIndex: idx + 1,
        preview: computePreviewMatch(job, userSkillNorms, targetRolesLower),
      }))
      .sort((a, b) => b.preview.score - a.preview.score)
      .slice(0, 4);
  }, [jobs, profile]);

  // =========================================================================
  // MODE A: UNAUTHENTICATED (GUEST WELCOME & CAREER DISCOVERY VIEW)
  // =========================================================================
  if (!isAuthenticated) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
        <div className="page-header" style={{ marginBottom: 0 }}>
          <div>
            <h1 className="page-title">Tổng quan nền tảng JobAgent</h1>
            <p className="page-subtitle">
              Khám phá cơ hội việc làm, đánh giá năng lực và xây dựng bản thảo CV chuẩn ATS.
            </p>
          </div>
          <div className="header-actions">
            <button type="button" className="btn btn-primary btn-sm" onClick={onRequireAuth}>
              <LogIn size={14} />
              Đăng nhập / Đăng ký
            </button>
          </div>
        </div>

        {/* Hero Banner + Quick Search */}
        <section className="overview-hero">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <span className="badge badge-accent">Nền tảng hỗ trợ tìm việc thông minh</span>
            <span className="badge badge-emerald">{totalJobsCount} vị trí đang mở</span>
            <span className="badge badge-teal">Chuẩn hóa hồ sơ & tối ưu ATS</span>
          </div>

          <div>
            <h2 style={{ margin: 0, fontSize: 22, fontWeight: 700, lineHeight: 1.35, letterSpacing: '-0.02em' }}>
              Tìm việc đúng năng lực, lấp đầy khoảng cách kỹ năng và chuẩn bị CV thuyết phục hơn
            </h2>
            <p style={{ margin: '8px 0 0', fontSize: 13.5, color: 'var(--color-text-secondary)', maxWidth: 740, lineHeight: 1.6 }}>
              JobAgent đối chiếu trực tiếp kỹ năng và dự án thực tế của bạn với từng bản mô tả công việc (JD),
              chỉ rõ lộ trình học bắc cầu cho những phần còn thiếu và tạo bản thảo CV chuẩn ATS không thêm thắt sai sự thật.
            </p>
          </div>

          <form onSubmit={handleGuestSearchSubmit} style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <input
              className="input"
              style={{ flex: '2 1 240px' }}
              placeholder="Nhập chức danh, kỹ năng hoặc công ty (vd: Backend Python, React...)"
              value={guestQuery}
              onChange={(e) => setGuestQuery(e.target.value)}
            />
            <select
              className="select"
              style={{ flex: '1 1 170px' }}
              value={guestLocation}
              onChange={(e) => setGuestLocation(e.target.value)}
              aria-label="Địa điểm làm việc"
            >
              <option value="">Tất cả địa điểm</option>
              <option value="Hà Nội">Hà Nội</option>
              <option value="Hồ Chí Minh">TP. Hồ Chí Minh</option>
              <option value="Đà Nẵng">Đà Nẵng</option>
              <option value="__remote__">Làm việc từ xa (Remote)</option>
            </select>
            <button type="submit" className="btn btn-primary">
              <Search size={14} />
              Tìm việc ngay
            </button>
          </form>

          <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            <span style={{ fontSize: 12, color: 'var(--color-text-muted)', marginRight: 4 }}>
              Gợi ý tìm nhanh:
            </span>
            {GUEST_QUICK_FILTERS.map((f) => (
              <button
                key={f.label}
                type="button"
                className="chip-btn"
                onClick={() => onQuickSearch({ query: f.query, remote: f.remote })}
              >
                {f.label}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', paddingTop: 4 }}>
            <button type="button" className="btn btn-primary" onClick={onRequireAuth}>
              <LogIn size={14} />
              Đăng nhập để mở bảng điều khiển cá nhân
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => onNavigateTab('jobs')}
            >
              Khám phá danh sách việc làm
              <ArrowRight size={14} />
            </button>
          </div>
        </section>

        {/* 3-Step Workflow Overview */}
        <section className="overview-steps-grid">
          <div className="overview-step-card">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <span className="badge badge-accent">Bước 1</span>
              <span className="overview-icon-box navy">
                <FileText size={16} />
              </span>
            </div>
            <strong style={{ fontSize: 14, color: 'var(--color-text-primary)' }}>
              Tải lên CV & xây dựng hồ sơ chuẩn
            </strong>
            <p style={{ margin: 0, fontSize: 12.5, color: 'var(--color-text-secondary)', lineHeight: 1.55 }}>
              Hệ thống trích xuất kinh nghiệm, dự án và phân nhóm kỹ năng rõ ràng để làm nền tảng đánh giá cho mọi vị trí.
            </p>
          </div>

          <div className="overview-step-card">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <span className="badge badge-emerald">Bước 2</span>
              <span className="overview-icon-box emerald">
                <Target size={16} />
              </span>
            </div>
            <strong style={{ fontSize: 14, color: 'var(--color-text-primary)' }}>
              Chấm điểm phù hợp & lộ trình bắc cầu
            </strong>
            <p style={{ margin: 0, fontSize: 12.5, color: 'var(--color-text-secondary)', lineHeight: 1.55 }}>
              Đối chiếu bằng chứng dự án thật với yêu cầu JD và đề xuất cách học nối tiếp từ những công nghệ bạn đã biết.
            </p>
          </div>

          <div className="overview-step-card">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <span className="badge badge-teal">Bước 3</span>
              <span className="overview-icon-box teal">
                <FileCheck2 size={16} />
              </span>
            </div>
            <strong style={{ fontSize: 14, color: 'var(--color-text-primary)' }}>
              So sánh cơ hội & tạo bản thảo CV ATS
            </strong>
            <p style={{ margin: 0, fontSize: 12.5, color: 'var(--color-text-secondary)', lineHeight: 1.55 }}>
              Cân nhắc lựa chọn ngắn hạn hay tăng trưởng dài hạn và xuất bản thảo CV tối ưu từ khóa theo từng công việc mục tiêu.
            </p>
          </div>
        </section>

        {/* Featured Open Jobs */}
        <section className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10, flexWrap: 'wrap' }}>
            <div>
              <h3 style={{ margin: 0, fontSize: 15, fontWeight: 700 }}>Việc làm nổi bật đang tuyển dụng</h3>
              <p style={{ margin: '2px 0 0', fontSize: 12, color: 'var(--color-text-muted)' }}>
                Xem nhanh chi tiết yêu cầu công việc hoặc đăng nhập để phân tích mức độ phù hợp với hồ sơ của bạn.
              </p>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => onNavigateTab('jobs')}
            >
              Xem tất cả ({totalJobsCount})
              <ArrowRight size={13} />
            </button>
          </div>

          {jobs.length === 0 ? (
            <div className="empty-state" style={{ padding: '24px 12px' }}>
              Đang tải dữ liệu việc làm mẫu...
            </div>
          ) : (
            <div className="overview-two-col">
              {jobs.slice(0, 4).map((job, idx) => (
                <article
                  key={job.id}
                  className="card-elevated"
                  style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 9 }}
                >
                  <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 8 }}>
                    <div style={{ minWidth: 0 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                        <span className="badge badge-index">#{idx + 1}</span>
                        <strong style={{ fontSize: 13.5, color: 'var(--color-text-primary)' }}>
                          {job.title}
                        </strong>
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginTop: 4 }}>
                        {job.company}
                      </div>
                    </div>
                    {job.is_remote && <span className="badge badge-teal">Remote</span>}
                  </div>

                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center', fontSize: 11.5, color: 'var(--color-text-muted)' }}>
                    <span
                      className={job.salary_range ? 'badge badge-emerald' : 'badge'}
                      style={{ fontSize: 11, padding: '1px 7px' }}
                    >
                      {job.salary_range || 'Thỏa thuận'}
                    </span>
                    {job.location && (
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                        <MapPin size={12} />
                        {job.location}
                      </span>
                    )}
                    {job.employment_type && (
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                        <Briefcase size={12} />
                        {job.employment_type}
                      </span>
                    )}
                  </div>

                  {job.required_skills.length > 0 && (
                    <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
                      {job.required_skills.slice(0, 5).map((s) => (
                        <span key={s} className="badge badge-accent" style={{ fontSize: 11 }}>
                          {s}
                        </span>
                      ))}
                    </div>
                  )}

                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 2 }}>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => onOpenJobDetail(job.id)}
                    >
                      Xem chi tiết JD
                    </button>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={onRequireAuth}
                    >
                      Đăng nhập để phân tích
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      </div>
    );
  }

  // =========================================================================
  // MODE B: AUTHENTICATED (PERSONAL CAREER DASHBOARD)
  // =========================================================================
  const displayName = user?.full_name || user?.email || 'Ứng viên';
  const latestCvName = cvs[0]?.file_name || null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      {/* Page Header */}
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Xin chào, {displayName}</h1>
          <p className="page-subtitle">
            Tổng quan mức độ sẵn sàng hồ sơ, cơ hội việc làm phù hợp và tiến độ theo dõi ứng tuyển của bạn.
          </p>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => onQuickSearch({ useProfile: true })}
          >
            <UserCheck size={14} />
            Tìm việc theo hồ sơ
          </button>
        </div>
      </div>

      {/* Row 1: 4 Multi-Color Semantic KPI Cards */}
      <section className="overview-kpi-grid" aria-label="Chỉ số tổng quan cá nhân">
        {/* Card 1: Profile Completeness */}
        <div className={`overview-kpi-card ${completenessPct >= 80 ? 'accent-emerald' : 'accent-amber'}`}>
          <div className="overview-kpi-header">
            <span>Độ hoàn thiện hồ sơ</span>
            <span className={`overview-icon-box ${completenessPct >= 80 ? 'emerald' : 'amber'}`}>
              <Target size={15} />
            </span>
          </div>
          <div className="overview-kpi-metric">{completenessPct}%</div>
          <div className="progress-track">
            <div
              className="progress-fill"
              style={{
                width: `${completenessPct}%`,
                backgroundColor:
                  completenessPct >= 80 ? 'var(--color-emerald-text)' : 'var(--color-amber-text)',
              }}
            />
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12 }}>
            <span style={{ color: 'var(--color-text-muted)' }}>
              Đạt {completedStepsCount}/{checklist.length} hạng mục
            </span>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              style={{ padding: '0 4px', height: 22, color: 'var(--color-brand-text)' }}
              onClick={() => onNavigateTab('profile')}
            >
              Cập nhật →
            </button>
          </div>
        </div>

        {/* Card 2: Normalized Skills */}
        <div className="overview-kpi-card accent-teal">
          <div className="overview-kpi-header">
            <span>Kỹ năng đã chuẩn hóa</span>
            <span className="overview-icon-box teal">
              <Layers size={15} />
            </span>
          </div>
          <div className="overview-kpi-metric">{profile?.skills?.length || 0}</div>
          <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
            Thuộc {skillCategories.length} nhóm năng lực
            {profile?.target_roles?.[0] ? ` • ${profile.target_roles[0]}` : ''}
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12 }}>
            <span style={{ color: 'var(--color-text-muted)' }}>
              {profile?.projects?.length || 0} dự án • {profile?.experiences?.length || 0} kinh nghiệm
            </span>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              style={{ padding: '0 4px', height: 22, color: 'var(--color-teal-text)' }}
              onClick={() => onNavigateTab('profile')}
            >
              Chi tiết →
            </button>
          </div>
        </div>

        {/* Card 3: Saved Jobs & Comparison */}
        <div className="overview-kpi-card accent-navy">
          <div className="overview-kpi-header">
            <span>Việc làm đã lưu</span>
            <span className="overview-icon-box navy">
              <Bookmark size={15} />
            </span>
          </div>
          <div className="overview-kpi-metric">{savedJobs.length}</div>
          <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
            {savedJobs.length >= 2
              ? 'Đã sẵn sàng đối chiếu 2–5 vị trí cạnh nhau'
              : 'Lưu ít nhất 2 vị trí để mở bảng so sánh'}
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12 }}>
            <span style={{ color: 'var(--color-text-muted)' }}>{totalJobsCount} việc làm trên sàn</span>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              style={{ padding: '0 4px', height: 22, color: 'var(--color-brand-text)' }}
              onClick={() => onNavigateTab('saved')}
            >
              So sánh →
            </button>
          </div>
        </div>

        {/* Card 4: Uploaded CVs & ATS Draft */}
        <div className={`overview-kpi-card ${cvs.length > 0 ? 'accent-emerald' : 'accent-amber'}`}>
          <div className="overview-kpi-header">
            <span>Hồ sơ CV đã lưu</span>
            <span className={`overview-icon-box ${cvs.length > 0 ? 'emerald' : 'amber'}`}>
              <FileText size={15} />
            </span>
          </div>
          <div className="overview-kpi-metric">{cvs.length}</div>
          <div
            style={{
              fontSize: 12,
              color: 'var(--color-text-secondary)',
              whiteSpace: 'nowrap',
              overflow: 'hidden',
              textOverflow: 'ellipsis',
            }}
          >
            {latestCvName ? `Mới nhất: ${latestCvName}` : 'Chưa tải lên tệp CV nào'}
          </div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12 }}>
            <span style={{ color: 'var(--color-text-muted)' }}>Hỗ trợ tạo bản thảo ATS</span>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              style={{ padding: '0 4px', height: 22, color: 'var(--color-brand-text)' }}
              onClick={() => onNavigateTab('cvs')}
            >
              Mở CV →
            </button>
          </div>
        </div>
      </section>

      {/* Row 2: Main 2-Column Workspace */}
      <section className="overview-main-grid">
        {/* Left: Recommended Jobs tailored to Profile */}
        <div className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <div>
              <h2 style={{ margin: 0, fontSize: 15, fontWeight: 700, display: 'flex', alignItems: 'center', gap: 6 }}>
                <TrendingUp size={16} style={{ color: 'var(--color-brand-text)' }} />
                Việc làm gợi ý theo hồ sơ
              </h2>
              <p style={{ margin: '2px 0 0', fontSize: 12, color: 'var(--color-text-muted)' }}>
                Ước tính mức độ khớp từ kỹ năng và định hướng hiện tại; bấm phân tích để xem lập luận chi tiết.
              </p>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => onNavigateTab('jobs')}
            >
              Tìm kiếm thêm
              <ArrowRight size={13} />
            </button>
          </div>

          {recommendedJobs.length === 0 ? (
            <div className="empty-state" style={{ padding: '24px 12px' }}>
              Chưa có công việc nào để hiển thị.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {recommendedJobs.map(({ job, originalIndex, preview }) => {
                const matchBadgeClass =
                  preview.score >= 70
                    ? 'badge-emerald'
                    : preview.score >= 50
                      ? 'badge-accent'
                      : 'badge-amber';

                return (
                  <article
                    key={job.id}
                    className="card-elevated"
                    style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 8 }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10 }}>
                      <div style={{ minWidth: 0 }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                          <span className="badge badge-index">#{originalIndex}</span>
                          <button
                            type="button"
                            onClick={() => onOpenJobDetail(job.id)}
                            style={{
                              background: 'none',
                              border: 'none',
                              padding: 0,
                              fontWeight: 600,
                              fontSize: 14,
                              color: 'var(--color-text-primary)',
                              textAlign: 'left',
                            }}
                          >
                            {job.title}
                          </button>
                        </div>
                        <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginTop: 3 }}>
                          {job.company}
                          {` • ${job.salary_range || 'Thỏa thuận'}`}
                          {job.location ? ` • ${job.location}` : ''}
                          {job.is_remote ? ' • Remote' : ''}
                        </div>
                      </div>

                      <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexShrink: 0 }}>
                        <span className={`badge ${matchBadgeClass}`}>Ước tính {preview.score}%</span>
                        <button
                          type="button"
                          className={`btn btn-sm ${job.is_saved ? 'btn-secondary' : 'btn-ghost'}`}
                          onClick={() => onToggleSaveJob(job.id, job.is_saved)}
                          title={job.is_saved ? 'Bỏ lưu' : 'Lưu việc làm'}
                        >
                          {job.is_saved ? <BookmarkCheck size={14} /> : <Bookmark size={14} />}
                        </button>
                      </div>
                    </div>

                    <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap', alignItems: 'center' }}>
                      {preview.matched.slice(0, 4).map((s) => (
                        <span key={`m-${s}`} className="badge badge-emerald" style={{ fontSize: 11 }}>
                          Khớp: {s}
                        </span>
                      ))}
                      {preview.missing.slice(0, 3).map((s) => (
                        <span key={`g-${s}`} className="badge badge-amber" style={{ fontSize: 11 }}>
                          Thiếu: {s}
                        </span>
                      ))}
                    </div>

                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', paddingTop: 2 }}>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => onQuickAction('match', job, originalIndex)}
                      >
                        Đánh giá độ phù hợp
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => onQuickAction('gap', job, originalIndex)}
                      >
                        Phân tích khoảng cách kỹ năng
                      </button>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => onQuickAction('cv', job, originalIndex)}
                      >
                        Tạo bản thảo CV chuẩn ATS
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </div>

        {/* Right: Profile Readiness Checklist & Skill Distribution */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
              <h2 style={{ margin: 0, fontSize: 15, fontWeight: 700 }}>Kiểm tra mức độ sẵn sàng hồ sơ</h2>
              <span className={`badge ${completenessPct >= 80 ? 'badge-emerald' : 'badge-amber'}`}>
                {completedStepsCount}/{checklist.length} hoàn tất
              </span>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {checklist.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => onNavigateTab(item.tab)}
                  className="card-elevated"
                  style={{
                    padding: '9px 11px',
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: 10,
                    textAlign: 'left',
                    border: '1px solid var(--color-border-subtle)',
                  }}
                >
                  {item.done ? (
                    <CheckCircle2
                      size={16}
                      style={{ color: 'var(--color-emerald-text)', marginTop: 2, flexShrink: 0 }}
                    />
                  ) : (
                    <Circle
                      size={16}
                      style={{ color: 'var(--color-amber-text)', marginTop: 2, flexShrink: 0 }}
                    />
                  )}
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: 12.5, fontWeight: 600, color: 'var(--color-text-primary)' }}>
                      {item.label}
                    </div>
                    <div style={{ fontSize: 11.5, color: 'var(--color-text-muted)', marginTop: 1 }}>
                      {item.hint}
                    </div>
                  </div>
                  <span
                    className={`badge ${item.done ? 'badge-emerald' : 'badge-amber'}`}
                    style={{ fontSize: 10.5, padding: '1px 6px' }}
                  >
                    {item.done ? 'Đã có' : 'Bổ sung'}
                  </span>
                </button>
              ))}
            </div>
          </div>

          <div className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h2 style={{ margin: 0, fontSize: 15, fontWeight: 700 }}>Phân bổ nhóm kỹ năng</h2>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => onNavigateTab('profile')}
              >
                Chỉnh sửa →
              </button>
            </div>

            {skillCategories.length === 0 ? (
              <div style={{ fontSize: 12.5, color: 'var(--color-text-muted)' }}>
                Bạn chưa thêm kỹ năng nào. Hãy tải lên CV hoặc bổ sung kỹ năng trong Hồ sơ năng lực.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {skillCategories.slice(0, 5).map(([cat, list]) => (
                  <div
                    key={cat}
                    className="card-elevated"
                    style={{ padding: '9px 11px', display: 'flex', flexDirection: 'column', gap: 6 }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12 }}>
                      <strong style={{ color: 'var(--color-text-primary)' }}>{cat}</strong>
                      <span className="badge badge-teal" style={{ fontSize: 11, padding: '1px 7px' }}>
                        {list.length} kỹ năng
                      </span>
                    </div>
                    <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
                      {list.slice(0, 6).map((skillName) => (
                        <span key={skillName} className="badge" style={{ fontSize: 11 }}>
                          {skillName}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Row 3: Recent Saved Jobs (Full-width Grid) */}
      <section className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          <strong style={{ fontSize: 14, display: 'flex', alignItems: 'center', gap: 6 }}>
            <Bookmark size={14} style={{ color: 'var(--color-brand-text)' }} />
            Việc làm đã lưu gần đây
          </strong>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => onNavigateTab('saved')}
          >
            Xem tất cả &amp; So sánh ({savedJobs.length}) →
          </button>
        </div>

        {savedJobs.length === 0 ? (
          <div style={{ fontSize: 12.5, color: 'var(--color-text-muted)', padding: '6px 0' }}>
            Chưa có công việc nào được lưu. Bấm biểu tượng lưu trên thẻ việc làm để theo dõi và so sánh.
          </div>
        ) : (
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
              gap: 10,
            }}
          >
            {savedJobs.slice(0, 3).map((item, i) => (
              <div
                key={item.saved_id}
                className="card-elevated"
                style={{
                  padding: '10px 12px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: 10,
                }}
              >
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontSize: 12.5, fontWeight: 600 }}>
                    #{i + 1} {item.job.title}
                  </div>
                  <div style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>
                    {item.job.company}
                    {item.job.location ? ` • ${item.job.location}` : ''}
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => onOpenJobDetail(item.job.id)}
                >
                  Chi tiết
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
