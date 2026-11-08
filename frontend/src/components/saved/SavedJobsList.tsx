import React, { useState } from 'react';
import { useApp } from '../../context/AppContext';
import { useAuth } from '../../context/AuthContext';
import { Bookmark, Sparkles, Building2, MapPin, Trash2, Edit3, Check, ExternalLink } from 'lucide-react';
import { JobDetailModal } from '../jobs/JobDetailModal';
import { Job, SavedJob } from '../../types';

export const SavedJobsList: React.FC = () => {
  const { savedJobs, toggleSaveJob, updateJobNote, openAIDrawerWithPrompt, setActiveTab } = useApp();
  const { isAuthenticated, openAuthModal } = useAuth();
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);
  const [editingNoteId, setEditingNoteId] = useState<string | null>(null);
  const [noteText, setNoteText] = useState<string>('');

  if (!isAuthenticated) {
    return (
      <div style={{ textAlign: 'center', padding: '64px 20px' }}>
        <div className="card" style={{ maxWidth: 520, margin: '0 auto', padding: '48px 32px', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 16 }}>
          <div style={{ width: 64, height: 64, borderRadius: '50%', background: 'rgba(99, 102, 241, 0.1)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--primary)' }}>
            <Bookmark size={32} />
          </div>
          <h2 style={{ fontSize: '1.35rem', color: 'var(--text-main)', margin: 0 }}>
            Việc làm đã lưu
          </h2>
          <p style={{ fontSize: '0.9rem', color: 'var(--text-muted)', lineHeight: 1.6, margin: 0 }}>
            Danh sách việc làm quan tâm (Shortlist) và các ghi chú chuẩn bị phỏng vấn được gắn liền với tài khoản cá nhân. Vui lòng đăng nhập để xem danh sách của bạn.
          </p>
          <button className="btn btn-primary" onClick={() => openAuthModal('login')} style={{ marginTop: 8 }}>
            Đăng nhập để xem việc làm đã lưu
          </button>
        </div>
      </div>
    );
  }

  const handleStartEditNote = (saved: SavedJob) => {
    setEditingNoteId(saved.id);
    setNoteText(saved.note || '');
  };

  const handleSaveNote = async (savedId: string) => {
    await updateJobNote(savedId, noteText);
    setEditingNoteId(null);
  };

  return (
    <div>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 28 }}>
        <div>
          <h1 style={{ fontSize: '1.6rem', color: 'var(--text-main)', marginBottom: 6 }}>
            Việc làm đã lưu ({savedJobs.length})
          </h1>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            Danh sách việc làm quan tâm (Shortlist) của bạn. Bạn có thể thêm ghi chú riêng cho từng vị trí
            để theo dõi lộ trình chuẩn bị CV và phỏng vấn.
          </p>
        </div>
        <button className="btn btn-outline" onClick={() => setActiveTab('jobs')}>
          Tìm thêm việc làm
        </button>
      </div>

      {savedJobs.length === 0 ? (
        <div
          className="card"
          style={{
            textAlign: 'center',
            padding: '64px 20px',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: 16,
          }}
        >
          <div
            style={{
              width: 64,
              height: 64,
              borderRadius: '50%',
              background: 'var(--bg-surface-elevated)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--text-muted)',
            }}
          >
            <Bookmark size={32} />
          </div>
          <div>
            <h3 style={{ fontSize: '1.1rem', color: 'var(--text-main)', marginBottom: 6 }}>
              Chưa có công việc nào trong danh sách lưu
            </h3>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', maxWidth: 420 }}>
              Khi duyệt qua các việc làm, hãy bấm nút Lưu để theo dõi và chuẩn bị nộp hồ sơ sau này!
            </p>
          </div>
          <button className="btn btn-primary" onClick={() => setActiveTab('jobs')}>
            Khám phá việc làm ngay
          </button>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
          {savedJobs.map(saved => {
            const job = saved.job;
            const isEditing = editingNoteId === saved.id;

            return (
              <div
                key={saved.id}
                className="card"
                style={{
                  padding: '22px 26px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 16,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                  <div>
                    <h3
                      style={{ fontSize: '1.15rem', color: 'var(--text-main)', marginBottom: 6, cursor: 'pointer' }}
                      onClick={() => setSelectedJob(job)}
                    >
                      {job.title}
                    </h3>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 12, fontSize: '0.86rem', color: 'var(--text-muted)' }}>
                      <span style={{ display: 'flex', alignItems: 'center', gap: 5, color: 'var(--primary)', fontWeight: 600 }}>
                        <Building2 size={15} /> {job.company}
                      </span>
                      <span>•</span>
                      <span style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                        <MapPin size={15} /> {job.location}
                      </span>
                      <span>•</span>
                      <span className="badge badge-info">{job.workplace_type}</span>
                    </div>
                  </div>

                  <div style={{ textAlign: 'right' }}>
                    <div style={{ color: 'var(--primary)', fontWeight: 800, fontSize: '1rem' }}>
                      {job.min_salary && job.max_salary
                        ? `${(job.min_salary / 1000000).toFixed(0)}M - ${(job.max_salary / 1000000).toFixed(0)}M ${job.salary_currency}`
                        : 'Thỏa thuận'}
                    </div>
                    <div style={{ fontSize: '0.74rem', color: 'var(--text-dim)' }}>
                      Đã lưu: {new Date(saved.created_at).toLocaleDateString('vi-VN')}
                    </div>
                  </div>
                </div>

                {/* Personal Note Box */}
                <div
                  style={{
                    background: 'var(--bg-surface-elevated)',
                    border: '1px solid var(--border-color)',
                    borderRadius: 'var(--radius-md)',
                    padding: '12px 16px',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                    <span style={{ fontSize: '0.78rem', color: 'var(--text-dim)', fontWeight: 700, textTransform: 'uppercase' }}>
                      Ghi chú cá nhân
                    </span>
                    {!isEditing && (
                      <button
                        className="btn btn-outline btn-sm"
                        style={{ padding: '2px 8px', fontSize: '0.75rem' }}
                        onClick={() => handleStartEditNote(saved)}
                      >
                        <Edit3 size={12} /> Sửa ghi chú
                      </button>
                    )}
                  </div>

                  {isEditing ? (
                    <div style={{ display: 'flex', gap: 8, marginTop: 4 }}>
                      <input
                        type="text"
                        className="form-input"
                        value={noteText}
                        onChange={e => setNoteText(e.target.value)}
                        placeholder="Thêm ghi chú (vd: Cần sửa CV theo yêu cầu K8s...)"
                      />
                      <button className="btn btn-primary btn-sm" onClick={() => handleSaveNote(saved.id)}>
                        <Check size={14} /> Lưu
                      </button>
                    </div>
                  ) : (
                    <p style={{ fontSize: '0.86rem', color: saved.note ? 'var(--text-main)' : 'var(--text-dim)', fontStyle: saved.note ? 'normal' : 'italic' }}>
                      {saved.note || 'Chưa có ghi chú nào...'}
                    </p>
                  )}
                </div>

                {/* Actions Footer */}
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: 8, borderTop: '1px solid var(--border-color)' }}>
                  <button className="btn btn-outline btn-sm" onClick={() => setSelectedJob(job)}>
                    Xem chi tiết JD
                  </button>

                  <div style={{ display: 'flex', gap: 10 }}>
                    <button
                      className="btn btn-secondary btn-sm"
                      onClick={() => openAIDrawerWithPrompt(`Phân tích skill gap của tôi với công việc đã lưu '${job.title}' tại '${job.company}'`)}
                    >
                      <Sparkles size={14} color="var(--hitl-accent)" />
                      <span>Phân tích Skill Gap (AI)</span>
                    </button>

                    <button
                      className="btn btn-danger btn-sm"
                      onClick={() => toggleSaveJob(job.id)}
                      title="Gỡ công việc khỏi danh sách lưu"
                    >
                      <Trash2 size={14} />
                      <span>Bỏ lưu</span>
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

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
