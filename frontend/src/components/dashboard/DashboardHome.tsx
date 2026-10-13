import React, { useState } from 'react';
import { useApp } from '../../context/AppContext';
import { useAuth } from '../../context/AuthContext';
import {
  FileText,
  UserCheck,
  Bookmark,
  Briefcase,
  Sparkles,
  UploadCloud,
  ArrowRight,
  CheckCircle,
  ExternalLink,
} from 'lucide-react';
import { UploadCVModal } from '../cv/UploadCVModal';
import { JobDetailModal } from '../jobs/JobDetailModal';
import { Job } from '../../types';

export const DashboardHome: React.FC = () => {
  const { user } = useAuth();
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

  return (
    <div>
      {/* Hero Greeting Section */}
      <div
        style={{
          background: 'linear-gradient(135deg, rgba(99, 102, 241, 0.15) 0%, rgba(139, 92, 246, 0.1) 100%)',
          border: '1px solid rgba(99, 102, 241, 0.25)',
          borderRadius: 'var(--radius-xl)',
          padding: '32px 36px',
          marginBottom: 32,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          position: 'relative',
          overflow: 'hidden',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
            <span className="badge badge-hitl">AI Career Intelligence Active</span>
            <span style={{ fontSize: '0.8rem', color: 'var(--text-dim)' }}>Hệ thống đa tác tử đã sẵn sàng</span>
          </div>
          <h1 style={{ fontSize: '1.85rem', marginBottom: 10, color: 'var(--text-main)' }}>
            Chào mừng trở lại, {user?.full_name || 'Trần Hải'}! 👋
          </h1>
          <p style={{ color: 'var(--text-muted)', maxWidth: 640, fontSize: '0.95rem' }}>
            Hệ thống đã chuẩn hóa hồ sơ năng lực của bạn và sẵn sàng hỗ trợ tìm kiếm cơ hội việc làm,
            đánh giá độ phù hợp (Fit Score) và phân tích lỗ hổng kỹ năng (Skill Gap) với các bài tuyển dụng.
          </p>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <button className="btn btn-primary" onClick={() => setIsUploadOpen(true)}>
            <UploadCloud size={18} />
            <span>Tải lên CV mới</span>
          </button>
          <button className="btn btn-hitl" onClick={() => openAIDrawerWithPrompt('Tìm việc làm phù hợp với hồ sơ của tôi')}>
            <Sparkles size={18} />
            <span>Nhờ AI tìm việc phù hợp</span>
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
            <div style={{ fontSize: '1.5rem', fontWeight: 800, color: 'var(--text-main)' }}>{cvs.length} CVs</div>
            <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>Độc lập với Profile</div>
          </div>
          <button className="btn btn-secondary btn-sm" onClick={() => setActiveTab('cvs')}>
            Quản lý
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
            <div style={{ fontSize: '1.5rem', fontWeight: 800, color: 'var(--text-main)' }}>88%</div>
            <div style={{ fontSize: '0.75rem', color: 'var(--success)' }}>Chuẩn hóa đầy đủ kỹ năng</div>
          </div>
          <button className="btn btn-secondary btn-sm" onClick={() => setActiveTab('profile')}>
            Chỉnh sửa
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
            <div style={{ fontSize: '1.5rem', fontWeight: 800, color: 'var(--text-main)' }}>{savedJobs.length} Việc làm</div>
            <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>Có kèm ghi chú cá nhân</div>
          </div>
          <button className="btn btn-secondary btn-sm" onClick={() => setActiveTab('saved_jobs')}>
            Xem danh sách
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
                      <Sparkles size={14} color="var(--hitl-accent)" />
                      <span>Đánh giá Fit với AI</span>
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
              <span>Tóm tắt Hồ sơ Năng lực (Profile)</span>
            </h2>
            <button className="btn btn-outline btn-sm" onClick={() => setActiveTab('profile')}>
              Chỉnh sửa toàn diện
            </button>
          </div>

          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
            <div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-dim)', fontWeight: 600, textTransform: 'uppercase', marginBottom: 6 }}>
                Vị trí mục tiêu (Target Roles)
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {profile?.target_roles.map(r => (
                  <span key={r} className="badge badge-primary" style={{ fontSize: '0.82rem', padding: '4px 10px' }}>
                    {r}
                  </span>
                ))}
              </div>
            </div>

            <div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-dim)', fontWeight: 600, textTransform: 'uppercase', marginBottom: 6 }}>
                Kỹ năng chuyên môn cốt lõi
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                {profile?.skills.slice(0, 7).map(s => (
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
                ))}
              </div>
            </div>

            <div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-dim)', fontWeight: 600, textTransform: 'uppercase', marginBottom: 6 }}>
                Giới thiệu bản thân
              </div>
              <p style={{ fontSize: '0.88rem', color: 'var(--text-muted)', lineHeight: 1.6 }}>
                {profile?.summary}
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
              >
                <Sparkles size={14} color="var(--primary)" />
                <span>Tìm kiếm ngay</span>
              </button>
            </div>
          </div>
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
