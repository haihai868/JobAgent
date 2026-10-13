import React from 'react';
import { useApp } from '../../context/AppContext';
import { CheckCircle2, AlertCircle, Info, X } from 'lucide-react';

export const ToastContainer: React.FC = () => {
  const { toasts, removeToast } = useApp();

  if (toasts.length === 0) return null;

  return (
    <div style={{
      position: 'fixed',
      bottom: 24,
      left: 24,
      zIndex: 9999,
      display: 'flex',
      flexDirection: 'column',
      gap: 10,
      maxWidth: 420,
    }}>
      {toasts.map(t => {
        let icon = <Info size={18} color="var(--info)" />;
        let borderColor = 'var(--info)';
        if (t.type === 'success') {
          icon = <CheckCircle2 size={18} color="var(--success)" />;
          borderColor = 'var(--success)';
        } else if (t.type === 'error') {
          icon = <AlertCircle size={18} color="var(--danger)" />;
          borderColor = 'var(--danger)';
        }

        return (
          <div
            key={t.id}
            style={{
              background: 'var(--bg-surface)',
              border: `1px solid ${borderColor}`,
              borderLeft: `4px solid ${borderColor}`,
              borderRadius: 'var(--radius-md)',
              padding: '12px 16px',
              boxShadow: 'var(--shadow-lg)',
              display: 'flex',
              alignItems: 'center',
              gap: 12,
              animation: 'slideInLeft 0.25s ease',
            }}
          >
            {icon}
            <span style={{ fontSize: '0.88rem', color: 'var(--text-main)', flex: 1 }}>{t.message}</span>
            <button
              onClick={() => removeToast(t.id)}
              style={{
                background: 'transparent',
                border: 'none',
                color: 'var(--text-dim)',
                cursor: 'pointer',
                display: 'flex',
              }}
            >
              <X size={16} />
            </button>
          </div>
        );
      })}
    </div>
  );
};
