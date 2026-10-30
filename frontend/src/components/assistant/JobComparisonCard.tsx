import React from 'react';
import { ComparisonData } from '../../types';
import { Award, CheckCircle2, AlertCircle, MapPin, Briefcase, Sparkles } from 'lucide-react';

interface JobComparisonCardProps {
  data: ComparisonData;
  onSelectJob?: (jobId: string) => void;
}

export const JobComparisonCard: React.FC<JobComparisonCardProps> = ({ data, onSelectJob }) => {
  return (
    <div
      style={{
        background: 'var(--bg-surface-elevated)',
        border: '1px solid var(--border-color)',
        borderRadius: 'var(--radius-lg)',
        padding: '18px 20px',
        margin: '14px 0',
      }}
    >
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
        <div>
          <div style={{ fontSize: '0.78rem', color: 'var(--text-dim)', fontWeight: 600, textTransform: 'uppercase', display: 'flex', alignItems: 'center', gap: 5 }}>
            <Sparkles size={14} color="var(--primary)" /> So sánh cơ hội việc làm
          </div>
          <h4 style={{ fontSize: '1.05rem', color: 'var(--text-main)', marginTop: 2 }}>
            Đối chiếu {data.total_jobs} vị trí tuyển dụng
          </h4>
        </div>
        <span className="badge badge-primary" style={{ fontSize: '0.72rem' }}>
          {data.ranking.length} CƠ HỘI
        </span>
      </div>

      {/* Best Choice Highlight */}
      {data.best_choice && (
        <div
          style={{
            background: 'linear-gradient(135deg, rgba(99, 102, 241, 0.12), rgba(139, 92, 246, 0.12))',
            border: '1.5px solid var(--primary)',
            borderRadius: 'var(--radius-md)',
            padding: '14px 16px',
            marginBottom: 16,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--primary)', fontWeight: 700, fontSize: '0.85rem', marginBottom: 6 }}>
            <Award size={18} /> LỰA CHỌN TỐI ƯU NHẤT: #{data.best_choice.rank} {data.best_choice.job_title}
          </div>
          <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', marginBottom: 8 }}>
            <strong>{data.best_choice.company}</strong> — Độ phù hợp đạt <strong>{data.best_choice.score}%</strong> ({data.best_choice.fit_level})
          </div>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {data.best_choice.key_strengths.slice(0, 2).map((str, idx) => (
              <span key={idx} className="badge badge-success" style={{ fontSize: '0.72rem' }}>
                ✓ {str}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Ranking List */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 16 }}>
        {data.ranking.map((item) => (
          <div
            key={item.job_id}
            onClick={() => onSelectJob && onSelectJob(item.job_id)}
            style={{
              background: 'var(--bg-surface)',
              border: item.rank === 1 ? '1.5px solid var(--primary)' : '1px solid var(--border-color)',
              borderRadius: 'var(--radius-md)',
              padding: '12px 14px',
              cursor: onSelectJob ? 'pointer' : 'default',
              transition: 'all 0.2s ease',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 6 }}>
              <div>
                <span
                  style={{
                    display: 'inline-block',
                    width: 22,
                    height: 22,
                    borderRadius: '50%',
                    background: item.rank === 1 ? 'var(--primary)' : 'var(--bg-surface-elevated)',
                    color: item.rank === 1 ? '#fff' : 'var(--text-muted)',
                    textAlign: 'center',
                    lineHeight: '22px',
                    fontSize: '0.75rem',
                    fontWeight: 800,
                    marginRight: 8,
                  }}
                >
                  {item.rank}
                </span>
                <strong style={{ fontSize: '0.9rem', color: 'var(--text-main)' }}>{item.job_title}</strong>
                <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginLeft: 30, marginTop: 2 }}>
                  {item.company}
                </div>
              </div>
              <div style={{ textAlign: 'right' }}>
                <div style={{ fontSize: '1.15rem', fontWeight: 800, color: 'var(--primary)' }}>
                  {item.score}%
                </div>
                <span className="badge badge-secondary" style={{ fontSize: '0.65rem' }}>
                  {item.fit_level}
                </span>
              </div>
            </div>

            <div style={{ display: 'flex', gap: 12, fontSize: '0.75rem', color: 'var(--text-dim)', marginLeft: 30, marginBottom: 8 }}>
              {item.location && (
                <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                  <MapPin size={12} /> {item.location}
                </span>
              )}
              {item.employment_type && (
                <span style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                  <Briefcase size={12} /> {item.employment_type}
                </span>
              )}
              {item.is_remote && (
                <span className="badge badge-info" style={{ fontSize: '0.65rem' }}>Remote</span>
              )}
            </div>

            {/* Strengths & Gaps mini list */}
            <div style={{ marginLeft: 30, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, fontSize: '0.75rem' }}>
              <div>
                <div style={{ color: 'var(--success)', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4, marginBottom: 2 }}>
                  <CheckCircle2 size={12} /> Thế mạnh:
                </div>
                <div style={{ color: 'var(--text-muted)' }}>
                  {item.key_strengths.slice(0, 2).join(', ') || 'Đang cập nhật'}
                </div>
              </div>
              <div>
                <div style={{ color: 'var(--warning)', fontWeight: 600, display: 'flex', alignItems: 'center', gap: 4, marginBottom: 2 }}>
                  <AlertCircle size={12} /> Cần bổ sung:
                </div>
                <div style={{ color: 'var(--text-muted)' }}>
                  {item.key_gaps.slice(0, 2).join(', ') || 'Không đáng kể'}
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Summary Advice */}
      {data.summary_advice && (
        <div
          style={{
            background: 'var(--primary-light)',
            border: '1px solid rgba(99, 102, 241, 0.25)',
            borderRadius: 'var(--radius-md)',
            padding: '10px 14px',
            fontSize: '0.82rem',
            color: 'var(--text-main)',
            lineHeight: 1.5,
          }}
        >
          <strong>Lời khuyên tổng kết:</strong> {data.summary_advice}
        </div>
      )}
    </div>
  );
};

