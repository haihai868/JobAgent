import React from 'react';
import { PendingAction } from '../../types';
import { AlertTriangle, Check, X, Database } from 'lucide-react';

interface PendingActionCardProps {
  action: PendingAction;
  onConfirm: () => void;
  onCancel: () => void;
  disabled?: boolean;
}

export const PendingActionCard: React.FC<PendingActionCardProps> = ({
  action,
  onConfirm,
  onCancel,
  disabled = false,
}) => {
  return (
    <div className="hitl-pending-card">
      <div className="hitl-pending-header">
        <AlertTriangle size={18} color="var(--hitl-border)" />
        <span>YÊU CẦU PHÊ DUYỆT THAO TÁC CƠ SỞ DỮ LIỆU (HITL)</span>
      </div>

      <div className="hitl-pending-body">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8, color: 'var(--text-main)', fontWeight: 600 }}>
          <Database size={15} color="var(--hitl-accent)" />
          <span>Thao tác chuẩn bị thực hiện: <code>{action.tool_name}</code></span>
        </div>
        <p style={{ color: 'var(--text-muted)', lineHeight: 1.6 }}>
          {action.description}
        </p>
      </div>

      <div className="hitl-pending-actions">
        <button
          className="btn btn-outline btn-sm"
          onClick={onCancel}
          disabled={disabled}
        >
          <X size={15} />
          <span>Hủy bỏ</span>
        </button>
        <button
          className="btn btn-hitl btn-sm"
          onClick={onConfirm}
          disabled={disabled}
        >
          <Check size={15} />
          <span>Xác nhận thực hiện</span>
        </button>
      </div>
    </div>
  );
};
