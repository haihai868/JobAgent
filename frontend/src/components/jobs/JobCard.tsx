import React from 'react';
import { Job } from '../../types';
import { useApp } from '../../context/AppContext';
import { Bookmark, Sparkles, MapPin, Building2, Briefcase, ExternalLink } from 'lucide-react';

interface JobCardProps {
  job: Job;
  ordinalIndex: number;
  onViewDetails: (job: Job) => void;
}

export const JobCard: React.FC<JobCardProps> = ({ job, ordinalIndex, onViewDetails }) => {
  const { toggleSaveJob, openAIDrawerWithPrompt } = useApp();

  const formattedSalary =
    job.min_salary && job.max_salary
      ? `${(job.min_salary / 1000000).toFixed(0)}M - ${(job.max_salary / 1000000).toFixed(0)}M ${job.salary_currency}`
      : 'Thỏa thuận';

  return (
    <div
      className="card"
      style={{
        padding: '22px 26px',
        display: 'flex',
        flexDirection: 'column',
        gap: 14,
        position: 'relative',
      }}
    >
      {/* Top Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 16 }}>
        <div style={{ display: 'flex', gap: 14, alignItems: 'flex-start' }}>
          <span className="badge-ordinal" title={`Thứ tự tìm kiếm #${ordinalIndex}`}>
            #{ordinalIndex}
          </span>
          <div>
            <h3
              style={{
                fontSize: '1.15rem',
                color: 'var(--text-main)',
                marginBottom: 6,
                cursor: 'pointer',
              }}
              onClick={() => onViewDetails(job)}
            >
              {job.title}
            </h3>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap', fontSize: '0.86rem', color: 'var(--text-muted)' }}>
              <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                <Building2 size={15} color="var(--primary)" />
                <strong>{job.company}</strong>
              </span>
              <span>•</span>
              <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                <MapPin size={15} />
                {job.location}
              </span>
              <span>•</span>
              <span className={`badge ${job.workplace_type === 'REMOTE' ? 'badge-success' : 'badge-info'}`}>
                {job.workplace_type}
              </span>
              <span className="badge badge-primary">{job.experience_level}</span>
            </div>
          </div>
        </div>

        {/* Salary */}
        <div style={{ textAlign: 'right', flexShrink: 0 }}>
          <div style={{ fontSize: '1.05rem', fontWeight: 800, color: 'var(--primary)' }}>
            {formattedSalary}
          </div>
          <div style={{ fontSize: '0.74rem', color: 'var(--text-dim)' }}>
            {new Date(job.posted_at || '').toLocaleDateString('vi-VN')}
          </div>
        </div>
      </div>

      {/* Required Skills */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
        {job.required_skills.map(skill => (
          <span key={skill} className="badge badge-info" style={{ fontSize: '0.78rem' }}>
            {skill}
          </span>
        ))}
        {job.preferred_skills && job.preferred_skills.length > 0 && (
          <span style={{ fontSize: '0.78rem', color: 'var(--text-dim)', alignSelf: 'center', marginLeft: 4 }}>
            + {job.preferred_skills.slice(0, 2).join(', ')}
          </span>
        )}
      </div>

      {/* Snippet Description */}
      <p style={{ fontSize: '0.86rem', color: 'var(--text-muted)', lineHeight: 1.55, display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
        {job.description}
      </p>

      {/* Actions Footer */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          paddingTop: 12,
          borderTop: '1px solid var(--border-color)',
        }}
      >
        <button className="btn btn-outline btn-sm" onClick={() => onViewDetails(job)}>
          Xem chi tiết JD
        </button>

        <div style={{ display: 'flex', gap: 10 }}>
          <button
            className="btn btn-secondary btn-sm"
            onClick={() => openAIDrawerWithPrompt(`Đánh giá độ phù hợp của tôi với công việc #${ordinalIndex} (${job.title} tại ${job.company})`)}
            title="Đánh giá Fit Score & Skill Gap giữa hồ sơ của bạn và JD này"
          >
            <Sparkles size={14} color="var(--hitl-accent)" />
            <span>Đánh giá Fit với AI</span>
          </button>

          <button
            className={`btn btn-sm ${job.is_saved ? 'btn-primary' : 'btn-secondary'}`}
            onClick={() => toggleSaveJob(job.id)}
            title={job.is_saved ? 'Bỏ lưu việc làm' : 'Lưu công việc vào danh sách quan tâm'}
          >
            <Bookmark size={15} />
            <span>{job.is_saved ? 'Đã lưu' : 'Lưu job'}</span>
          </button>
        </div>
      </div>
    </div>
  );
};
