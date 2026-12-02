import React from 'react';
import { Banknote, Bookmark, BookmarkCheck, Clock, ExternalLink, MapPin, Briefcase, X } from 'lucide-react';
import type { JobDetailResponse } from '../../types/api';

interface JobDetailSlideOverProps {
  job: JobDetailResponse | null;
  loading: boolean;
  onClose: () => void;
  onToggleSave: (jobId: string, currentlySaved: boolean) => void;
  onRunAction: (action: 'match' | 'gap' | 'cv', job: JobDetailResponse) => void;
}

export const JobDetailSlideOver: React.FC<JobDetailSlideOverProps> = ({
  job,
  loading,
  onClose,
  onToggleSave,
  onRunAction,
}) => {
  if (!job && !loading) return null;

  return (
    <div className="slideover-backdrop" onClick={onClose}>
      <div className="slideover-panel" onClick={(e) => e.stopPropagation()}>
        <div className="slideover-header">
          <div>
            <h2 style={{ margin: 0, fontSize: 17, fontWeight: 700 }}>
              {loading ? 'Đang tải chi tiết công việc...' : job?.title}
            </h2>
            {job && (
              <div style={{ fontSize: 13, color: 'var(--color-text-secondary)', marginTop: 4 }}>
                {job.company}
              </div>
            )}
          </div>
          <button type="button" className="btn btn-ghost btn-sm" onClick={onClose} aria-label="Đóng">
            <X size={16} />
          </button>
        </div>

        <div className="slideover-body">
          {loading || !job ? (
            <div style={{ color: 'var(--color-text-muted)', fontSize: 13 }}>Đang tải nội dung JD...</div>
          ) : (
            <>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, fontSize: 12, color: 'var(--color-text-secondary)' }}>
                <span className={job.salary_range ? 'badge badge-emerald' : 'badge'}>
                  <Banknote size={12} />
                  {job.salary_range || 'Thỏa thuận'}
                </span>
                {job.location && (
                  <span className="badge">
                    <MapPin size={12} />
                    {job.location}
                  </span>
                )}
                {job.employment_type && (
                  <span className="badge">
                    <Briefcase size={12} />
                    {job.employment_type}
                  </span>
                )}
                {job.is_remote && <span className="badge badge-accent">Làm việc từ xa (Remote)</span>}
                {job.expires_at && (() => {
                  const expDate = new Date(job.expires_at);
                  const isExpired = !Number.isNaN(expDate.getTime()) && expDate.getTime() < Date.now();
                  return (
                    <span className={isExpired ? 'badge badge-amber' : 'badge'}>
                      <Clock size={12} />
                      {isExpired ? 'Đã hết hạn: ' : 'Hạn ứng tuyển: '}
                      {expDate.toLocaleDateString('vi-VN')}
                    </span>
                  );
                })()}
              </div>

              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <button
                  type="button"
                  className={job.is_saved ? 'btn btn-secondary' : 'btn btn-primary'}
                  onClick={() => onToggleSave(job.id, job.is_saved)}
                >
                  {job.is_saved ? <BookmarkCheck size={14} /> : <Bookmark size={14} />}
                  {job.is_saved ? 'Đã lưu vào danh sách' : 'Lưu việc làm này'}
                </button>
                {job.url && (
                  <a
                    href={job.url}
                    target="_blank"
                    rel="noreferrer"
                    className="btn btn-secondary"
                    style={{ textDecoration: 'none' }}
                  >
                    <ExternalLink size={14} />
                    Xem tin tuyển dụng gốc
                  </a>
                )}
              </div>

              <div className="card-elevated" style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--color-text-primary)' }}>
                  Hành động phân tích nhanh cùng Chatbot AI
                </div>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => {
                      onRunAction('match', job);
                      onClose();
                    }}
                  >
                    Đánh giá độ phù hợp
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => {
                      onRunAction('gap', job);
                      onClose();
                    }}
                  >
                    Phân tích khoảng cách kỹ năng
                  </button>
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => {
                      onRunAction('cv', job);
                      onClose();
                    }}
                  >
                    Tạo bản thảo CV chuẩn ATS
                  </button>
                </div>
              </div>

              {job.required_skills.length > 0 && (
                <div>
                  <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 8 }}>Kỹ năng yêu cầu</div>
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    {job.required_skills.map((s) => (
                      <span key={s} className="badge badge-accent">
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {job.preferred_skills.length > 0 && (
                <div>
                  <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 8 }}>Kỹ năng ưu tiên</div>
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    {job.preferred_skills.map((s) => (
                      <span key={s} className="badge">
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              <div>
                <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 8 }}>Mô tả công việc</div>
                <div
                  style={{
                    fontSize: 13,
                    color: 'var(--color-text-secondary)',
                    lineHeight: 1.65,
                    whiteSpace: 'pre-wrap',
                  }}
                >
                  {job.description || 'Chưa có mô tả chi tiết cho vị trí này.'}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
