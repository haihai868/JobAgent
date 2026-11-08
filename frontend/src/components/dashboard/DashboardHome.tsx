import React, { useState } from 'react';
import { useApp } from '../../context/AppContext';
import { useAuth } from '../../context/AuthContext';
import {
  FileText,
  UserCheck,
  Bookmark,
  Briefcase,
  Compass,
  Search,
  UploadCloud,
  ArrowRight,
  CheckCircle,
  ExternalLink,
} from 'lucide-react';
import { UploadCVModal } from '../cv/UploadCVModal';
import { JobDetailModal } from '../jobs/JobDetailModal';
import { Job } from '../../types';

export const DashboardHome: React.FC = () => {
  const { user, isAuthenticated, openAuthModal } = useAuth();
  const {
    cvs,
    profile,
    savedJobs,
    jobs,
    setActiveTab,
    fillFilterFromProfile,
    openAIDrawerWithPrompt,
    toggleSaveJob,
  } = useApp();

  const [isUploadOpen, setIsUploadOpen] = useState(false);
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);

  const profileCompleteness = React.useMemo(() => {
    if (!isAuthenticated || !profile) return 0;
    let score = 0;
    if (profile.summary?.trim()) score += 20;
    if (profile.target_roles && profile.target_roles.length > 0) score += 20;
    if (profile.skills && profile.skills.length > 0) score += 25;
    if (profile.educations && profile.educations.length > 0) score += 15;
    if (profile.experiences && profile.experiences.length > 0) score += 20;
    return score;
  }, [isAuthenticated, profile]);

  return (
    <div>
      {/* Hero Greeting Section */}
      <div
        style={{
          background: 'var(--bg-surface)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius-xl)',
          padding: '28px 32px',
          marginBottom: 32,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          position: 'relative',
          overflow: 'hidden',
          boxShadow: 'var(--shadow-sm)',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
            <span className="badge badge-primary">Tìm việc thông minh</span>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-dim)' }}>Sẵn sàng hỗ trợ bạn</span>
          </div>
          <h1 style={{ fontSize: '1.75rem', marginBottom: 8, color: 'var(--text-main)', letterSpacing: '-0.02em' }}>
            Chào mừng {user?.full_name ? `trở lại, ${user.full_name}` : 'bạn đến với JobAgent'}! 👋
          </h1>
          <p style={{ color: 'var(--text-muted)', maxWidth: 640, fontSize: '0.92rem', lineHeight: 1.5 }}>
            Nền tảng hỗ trợ tìm kiếm cơ hội việc làm thông minh,
            đánh giá độ phù hợp (Fit Score), phân tích lỗ hổng kỹ năng (Skill Gap) và may đo CV chuẩn ATS.
          </p>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {!isAuthenticated && (
            <button className="btn btn-primary" onClick={() => openAuthModal('login')}>
              <span>Đăng nhập / Đăng ký ngay</span>
            </button>
          )}
          <button className="btn btn-secondary" onClick={() => setIsUploadOpen(true)}>
            <UploadCloud size={18} />
            <span>Tải lên CV mới</span>
          </button>
          <button className="btn btn-secondary" onClick={() => openAIDrawerWithPrompt('Tìm việc làm phù hợp với hồ sơ của tôi')} style={{ borderColor: 'var(--primary)', color: 'var(--primary)' }}>
            <Compass size={18} />
            <span>Tìm việc phù hợp với AI</span>
          </button>
        </div>
      </div>

      {/* 4 Stats Cards */}
      <div className="grid-3" style={{ marginBottom: 32 }}>
        <div className="card" style={{ display: 'flex', alignItems: 'center', gap: 18 }}>
          <div
            style={{
              width: 50,
              height: 50,
              borderRadius: 'var(--radius-md)',
              background: 'var(--info-bg)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--info)',
            }}
          >
            <FileText size={24} />
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', fontWeight: 600 }}>Tệp CV cá nhân</div>
            <div style={{ fontSize: '1.5rem', fontWeight: 800, color: 'var(--text-main)' }}>
              {isAuthenticated ? `${cvs.length} CVs` : '0 CVs'}
            </div>
            <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
              {isAuthenticated ? 'Độc lập với Profile' : 'Đăng nhập để xem'}
            </div>
          </div>
          <button
            className="btn btn-secondary btn-sm"
            onClick={() => (isAuthenticated ? setActiveTab('cvs') : openAuthModal('login'))}
          >
            {isAuthenticated ? 'Quản lý' : 'Đăng nhập'}
          </button>
        </div>

        <div className="card" style={{ display: 'flex', alignItems: 'center', gap: 18 }}>
          <div
            style={{
              width: 50,
              height: 50,
              borderRadius: 'var(--radius-md)',
              background: 'var(--success-bg)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--success)',
            }}
          >
            <UserCheck size={24} />
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', fontWeight: 600 }}>Độ hoàn thiện Profile</div>
            <div style={{ fontSize: '1.5rem', fontWeight: 800, color: 'var(--text-main)' }}>
              {isAuthenticated ? `${profileCompleteness}%` : '—'}
            </div>
            <div style={{ fontSize: '0.75rem', color: isAuthenticated ? 'var(--success)' : 'var(--text-dim)' }}>
              {isAuthenticated ? (profileCompleteness >= 70 ? 'Chuẩn hóa đầy đủ kỹ năng' : 'Cần bổ sung thêm thông tin') : 'Cần đăng nhập để xem'}
            </div>
          </div>
          <button
            className="btn btn-secondary btn-sm"
            onClick={() => (isAuthenticated ? setActiveTab('profile') : openAuthModal('login'))}
          >
            {isAuthenticated ? 'Chỉnh sửa' : 'Đăng nhập'}
          </button>
        </div>

        <div className="card" style={{ display: 'flex', alignItems: 'center', gap: 18 }}>
          <div
            style={{
              width: 50,
              height: 50,
              borderRadius: 'var(--radius-md)',
              background: 'var(--primary-light)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--primary)',
            }}
          >
            <Bookmark size={24} />
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', fontWeight: 600 }}>Việc làm đã lưu</div>
            <div style={{ fontSize: '1.5rem', fontWeight: 800, color: 'var(--text-main)' }}>
              {isAuthenticated ? `${savedJobs.length} Việc làm` : '0 Việc làm'}
            </div>
            <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
              {isAuthenticated ? 'Có kèm ghi chú cá nhân' : 'Đăng nhập để xem'}
            </div>
          </div>
          <button
            className="btn btn-secondary btn-sm"
            onClick={() => (isAuthenticated ? setActiveTab('saved_jobs') : openAuthModal('login'))}
          >
            {isAuthenticated ? 'Xem danh sách' : 'Đăng nhập'}
          </button>
        </div>
      </div>

      {/* Main 2 Columns: Recommended Jobs & Profile Glance */}
      <div className="grid-2">
        {/* Left Column: Recommended Jobs */}
        <div>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
            <h2 style={{ fontSize: '1.15rem', display: 'flex', alignItems: 'center', gap: 8 }}>
              <Briefcase size={20} color="var(--primary)" />
              <span>Cơ hội việc làm đề xuất hàng đầu</span>
            </h2>
            <button className="btn btn-outline btn-sm" onClick={() => setActiveTab('jobs')}>
              Xem tất cả ({jobs.length}) <ArrowRight size={14} />
            </button>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            {jobs.slice(0, 3).map((job, idx) => (
              <div
                key={job.id}
                className="card"
                style={{
                  padding: 20,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 12,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                  <div style={{ display: 'flex', gap: 12 }}>
                    <span className="badge-ordinal">#{idx + 1}</span>
                    <div>
                      <h3 style={{ fontSize: '1.05rem', color: 'var(--text-main)', marginBottom: 4 }}>
                        {job.title}
                      </h3>
                      <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                        <strong>{job.company}</strong> • {job.location} • {job.workplace_type}
                      </div>
                    </div>
                  </div>
                  <div style={{ textAlign: 'right' }}>
                    <div style={{ color: 'var(--primary)', fontWeight: 700, fontSize: '0.95rem' }}>
                      {job.min_salary && job.max_salary
                        ? `${(job.min_salary / 1000000).toFixed(0)}M - ${(job.max_salary / 1000000).toFixed(0)}M ${job.salary_currency}`
                        : 'Thỏa thuận'}
                    </div>
                  </div>
                </div>

                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                  {job.required_skills.map(s => (
                    <span key={s} className="badge badge-info">{s}</span>
                  ))}
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: 8, borderTop: '1px solid var(--border-color)' }}>
                  <button className="btn btn-outline btn-sm" onClick={() => setSelectedJob(job)}>
                    Xem chi tiết JD
                  </button>
                  <div style={{ display: 'flex', gap: 8 }}>
                    <button
                      className="btn btn-secondary btn-sm"
                      onClick={() => openAIDrawerWithPrompt(`Đánh giá độ phù hợp của tôi với công việc #${idx + 1} (${job.title} tại ${job.company})`)}
                    >
                      <Compass size={14} color="var(--primary)" />
                      <span>Đánh giá Fit</span>
                    </button>
                    <button
                      className={`btn btn-sm ${job.is_saved ? 'btn-primary' : 'btn-secondary'}`}
                      onClick={() => toggleSaveJob(job.id)}
                    >
                      <Bookmark size={14} />
                      <span>{job.is_saved ? 'Đã lưu' : 'Lưu job'}</span>
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Right Column: Profile Summary & Actions */}
        <div>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
            <h2 style={{ fontSize: '1.15rem', display: 'flex', alignItems: 'center', gap: 8 }}>
              <UserCheck size={20} color="var(--success)" />
              <span>Tóm tắt hồ sơ năng lực</span>
            </h2>
            {isAuthenticated && (
              <button className="btn btn-outline btn-sm" onClick={() => setActiveTab('profile')}>
                Chỉnh sửa toàn diện
              </button>
            )}
          </div>

          {!isAuthenticated ? (
            <div
              className="card"
              style={{
                textAlign: 'center',
                padding: '48px 24px',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                gap: 14,
              }}
            >
              <div
                style={{
                  width: 56,
                  height: 56,
                  borderRadius: '50%',
                  background: 'rgba(99, 102, 241, 0.1)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: 'var(--primary)',
                }}
              >
                <UserCheck size={28} />
              </div>
              <h3 style={{ fontSize: '1.1rem', color: 'var(--text-main)', margin: 0 }}>
                Hồ sơ ứng viên cá nhân
              </h3>
              <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', lineHeight: 1.6, maxWidth: 340, margin: 0 }}>
                Thông tin hồ sơ, kỹ năng chuyên môn và đánh giá độ phù hợp được bảo mật cho từng ứng viên. Vui lòng đăng nhập để xem hoặc tải lên CV để khởi tạo.
              </p>
              <button
                className="btn btn-primary"
                onClick={() => openAuthModal('login')}
                style={{ marginTop: 6 }}
              >
                Đăng nhập ngay
              </button>
            </div>
          ) : (
            <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
              <div>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-dim)', fontWeight: 600, textTransform: 'uppercase', marginBottom: 6 }}>
                  Vị trí mục tiêu (Target Roles)
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                  {profile?.target_roles && profile.target_roles.length > 0 ? (
                    profile.target_roles.map(r => (
                      <span key={r} className="badge badge-primary" style={{ fontSize: '0.82rem', padding: '4px 10px' }}>
                        {r}
                      </span>
                    ))
                  ) : (
                    <span style={{ fontSize: '0.82rem', color: 'var(--text-dim)', fontStyle: 'italic' }}>
                      Chưa cập nhật vị trí mục tiêu
                    </span>
                  )}
                </div>
              </div>

              <div>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-dim)', fontWeight: 600, textTransform: 'uppercase', marginBottom: 6 }}>
                  Kỹ năng chuyên môn cốt lõi
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                  {profile?.skills && profile.skills.length > 0 ? (
                    profile.skills.slice(0, 7).map(s => (
                      <span
                        key={s.name}
                        style={{
                          background: 'var(--bg-surface-elevated)',
                          border: '1px solid var(--border-color)',
                          borderRadius: 'var(--radius-md)',
                          padding: '4px 10px',
                          fontSize: '0.82rem',
                          display: 'flex',
                          alignItems: 'center',
                          gap: 6,
                        }}
                      >
                        <strong>{s.name}</strong>
                        <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>({s.level})</span>
                      </span>
                    ))
                  ) : (
                    <span style={{ fontSize: '0.82rem', color: 'var(--text-dim)', fontStyle: 'italic' }}>
                      Chưa cập nhật kỹ năng chuyên môn
                    </span>
                  )}
                </div>
              </div>

              <div>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-dim)', fontWeight: 600, textTransform: 'uppercase', marginBottom: 6 }}>
                  Giới thiệu bản thân
                </div>
                <p style={{ fontSize: '0.88rem', color: 'var(--text-muted)', lineHeight: 1.6 }}>
                  {profile?.summary || 'Chưa có thông tin tóm tắt năng lực cá nhân.'}
                </p>
              </div>

              <div
                style={{
                  background: 'var(--bg-surface-elevated)',
                  padding: 14,
                  borderRadius: 'var(--radius-md)',
                  border: '1px solid var(--border-color)',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                }}
              >
                <div>
                  <div style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-main)' }}>
                    1-Click AI Search Sync
                  </div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                    Tự động đưa kỹ năng & vị trí từ Profile sang bộ lọc việc làm
                  </div>
                </div>
                <button
                  className="btn btn-secondary btn-sm"
                  onClick={() => {
                    fillFilterFromProfile();
                    setActiveTab('jobs');
                  }}
                  disabled={!profile || (!profile.target_roles?.length && !profile.skills?.length)}
                >
                  <Search size={14} />
                  <span>Tìm kiếm ngay</span>
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Upload CV Modal */}
      {isUploadOpen && <UploadCVModal isOpen={isUploadOpen} onClose={() => setIsUploadOpen(false)} />}

      {/* Job Details Modal */}
      {selectedJob && (
        <JobDetailModal
          job={selectedJob}
          isOpen={!!selectedJob}
          onClose={() => setSelectedJob(null)}
          onSaveToggle={() => toggleSaveJob(selectedJob.id)}
        />
      )}
    </div>
  );
};
