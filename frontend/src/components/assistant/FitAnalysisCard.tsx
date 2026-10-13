import React from 'react';
import { FitAnalysisData } from '../../types';
import { CheckCircle2, AlertCircle, Sparkles, TrendingUp } from 'lucide-react';

interface FitAnalysisCardProps {
  data: FitAnalysisData;
}

export const FitAnalysisCard: React.FC<FitAnalysisCardProps> = ({ data }) => {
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
      {/* Title & Score Bar */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
        <div>
          <div style={{ fontSize: '0.78rem', color: 'var(--text-dim)', fontWeight: 600, textTransform: 'uppercase' }}>
            Đánh giá độ tương thích
          </div>
          <h4 style={{ fontSize: '0.98rem', color: 'var(--text-main)' }}>{data.job_title}</h4>
        </div>
        <div style={{ textAlign: 'right' }}>
          <div style={{ fontSize: '1.4rem', fontWeight: 800, color: 'var(--primary)' }}>
            {data.score}%
          </div>
          <span className="badge badge-success" style={{ fontSize: '0.7rem' }}>
            RẤT PHÙ HỢP
          </span>
        </div>
      </div>

      {/* Progress Bar */}
      <div
        style={{
          width: '100%',
          height: 8,
          background: 'var(--border-color)',
          borderRadius: 'var(--radius-full)',
          overflow: 'hidden',
          marginBottom: 16,
        }}
      >
        <div
          style={{
            width: `${data.score}%`,
            height: '100%',
            background: 'linear-gradient(90deg, var(--primary), var(--hitl-accent))',
            borderRadius: 'var(--radius-full)',
          }}
        />
      </div>

      {/* Strengths */}
      <div style={{ marginBottom: 14 }}>
        <div style={{ fontSize: '0.82rem', fontWeight: 700, color: 'var(--success)', display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6 }}>
          <CheckCircle2 size={15} /> THẾ MẠNH ĐÁP ỨNG TỐT (STRENGTHS)
        </div>
        <ul style={{ paddingLeft: 18, fontSize: '0.82rem', color: 'var(--text-muted)', lineHeight: 1.5 }}>
          {data.strengths.map((s, i) => (
            <li key={i} style={{ marginBottom: 4 }}>{s}</li>
          ))}
        </ul>
      </div>

      {/* Skill Gaps */}
      <div style={{ marginBottom: 14 }}>
        <div style={{ fontSize: '0.82rem', fontWeight: 700, color: 'var(--warning)', display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6 }}>
          <AlertCircle size={15} /> LỖ HỔNG KỸ NĂNG CẦN BỔ SUNG (SKILL GAPS)
        </div>
        <ul style={{ paddingLeft: 18, fontSize: '0.82rem', color: 'var(--text-muted)', lineHeight: 1.5 }}>
          {data.skill_gaps.map((g, i) => (
            <li key={i} style={{ marginBottom: 4 }}>{g}</li>
          ))}
        </ul>
      </div>

      {/* Advice */}
      <div
        style={{
          background: 'var(--primary-light)',
          border: '1px solid rgba(99, 102, 241, 0.25)',
          borderRadius: 'var(--radius-md)',
          padding: '10px 14px',
          fontSize: '0.82rem',
          color: 'var(--text-main)',
          lineHeight: 1.5,
          display: 'flex',
          gap: 10,
          alignItems: 'flex-start',
        }}
      >
        <Sparkles size={16} color="var(--primary)" style={{ flexShrink: 0, marginTop: 2 }} />
        <div>
          <strong>Lời khuyên chuẩn bị:</strong> {data.advice}
        </div>
      </div>
    </div>
  );
};
