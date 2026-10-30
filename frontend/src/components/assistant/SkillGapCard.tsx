import React, { useState } from 'react';
import { SkillGapData } from '../../types';
import { AlertTriangle, Clock, Target, CheckSquare, ChevronDown, ChevronUp, BookOpen } from 'lucide-react';

interface SkillGapCardProps {
  data: SkillGapData;
}

export const SkillGapCard: React.FC<SkillGapCardProps> = ({ data }) => {
  const [expandedSection, setExpandedSection] = useState<'critical' | 'important' | 'nice' | 'all'>('all');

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
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 12 }}>
        <div>
          <div style={{ fontSize: '0.78rem', color: 'var(--text-dim)', fontWeight: 600, textTransform: 'uppercase', display: 'flex', alignItems: 'center', gap: 5 }}>
            <Target size={14} color="var(--primary)" /> Phân tích lỗ hổng kỹ năng
          </div>
          <h4 style={{ fontSize: '1.05rem', color: 'var(--text-main)', marginTop: 2 }}>{data.job_title}</h4>
          <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>{data.company}</div>
        </div>
        <div style={{ textAlign: 'right' }}>
          <div style={{ fontSize: '1.35rem', fontWeight: 800, color: data.overall_score >= 70 ? 'var(--success)' : 'var(--warning)' }}>
            {data.overall_score}%
          </div>
          <span className="badge badge-primary" style={{ fontSize: '0.68rem' }}>
            ĐÁNH GIÁ CHUẨN
          </span>
        </div>
      </div>

      {/* Readiness Timeline */}
      <div
        style={{
          background: 'rgba(99, 102, 241, 0.08)',
          border: '1px solid rgba(99, 102, 241, 0.2)',
          borderRadius: 'var(--radius-md)',
          padding: '10px 14px',
          marginBottom: 16,
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          fontSize: '0.82rem',
        }}
      >
        <Clock size={16} color="var(--primary)" style={{ flexShrink: 0 }} />
        <div>
          <strong style={{ color: 'var(--primary)' }}>Thời gian sẵn sàng dự kiến:</strong> {data.readiness_timeline}
        </div>
      </div>

      {/* Critical Gaps */}
      {data.critical_gaps && data.critical_gaps.length > 0 && (
        <div style={{ marginBottom: 14 }}>
          <div
            onClick={() => setExpandedSection(expandedSection === 'critical' ? 'all' : 'critical')}
            style={{
              fontSize: '0.85rem',
              fontWeight: 700,
              color: 'var(--danger)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: 8,
              cursor: 'pointer',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <AlertTriangle size={15} /> KỸ NĂNG THEN CHỐT CẦN BỔ SUNG ({data.critical_gaps.length})
            </div>
            {expandedSection === 'critical' ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </div>

          {(expandedSection === 'all' || expandedSection === 'critical') && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {data.critical_gaps.map((item, idx) => (
                <div
                  key={idx}
                  style={{
                    background: 'rgba(239, 68, 68, 0.06)',
                    borderLeft: '3px solid var(--danger)',
                    padding: '8px 12px',
                    borderRadius: '0 var(--radius-sm) var(--radius-sm) 0',
                    fontSize: '0.82rem',
                  }}
                >
                  <div style={{ fontWeight: 700, color: 'var(--text-main)', marginBottom: 2 }}>
                    {item.skill}
                  </div>
                  <div style={{ color: 'var(--text-muted)', marginBottom: 3 }}>
                    <strong>Lý do:</strong> {item.reason}
                  </div>
                  <div style={{ color: 'var(--primary)', display: 'flex', alignItems: 'center', gap: 5 }}>
                    <BookOpen size={13} />
                    <strong>Khuyến nghị:</strong> {item.recommendation}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Important Gaps */}
      {data.important_gaps && data.important_gaps.length > 0 && (
        <div style={{ marginBottom: 14 }}>
          <div
            onClick={() => setExpandedSection(expandedSection === 'important' ? 'all' : 'important')}
            style={{
              fontSize: '0.85rem',
              fontWeight: 700,
              color: 'var(--warning)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: 8,
              cursor: 'pointer',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <AlertTriangle size={15} /> KỸ NĂNG QUAN TRỌNG ({data.important_gaps.length})
            </div>
            {expandedSection === 'important' ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </div>

          {(expandedSection === 'all' || expandedSection === 'important') && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {data.important_gaps.map((item, idx) => (
                <div
                  key={idx}
                  style={{
                    background: 'rgba(245, 158, 11, 0.06)',
                    borderLeft: '3px solid var(--warning)',
                    padding: '8px 12px',
                    borderRadius: '0 var(--radius-sm) var(--radius-sm) 0',
                    fontSize: '0.82rem',
                  }}
                >
                  <div style={{ fontWeight: 700, color: 'var(--text-main)', marginBottom: 2 }}>
                    {item.skill}
                  </div>
                  <div style={{ color: 'var(--text-muted)', marginBottom: 3 }}>
                    <strong>Lý do:</strong> {item.reason}
                  </div>
                  <div style={{ color: 'var(--text-main)', display: 'flex', alignItems: 'center', gap: 5 }}>
                    <BookOpen size={13} color="var(--primary)" />
                    <strong>Khuyến nghị:</strong> {item.recommendation}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Nice-to-have Gaps */}
      {data.nice_to_have_gaps && data.nice_to_have_gaps.length > 0 && (
        <div style={{ marginBottom: 14 }}>
          <div
            onClick={() => setExpandedSection(expandedSection === 'nice' ? 'all' : 'nice')}
            style={{
              fontSize: '0.85rem',
              fontWeight: 700,
              color: 'var(--text-dim)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: 8,
              cursor: 'pointer',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <CheckSquare size={15} /> ĐIỂM CỘNG ƯU TIÊN ({data.nice_to_have_gaps.length})
            </div>
            {expandedSection === 'nice' ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </div>

          {(expandedSection === 'all' || expandedSection === 'nice') && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
              {data.nice_to_have_gaps.map((item, idx) => (
                <div
                  key={idx}
                  style={{
                    background: 'var(--bg-surface)',
                    border: '1px solid var(--border-color)',
                    padding: '8px 12px',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: '0.8rem',
                  }}
                >
                  <strong>{item.skill}:</strong> {item.recommendation || item.reason}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Action Plan */}
      {data.action_plan && data.action_plan.length > 0 && (
        <div
          style={{
            background: 'var(--bg-surface)',
            border: '1px solid var(--border-color)',
            borderRadius: 'var(--radius-md)',
            padding: '12px 14px',
            marginTop: 12,
          }}
        >
          <div style={{ fontSize: '0.82rem', fontWeight: 700, color: 'var(--primary)', marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
            <CheckSquare size={15} /> KẾ HOẠCH HÀNH ĐỘNG 4 BƯỚC
          </div>
          <ol style={{ paddingLeft: 18, margin: 0, fontSize: '0.82rem', color: 'var(--text-main)', lineHeight: 1.6 }}>
            {data.action_plan.map((step, idx) => (
              <li key={idx} style={{ marginBottom: 4 }}>
                {step}
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
};

