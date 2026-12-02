import React, { useState } from 'react';
import {
  Banknote,
  Bookmark,
  Briefcase,
  Calendar,
  Clock,
  FileText,
  MapPin,
  Scale,
  Target,
  Trash2,
  TrendingUp,
} from 'lucide-react';
import type {
  JobComparisonResponse,
  JobItemResponse,
  SavedJobResponse,
} from '../../types/api';

interface SavedJobsViewProps {
  isAuthenticated: boolean;
  savedJobs: SavedJobResponse[];
  loading: boolean;
  comparison: JobComparisonResponse | null;
  comparing: boolean;
  onUnsave: (jobId: string) => Promise<void>;
  onCompare: (jobIds: string[]) => Promise<void>;
  onQuickAction: (action: 'match' | 'gap' | 'cv', job: JobItemResponse, index: number) => void;
  onRequireAuth: () => void;
}

const NOTES_STORAGE_KEY = 'jobagent_saved_job_notes';

function loadNotes(): Record<string, string> {
  try {
    return JSON.parse(localStorage.getItem(NOTES_STORAGE_KEY) || '{}') as Record<string, string>;
  } catch {
    return {};
  }
}

export const SavedJobsView: React.FC<SavedJobsViewProps> = ({
  isAuthenticated,
  savedJobs,
  loading,
  comparison,
  comparing,
  onUnsave,
  onCompare,
  onQuickAction,
  onRequireAuth,
}) => {
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [notes, setNotes] = useState<Record<string, string>>(() => loadNotes());

  if (!isAuthenticated) {
    return (
      <div className="card empty-state">
        <Bookmark size={28} />
        <h2 style={{ margin: 0, fontSize: 17, color: 'var(--color-text-primary)' }}>
          Đăng nhập để theo dõi việc làm đã lưu và so sánh cơ hội
        </h2>
        <p style={{ margin: 0, maxWidth: 440, fontSize: 13 }}>
          Quản lý danh sách rút gọn, ghi chú cá nhân và đặt 2 đến 5 công việc cạnh nhau để đối chiếu.
        </p>
        <button type="button" className="btn btn-primary" onClick={onRequireAuth}>
          Đăng nhập ngay
        </button>
      </div>
    );
  }

  const toggleSelect = (jobId: string) => {
    setSelectedIds((prev) => {
      if (prev.includes(jobId)) return prev.filter((id) => id !== jobId);
      if (prev.length >= 5) return prev;
      return [...prev, jobId];
    });
  };

  const updateNote = (jobId: string, val: string) => {
    const next = { ...notes, [jobId]: val };
    setNotes(next);
    localStorage.setItem(NOTES_STORAGE_KEY, JSON.stringify(next));
  };

  const handleRunCompare = () => {
    const ids =
      selectedIds.length >= 2
        ? selectedIds
        : savedJobs.slice(0, Math.min(3, savedJobs.length)).map((s) => s.job.id);
    if (ids.length >= 2) {
      setSelectedIds(ids);
      void onCompare(ids);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Việc làm đã lưu & So sánh cơ hội</h1>
          <p className="page-subtitle">
            Theo dõi ghi chú ứng tuyển cá nhân, xem thông báo mới và đối sánh nhiều vị trí cạnh nhau.
          </p>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="btn btn-primary"
            disabled={comparing || savedJobs.length < 2}
            onClick={handleRunCompare}
          >
            <Scale size={14} />
            {comparing
              ? 'Đang so sánh...'
              : selectedIds.length >= 2
                ? `So sánh ${selectedIds.length} vị trí đã chọn`
                : 'So sánh các vị trí đã lưu'}
          </button>
        </div>
      </div>

      {/* Saved Jobs Grid */}
      {loading ? (
        <div className="card empty-state">Đang tải danh sách việc làm đã lưu...</div>
      ) : savedJobs.length === 0 ? (
        <div className="card empty-state">
          <Bookmark size={24} />
          <div>Bạn chưa lưu công việc nào. Hãy lưu ít nhất 2 vị trí để sử dụng bảng so sánh.</div>
        </div>
      ) : (
        <div className="overview-two-col">
          {savedJobs.map((item, idx) => {
            const j = item.job;
            const isChecked = selectedIds.includes(j.id);
            return (
              <article
                key={item.saved_id}
                className={`card job-card ${isChecked ? 'selected' : ''}`}
              >
                <div className="job-card-top">
                  <span className="badge badge-index">#{idx + 1}</span>
                  <h3 className="job-card-title" style={{ cursor: 'default' }}>
                    {j.title} — {j.company}
                  </h3>
                  {j.is_remote && <span className="badge badge-accent">Remote</span>}
                  <button
                    type="button"
                    className={`chip-btn ${isChecked ? 'active' : ''}`}
                    onClick={() => toggleSelect(j.id)}
                  >
                    {isChecked ? 'Đã chọn so sánh' : 'Chọn so sánh'}
                  </button>
                </div>

                <div className="job-meta-line" style={{ fontSize: 12 }}>
                  <span className={j.salary_range ? 'badge badge-emerald' : 'badge'} style={{ fontSize: 11.5 }}>
                    <Banknote size={12} />
                    {j.salary_range || 'Thỏa thuận'}
                  </span>
                  {j.location && (
                    <span className="job-meta-item">
                      <MapPin size={12} />
                      {j.location}
                    </span>
                  )}
                  {j.employment_type && (
                    <span className="job-meta-item">
                      <Briefcase size={12} />
                      {j.employment_type}
                    </span>
                  )}
                  <span className="job-meta-item">
                    <Calendar size={12} />
                    Đã lưu {new Date(item.saved_at).toLocaleDateString('vi-VN')}
                  </span>
                  {j.expires_at && (() => {
                    const expDate = new Date(j.expires_at);
                    const isExpired = !Number.isNaN(expDate.getTime()) && expDate.getTime() < Date.now();
                    return (
                      <span
                        className={isExpired ? 'badge badge-amber' : 'job-meta-item'}
                        style={isExpired ? { fontSize: 11.5 } : undefined}
                      >
                        <Clock size={12} />
                        {isExpired ? 'Hết hạn: ' : 'Hạn: '}
                        {expDate.toLocaleDateString('vi-VN')}
                      </span>
                    );
                  })()}
                </div>

                <input
                  className="input"
                  style={{ height: 34, fontSize: 12, backgroundColor: 'var(--color-bg-elevated)' }}
                  placeholder="Ghi chú ứng tuyển cá nhân (vd: đã chuẩn bị CV tiếng Anh, dự kiến nộp thứ Năm)..."
                  value={notes[j.id] || ''}
                  onChange={(e) => updateNote(j.id, e.target.value)}
                />

                <div className="job-action-pills">
                  <button
                    type="button"
                    className="job-action-btn job-action-btn--match"
                    onClick={() => onQuickAction('match', j, idx + 1)}
                  >
                    <Target size={13} />
                    Đánh giá độ phù hợp
                  </button>
                  <button
                    type="button"
                    className="job-action-btn job-action-btn--gap"
                    onClick={() => onQuickAction('gap', j, idx + 1)}
                  >
                    <TrendingUp size={13} />
                    Phân tích khoảng cách kỹ năng
                  </button>
                  <button
                    type="button"
                    className="job-action-btn job-action-btn--cv"
                    onClick={() => onQuickAction('cv', j, idx + 1)}
                  >
                    <FileText size={13} />
                    Tạo bản thảo CV
                  </button>
                  <button
                    type="button"
                    className="job-action-btn job-action-btn--danger"
                    onClick={() => {
                      setSelectedIds((prev) => prev.filter((id) => id !== j.id));
                      void onUnsave(j.id);
                    }}
                  >
                    <Trash2 size={13} />
                    Bỏ lưu
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Multi-Job Comparison Table */}
      <div className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <strong style={{ fontSize: 15 }}>Bảng so sánh chi tiết các cơ hội việc làm</strong>
          {comparison && (
            <span className="badge badge-accent">
              Khuyến nghị ưu tiên: {comparison.best_choice.job_title} ({comparison.best_choice.company})
            </span>
          )}
        </div>

        {!comparison ? (
          <div className="card-elevated empty-state" style={{ padding: '28px 16px' }}>
            <Scale size={22} />
            <div style={{ fontSize: 13 }}>
              Chọn từ 2 đến 5 công việc ở danh sách trên và bấm <strong>So sánh</strong> để xem bảng đối chiếu chi tiết.
            </div>
          </div>
        ) : (
          <>
            <div style={{ overflowX: 'auto' }}>
              <table className="compare-table">
                <thead>
                  <tr>
                    <th>Tiêu chí đối chiếu</th>
                    {comparison.ranking.map((item) => (
                      <th key={item.job_id}>
                        <div>
                          #{item.rank} {item.job_title}
                        </div>
                        <div style={{ fontWeight: 400, color: 'var(--color-text-secondary)', marginTop: 2 }}>
                          {item.company}
                        </div>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>Độ phù hợp tổng thể</td>
                    {comparison.ranking.map((item) => (
                      <td
                        key={item.job_id}
                        style={{
                          fontWeight: 600,
                          color:
                            item.job_id === comparison.best_choice.job_id
                              ? 'var(--color-brand-text)'
                              : 'var(--color-text-primary)',
                        }}
                      >
                        {item.score}% • {item.fit_level}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td>Địa điểm & Hình thức</td>
                    {comparison.ranking.map((item) => (
                      <td key={item.job_id}>
                        {[item.location, item.employment_type, item.is_remote ? 'Remote' : null]
                          .filter(Boolean)
                          .join(' • ') || 'Chưa nêu rõ'}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td>Điểm mạnh đã đáp ứng</td>
                    {comparison.ranking.map((item) => (
                      <td key={item.job_id}>
                        {item.key_strengths.length > 0 ? item.key_strengths.join(', ') : 'Chưa có dữ liệu'}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td>Kỹ năng cần bổ sung</td>
                    {comparison.ranking.map((item) => (
                      <td key={item.job_id}>
                        {item.key_gaps.length > 0 ? item.key_gaps.join(', ') : 'Đáp ứng đủ'}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td>Xác suất trúng tuyển ngắn hạn</td>
                    {comparison.ranking.map((item) => (
                      <td key={item.job_id}>{item.immediate_win_probability || 'Trung bình'}</td>
                    ))}
                  </tr>
                  <tr>
                    <td>Kỹ năng mở rộng (Growth skills)</td>
                    {comparison.ranking.map((item) => (
                      <td key={item.job_id}>
                        {item.growth_skills && item.growth_skills.length > 0
                          ? item.growth_skills.join(', ')
                          : 'Nền tảng ổn định'}
                      </td>
                    ))}
                  </tr>
                </tbody>
              </table>
            </div>
            {comparison.tradeoff_analysis && (
              <div
                className="card-elevated"
                style={{
                  padding: '12px 14px',
                  fontSize: 12.5,
                  color: 'var(--color-text-secondary)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 6,
                }}
              >
                <div>
                  <strong style={{ color: 'var(--color-text-primary)' }}>Phù hợp ngắn hạn nhất: </strong>
                  {comparison.tradeoff_analysis.best_immediate_fit_title} —{' '}
                  {comparison.tradeoff_analysis.best_immediate_fit_reason}
                </div>
                <div>
                  <strong style={{ color: 'var(--color-brand-text)' }}>Tiềm năng phát triển dài hạn: </strong>
                  {comparison.tradeoff_analysis.best_long_term_growth_title} —{' '}
                  {comparison.tradeoff_analysis.best_long_term_growth_reason}
                </div>
                {comparison.tradeoff_analysis.application_strategy.length > 0 && (
                  <ul style={{ margin: '2px 0 0', paddingLeft: 18, fontSize: 12 }}>
                    {comparison.tradeoff_analysis.application_strategy.map((step, i) => (
                      <li key={i}>{step}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}
            {comparison.summary_advice && (
              <div
                className="card-elevated"
                style={{ padding: '10px 12px', fontSize: 12.5, color: 'var(--color-text-secondary)' }}
              >
                <strong style={{ color: 'var(--color-text-primary)' }}>Nhận xét tổng hợp: </strong>
                {comparison.summary_advice}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};
