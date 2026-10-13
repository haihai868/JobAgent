import React from 'react';
import { Job } from '../../types';
import { useApp } from '../../context/AppContext';
import { X, Bookmark, Sparkles, Building2, MapPin, ExternalLink, CheckCircle } from 'lucide-react';

interface JobDetailModalProps {
  job: Job | null;
  isOpen: boolean;
  onClose: () => void;
  onSaveToggle: () => void;
}

export const JobDetailModal: React.FC<JobDetailModalProps> = ({ job, isOpen, onClose, onSaveToggle }) => {
  const { openAIDrawerWithPrompt } = useApp();

  if (!isOpen || !job) return null;

  const formattedSalary =
    job.min_salary && job.max_salary
      ? `${(job.min_salary / 1000000).toFixed(0)}M - ${(job.max_salary / 1000000).toFixed(0)}M ${job.salary_currency}`
      : 'Thỏa thuận';

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" style={{ maxWidth: 740 }} onClick={e => e.stopPropagation()}>
        {/* Header */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 18 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 6 }}>
              <span className={`badge ${job.workplace_type === 'REMOTE' ? 'badge-success' : 'badge-info'}`}>
                {job.workplace_type}
              </span>
              <span className="badge badge-primary">{job.job_type}</span>
              <span className="badge badge-warning">{job.experience_level}</span>
            </div>
            <h2 style={{ fontSize: '1.4rem', color: 'var(--text-main)', marginBottom: 4 }}>
              {job.title}
            </h2>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, fontSize: '0.9rem', color: 'var(--text-muted)' }}>
              <span style={{ display: 'flex', alignItems: 'center', gap: 5, color: 'var(--primary)', fontWeight: 600 }}>
                <Building2 size={16} /> {job.company}
              </span>
              <span>•</span>
              <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                <MapPin size={16} /> {job.location}
              </span>
            </div>
          </div>

          <button className="btn btn-secondary btn-icon-only" onClick={onClose}>
            <X size={18} />
          </button>
        </div>

        {/* Salary Banner & Actions */}
        <div
          style={{
            background: 'var(--bg-surface-elevated)',
            border: '1px solid var(--border-color)',
            borderRadius: 'var(--radius-md)',
            padding: '16px 20px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: 24,
          }}
        >
          <div>
            <div style={{ fontSize: '0.78rem', color: 'var(--text-dim)', fontWeight: 600 }}>Mức lương dự kiến</div>
            <div style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--primary)' }}>{formattedSalary}</div>
          </div>

          <div style={{ display: 'flex', gap: 10 }}>
            <button
              className={`btn btn-sm ${job.is_saved ? 'btn-primary' : 'btn-secondary'}`}
              onClick={onSaveToggle}
            >
              <Bookmark size={15} />
              <span>{job.is_saved ? 'Đã lưu việc' : 'Lưu công việc'}</span>
            </button>
            <button
              className="btn btn-hitl btn-sm"
              onClick={() => {
                onClose();
                openAIDrawerWithPrompt(`Đánh giá độ tương thích của hồ sơ tôi với bài tuyển dụng '${job.title}' tại '${job.company}'`);
              }}
            >
              <Sparkles size={15} />
              <span>Đánh giá Fit với AI</span>
            </button>
          </div>
        </div>

        {/* Required Skills Section */}
        <div style={{ marginBottom: 20 }}>
          <h3 style={{ fontSize: '0.95rem', color: 'var(--text-main)', marginBottom: 10 }}>
            Kỹ năng bắt buộc (Required Skills)
          </h3>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            {job.required_skills.map(skill => (
              <span key={skill} className="badge badge-info" style={{ fontSize: '0.82rem', padding: '5px 12px' }}>
                <CheckCircle size={13} /> {skill}
              </span>
            ))}
          </div>
        </div>

        {/* Preferred Skills */}
        {job.preferred_skills && job.preferred_skills.length > 0 && (
          <div style={{ marginBottom: 20 }}>
            <h3 style={{ fontSize: '0.95rem', color: 'var(--text-main)', marginBottom: 10 }}>
              Kỹ năng ưu tiên cộng điểm (Preferred Skills)
            </h3>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
              {job.preferred_skills.map(skill => (
                <span key={skill} className="badge badge-primary" style={{ fontSize: '0.82rem', padding: '5px 12px' }}>
                  + {skill}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Job Description Body */}
        <div style={{ marginBottom: 24 }}>
          <h3 style={{ fontSize: '0.95rem', color: 'var(--text-main)', marginBottom: 10 }}>
            Mô tả chi tiết công việc (Job Description)
          </h3>
          <div
            style={{
              fontSize: '0.88rem',
              color: 'var(--text-muted)',
              lineHeight: 1.7,
              whiteSpace: 'pre-line',
              background: 'var(--bg-surface-elevated)',
              padding: 16,
              borderRadius: 'var(--radius-md)',
              border: '1px solid var(--border-color)',
            }}
          >
            {job.description}
          </div>
        </div>

        {/* External Apply Link */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: 16, borderTop: '1px solid var(--border-color)' }}>
          <span style={{ fontSize: '0.8rem', color: 'var(--text-dim)' }}>
            Nguồn tin tuyển dụng đã được xác thực an toàn
          </span>
          <a
            href={job.source_url || '#'}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-primary btn-sm"
            onClick={e => {
              if (!job.source_url) {
                e.preventDefault();
                alert('Chuyển hướng đến liên kết ứng tuyển của công ty tuyển dụng.');
              }
            }}
          >
            <span>Nộp đơn tại trang gốc</span>
            <ExternalLink size={15} />
          </a>
        </div>
      </div>
    </div>
  );
};
