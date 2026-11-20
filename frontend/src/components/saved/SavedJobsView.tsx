import React, { useState } from 'react';
import { Bell, Bookmark, CheckCheck, Scale, Trash2 } from 'lucide-react';
import type {
  JobComparisonResponse,
  JobItemResponse,
  NotificationResponse,
  SavedJobResponse,
} from '../../types/api';

interface SavedJobsViewProps {
  isAuthenticated: boolean;
  savedJobs: SavedJobResponse[];
  loading: boolean;
  notifications: NotificationResponse[];
  unreadCount: number;
  comparison: JobComparisonResponse | null;
  comparing: boolean;
  onUnsave: (jobId: string) => Promise<void>;
  onCompare: (jobIds: string[]) => Promise<void>;
  onQuickAction: (action: 'match' | 'gap' | 'cv', job: JobItemResponse, index: number) => void;
  onMarkNotifRead: (id: string) => void;
  onMarkAllNotifRead: () => void;
  onDeleteNotif: (id: string) => void;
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
  notifications,
  unreadCount,
  comparison,
  comparing,
  onUnsave,
  onCompare,
  onQuickAction,
  onMarkNotifRead,
  onMarkAllNotifRead,
  onDeleteNotif,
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
          <span className="badge badge-accent">{unreadCount} thông báo chưa đọc</span>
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

      {/* Upper Split: Shortlist + Notifications Panel */}
      <div className="two-col-saved">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {loading ? (
            <div className="card empty-state">Đang tải danh sách việc làm đã lưu...</div>
          ) : savedJobs.length === 0 ? (
            <div className="card empty-state">
              <Bookmark size={24} />
              <div>Bạn chưa lưu công việc nào. Hãy lưu ít nhất 2 vị trí để sử dụng bảng so sánh.</div>
            </div>
          ) : (
            savedJobs.map((item, idx) => {
              const j = item.job;
              const isChecked = selectedIds.includes(j.id);
              return (
                <div
                  key={item.saved_id}
                  className={`card ${isChecked ? 'selected' : ''}`}
                  style={{
                    padding: '14px 16px',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 10,
                    borderColor: isChecked ? 'var(--color-brand-primary)' : undefined,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                    <span className="badge badge-index">#{idx + 1}</span>
                    <strong style={{ flex: 1, fontSize: 14 }}>
                      {j.title} — {j.company}
                    </strong>
                    <button
                      type="button"
                      className={`chip-btn ${isChecked ? 'active' : ''}`}
                      onClick={() => toggleSelect(j.id)}
                    >
                      {isChecked ? 'Đã chọn so sánh' : 'Chọn so sánh'}
                    </button>
                  </div>

                  <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                    {[
                      j.location,
                      j.employment_type,
                      j.is_remote ? 'Remote' : null,
                      `Đã lưu ${new Date(item.saved_at).toLocaleDateString('vi-VN')}`,
                    ]
                      .filter(Boolean)
                      .join(' • ')}
                  </div>

                  <input
                    className="input"
                    style={{ height: 34, fontSize: 12, backgroundColor: 'var(--color-bg-elevated)' }}
                    placeholder="Ghi chú ứng tuyển cá nhân (vd: đã chuẩn bị CV tiếng Anh, dự kiến nộp thứ Năm)..."
                    value={notes[j.id] || ''}
                    onChange={(e) => updateNote(j.id, e.target.value)}
                  />

                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => onQuickAction('gap', j, idx + 1)}
                    >
                      Phân tích khoảng cách kỹ năng
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => onQuickAction('cv', j, idx + 1)}
                    >
                      Tạo bản thảo CV
                    </button>
                    <button
                      type="button"
                      className="btn btn-outline-muted btn-sm"
                      onClick={() => {
                        setSelectedIds((prev) => prev.filter((id) => id !== j.id));
                        void onUnsave(j.id);
                      }}
                    >
                      <Trash2 size={12} />
                      Bỏ lưu
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Notifications Panel */}
        <div className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 14, fontWeight: 600 }}>
              <Bell size={15} style={{ color: 'var(--color-brand-text)' }} />
              <span>Thông báo gần đây</span>
            </div>
            {unreadCount > 0 && (
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                style={{ fontSize: 11, height: 26 }}
                onClick={onMarkAllNotifRead}
              >
                <CheckCheck size={12} />
                Đánh dấu đã đọc
              </button>
            )}
          </div>

          {notifications.length === 0 ? (
            <div style={{ fontSize: 12, color: 'var(--color-text-muted)', padding: '16px 0', textAlign: 'center' }}>
              Chưa có thông báo mới.
            </div>
          ) : (
            notifications.slice(0, 6).map((n) => (
              <div
                key={n.id}
                style={{
                  padding: '9px 11px',
                  borderRadius: 'var(--radius-md)',
                  backgroundColor: n.is_read ? 'var(--color-bg-app)' : 'var(--color-bg-accent-subtle)',
                  border: `1px solid ${n.is_read ? 'var(--color-border-subtle)' : 'var(--color-positive-border)'}`,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 3,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
                  <span
                    style={{ fontSize: 12, fontWeight: 600, cursor: !n.is_read ? 'pointer' : 'default' }}
                    onClick={() => !n.is_read && onMarkNotifRead(n.id)}
                  >
                    {n.title}
                  </span>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    style={{ height: 20, padding: '0 4px' }}
                    onClick={() => onDeleteNotif(n.id)}
                    aria-label="Xóa thông báo"
                  >
                    <Trash2 size={11} />
                  </button>
                </div>
                <div style={{ fontSize: 11.5, color: 'var(--color-text-secondary)', lineHeight: 1.45 }}>
                  {n.content}
                </div>
              </div>
            ))
          )}
        </div>
      </div>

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
