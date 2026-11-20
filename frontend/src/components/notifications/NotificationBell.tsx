import React, { useEffect, useRef, useState } from 'react';
import { Bell, CheckCheck, Trash2 } from 'lucide-react';
import type { NotificationResponse } from '../../types/api';

interface NotificationBellProps {
  notifications: NotificationResponse[];
  unreadCount: number;
  isAuthenticated: boolean;
  onMarkRead: (id: string) => void;
  onMarkAllRead: () => void;
  onDelete: (id: string) => void;
  onRequireAuth: () => void;
}

export const NotificationBell: React.FC<NotificationBellProps> = ({
  notifications,
  unreadCount,
  isAuthenticated,
  onMarkRead,
  onMarkAllRead,
  onDelete,
  onRequireAuth,
}) => {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  const handleToggle = () => {
    if (!isAuthenticated) {
      onRequireAuth();
      return;
    }
    setOpen((prev) => !prev);
  };

  return (
    <div className="notif-wrapper" ref={wrapRef}>
      <button type="button" className="btn btn-secondary btn-sm" onClick={handleToggle}>
        <Bell size={14} style={{ color: unreadCount > 0 ? 'var(--color-brand-text)' : undefined }} />
        <span>
          {unreadCount > 0 ? `${unreadCount} thông báo mới` : 'Thông báo'}
        </span>
      </button>

      {open && (
        <div className="notif-dropdown">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <strong style={{ fontSize: 13 }}>Thông báo gần đây</strong>
            {unreadCount > 0 && (
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={onMarkAllRead}
                style={{ fontSize: 11, height: 26 }}
              >
                <CheckCheck size={13} />
                Đánh dấu đã đọc
              </button>
            )}
          </div>

          {notifications.length === 0 ? (
            <div style={{ padding: '20px 8px', textAlign: 'center', fontSize: 12, color: 'var(--color-text-muted)' }}>
              Hiện chưa có thông báo nào.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {notifications.map((n) => (
                <div
                  key={n.id}
                  style={{
                    padding: '10px 12px',
                    borderRadius: 'var(--radius-md)',
                    backgroundColor: n.is_read ? 'var(--color-bg-app)' : 'var(--color-bg-accent-subtle)',
                    border: `1px solid ${n.is_read ? 'var(--color-border-subtle)' : 'var(--color-positive-border)'}`,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 4,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                    <span
                      style={{
                        fontSize: 12,
                        fontWeight: 600,
                        color: 'var(--color-text-primary)',
                        cursor: !n.is_read ? 'pointer' : 'default',
                      }}
                      onClick={() => !n.is_read && onMarkRead(n.id)}
                    >
                      {n.title}
                    </span>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => onDelete(n.id)}
                      style={{ height: 22, padding: '0 4px' }}
                      aria-label="Xóa thông báo"
                    >
                      <Trash2 size={12} />
                    </button>
                  </div>
                  <p style={{ margin: 0, fontSize: 12, color: 'var(--color-text-secondary)', lineHeight: 1.45 }}>
                    {n.content}
                  </p>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 2 }}>
                    <span style={{ fontSize: 11, color: 'var(--color-text-muted)' }}>
                      {new Date(n.created_at).toLocaleString('vi-VN', {
                        hour: '2-digit',
                        minute: '2-digit',
                        day: '2-digit',
                        month: '2-digit',
                      })}
                    </span>
                    {!n.is_read && (
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        style={{ height: 22, padding: '0 6px', fontSize: 11, color: 'var(--color-brand-text)' }}
                        onClick={() => onMarkRead(n.id)}
                      >
                        Đã đọc
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
