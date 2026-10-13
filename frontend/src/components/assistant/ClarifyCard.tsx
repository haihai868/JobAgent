import React from 'react';
import { ClarifyData } from '../../types';
import { HelpCircle } from 'lucide-react';

interface ClarifyCardProps {
  data: ClarifyData;
  onSelectOption: (option: string) => void;
}

export const ClarifyCard: React.FC<ClarifyCardProps> = ({ data, onSelectOption }) => {
  const quickOptions = [
    'Hà Nội',
    'TP. Hồ Chí Minh',
    'Remote 100%',
    'Fresher',
    'Junior (1-2 năm)',
    'Mid-level (3+ năm)',
  ];

  return (
    <div
      style={{
        background: 'var(--bg-surface-elevated)',
        border: '1px solid var(--border-color)',
        borderRadius: 'var(--radius-lg)',
        padding: '16px 18px',
        margin: '12px 0',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--warning)', fontWeight: 700, fontSize: '0.88rem', marginBottom: 8 }}>
        <HelpCircle size={16} />
        <span>THÔNG TIN CẦN LÀM RÕ (CONVERSATIONAL HITL)</span>
      </div>

      <p style={{ fontSize: '0.88rem', color: 'var(--text-main)', marginBottom: 12 }}>
        {data.message}
      </p>

      {data.missing_fields.length > 0 && (
        <ul style={{ paddingLeft: 20, marginBottom: 12, fontSize: '0.82rem', color: 'var(--text-muted)' }}>
          {data.missing_fields.map((f, i) => (
            <li key={i}>{f}</li>
          ))}
        </ul>
      )}

      <div style={{ fontSize: '0.78rem', color: 'var(--text-dim)', marginBottom: 6, fontWeight: 600 }}>
        Bấm chọn nhanh câu trả lời:
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
        {quickOptions.map(opt => (
          <button
            key={opt}
            className="chip"
            onClick={() => onSelectOption(opt)}
          >
            {opt}
          </button>
        ))}
      </div>
    </div>
  );
};
