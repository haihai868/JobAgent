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
  const getActionTitle = (toolName: string) => {
    switch (toolName) {
      case 'save_job':
        return 'Lưu công việc vào danh sách theo dõi';
      case 'update_user_profile_by_id':
        return 'Cập nhật thông tin hồ sơ cá nhân';
      case 'delete_saved_job':
        return 'Gỡ công việc khỏi danh sách theo dõi';
      default:
        return 'Cập nhật thông tin tài khoản';
    }
  };

  return (
    <div className="hitl-pending-card">
      <div className="hitl-pending-header">
        <AlertTriangle size={18} color="var(--hitl-border)" />
        <span>YÊU CẦU XÁC NHẬN THAO TÁC</span>
      </div>

      <div className="hitl-pending-body">
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8, color: 'var(--text-main)', fontWeight: 600 }}>
          <Database size={15} color="var(--hitl-accent)" />
          <span>{getActionTitle(action.tool_name)}</span>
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
