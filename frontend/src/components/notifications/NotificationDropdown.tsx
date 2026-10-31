import React, { useState, useRef, useEffect } from 'react';
import { useApp } from '../../context/AppContext';
import {
  Bell,
  Check,
  CheckCheck,
  Trash2,
  ExternalLink,
  Info,
  Briefcase,
  FileText,
  Sparkles,
  X,
} from 'lucide-react';
import { NotificationItem } from '../../types';

interface NotificationDropdownProps {
  onClose: () => void;
}

export const NotificationDropdown: React.FC<NotificationDropdownProps> = ({ onClose }) => {
  const {
    notifications,
    unreadNotificationCount,
    markNotificationRead,
    markAllNotificationsRead,
    deleteNotification,
    setActiveTab,
    setIsAIDrawerOpen,
  } = useApp();

  const [activeFilter, setActiveFilter] = useState<'all' | 'unread'>('all');
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Close on click outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        onClose();
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [onClose]);

  const filteredNotifications = notifications.filter(item => {
    if (activeFilter === 'unread') {
      return !item.is_read;
    }
    return true;
  });

  const formatTimeAgo = (dateStr: string) => {
    try {
      const date = new Date(dateStr);
      const now = new Date();
      const diffMs = now.getTime() - date.getTime();
      const diffMinutes = Math.floor(diffMs / (1000 * 60));
      const diffHours = Math.floor(diffMs / (1000 * 60 * 60));
      const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

      if (diffMinutes < 1) return 'Vừa xong';
      if (diffMinutes < 60) return `${diffMinutes} phút trước`;
      if (diffHours < 24) return `${diffHours} giờ trước`;
      if (diffDays === 1) return 'Hôm qua';
      if (diffDays < 7) return `${diffDays} ngày trước`;
      return date.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' });
    } catch {
      return '';
    }
  };

  const getNotificationIcon = (type: string) => {
    switch (type) {
      case 'JOB_ALERT':
        return (
          <div
            style={{
              width: 32,
              height: 32,
              borderRadius: 'var(--radius-md)',
              background: 'rgba(245, 158, 11, 0.15)',
              color: '#F59E0B',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
            }}
          >
            <Briefcase size={16} />
          </div>
        );
      case 'CV_PARSED':
        return (
          <div
            style={{
              width: 32,
              height: 32,
              borderRadius: 'var(--radius-md)',
              background: 'rgba(16, 185, 129, 0.15)',
              color: '#10B981',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
            }}
          >
            <FileText size={16} />
          </div>
        );
      case 'MATCH_READY':
        return (
          <div
            style={{
              width: 32,
              height: 32,
              borderRadius: 'var(--radius-md)',
              background: 'rgba(139, 92, 246, 0.15)',
              color: '#8B5CF6',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
            }}
          >
            <Sparkles size={16} />
          </div>
        );
      case 'SYSTEM':
      default:
        return (
          <div
            style={{
              width: 32,
              height: 32,
              borderRadius: 'var(--radius-md)',
              background: 'rgba(99, 102, 241, 0.15)',
              color: '#6366F1',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              flexShrink: 0,
            }}
          >
            <Info size={16} />
          </div>
        );
    }
  };

  const handleNotificationClick = async (notif: NotificationItem) => {
    if (!notif.is_read) {
      await markNotificationRead(notif.id);
    }

    if (notif.link) {
      if (notif.link === '/profile') {
        setActiveTab('profile');
      } else if (notif.link === '/jobs') {
        setActiveTab('jobs');
      } else if (notif.link === '/saved') {
        setActiveTab('saved_jobs');
      } else if (notif.link === '/cvs') {
        setActiveTab('cvs');
      } else if (notif.link === '/assistant') {
        setIsAIDrawerOpen(true);
      }
      onClose();
    }
  };

  return (
    <div
      ref={dropdownRef}
      style={{
        position: 'absolute',
        top: 'calc(100% + 10px)',
        right: 0,
        width: 380,
        maxWidth: '92vw',
        maxHeight: 520,
        backgroundColor: 'var(--bg-surface-elevated)',
        border: '1px solid var(--border-color)',
        borderRadius: 'var(--radius-lg)',
        boxShadow: 'var(--shadow-lg)',
        display: 'flex',
        flexDirection: 'column',
        zIndex: 1000,
        overflow: 'hidden',
        animation: 'fadeIn 0.15s ease-out',
      }}
    >
      {/* Dropdown Header */}
      <div
        style={{
          padding: '14px 16px',
          borderBottom: '1px solid var(--border-color)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          background: 'var(--bg-surface)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span style={{ fontWeight: 700, fontSize: '0.98rem', color: 'var(--text-main)' }}>
            Thông báo
          </span>
          {unreadNotificationCount > 0 && (
            <span
              style={{
                fontSize: '0.72rem',
                fontWeight: 700,
                backgroundColor: 'var(--primary)',
                color: '#fff',
                padding: '2px 7px',
                borderRadius: 'var(--radius-full)',
              }}
            >
              {unreadNotificationCount} mới
            </span>
          )}
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
          {unreadNotificationCount > 0 && (
            <button
              onClick={() => markAllNotificationsRead()}
              className="btn btn-secondary btn-sm"
              title="Đánh dấu tất cả đã đọc"
              style={{ padding: '4px 8px', fontSize: '0.75rem', display: 'flex', alignItems: 'center', gap: 4 }}
            >
              <CheckCheck size={14} />
              <span>Đọc tất cả</span>
            </button>
          )}
          <button
            onClick={onClose}
            style={{
              background: 'transparent',
              border: 'none',
              color: 'var(--text-muted)',
              cursor: 'pointer',
              padding: 4,
              display: 'flex',
              borderRadius: 'var(--radius-sm)',
            }}
            title="Đóng"
          >
            <X size={16} />
          </button>
        </div>
      </div>

      {/* Filter Tabs */}
      <div
        style={{
          display: 'flex',
          borderBottom: '1px solid var(--border-color)',
          background: 'var(--bg-surface)',
          padding: '0 12px',
        }}
      >
        <button
          onClick={() => setActiveFilter('all')}
          style={{
            background: 'none',
            border: 'none',
            borderBottom: activeFilter === 'all' ? '2px solid var(--primary)' : '2px solid transparent',
            color: activeFilter === 'all' ? 'var(--text-main)' : 'var(--text-muted)',
            fontWeight: activeFilter === 'all' ? 600 : 400,
            fontSize: '0.82rem',
            padding: '8px 12px',
            cursor: 'pointer',
            transition: 'all 0.2s',
          }}
        >
          Tất cả ({notifications.length})
        </button>
        <button
          onClick={() => setActiveFilter('unread')}
          style={{
            background: 'none',
            border: 'none',
            borderBottom: activeFilter === 'unread' ? '2px solid var(--primary)' : '2px solid transparent',
            color: activeFilter === 'unread' ? 'var(--text-main)' : 'var(--text-muted)',
            fontWeight: activeFilter === 'unread' ? 600 : 400,
            fontSize: '0.82rem',
            padding: '8px 12px',
            cursor: 'pointer',
            transition: 'all 0.2s',
          }}
        >
          Chưa đọc ({unreadNotificationCount})
        </button>
      </div>

      {/* Notifications List */}
      <div
        style={{
          overflowY: 'auto',
          flex: 1,
          maxHeight: 380,
          padding: '4px 0',
        }}
      >
        {filteredNotifications.length === 0 ? (
          <div
            style={{
              padding: '36px 20px',
              textAlign: 'center',
              color: 'var(--text-muted)',
            }}
          >
            <Bell size={32} style={{ opacity: 0.3, marginBottom: 10 }} />
            <div style={{ fontSize: '0.88rem', fontWeight: 600 }}>
              {activeFilter === 'unread' ? 'Không có thông báo chưa đọc' : 'Chưa có thông báo nào'}
            </div>
            <div style={{ fontSize: '0.78rem', marginTop: 4, color: 'var(--text-dim)' }}>
              {activeFilter === 'unread'
                ? 'Bạn đã xem hết các thông báo gần đây.'
                : 'Các cập nhật về CV, việc làm và gợi ý AI sẽ xuất hiện tại đây.'}
            </div>
          </div>
        ) : (
          filteredNotifications.map(item => (
            <div
              key={item.id}
              onClick={() => handleNotificationClick(item)}
              style={{
                display: 'flex',
                alignItems: 'flex-start',
                gap: 12,
                padding: '12px 16px',
                cursor: 'pointer',
                backgroundColor: item.is_read ? 'transparent' : 'rgba(99, 102, 241, 0.06)',
                borderBottom: '1px solid rgba(255, 255, 255, 0.04)',
                transition: 'background-color 0.15s ease',
                position: 'relative',
              }}
              onMouseEnter={e => {
                e.currentTarget.style.backgroundColor = item.is_read
                  ? 'var(--bg-surface-hover)'
                  : 'rgba(99, 102, 241, 0.12)';
              }}
              onMouseLeave={e => {
                e.currentTarget.style.backgroundColor = item.is_read
                  ? 'transparent'
                  : 'rgba(99, 102, 241, 0.06)';
              }}
            >
              {/* Type Icon */}
              {getNotificationIcon(item.type)}

              {/* Text content */}
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 2 }}>
                  <span
                    style={{
                      fontSize: '0.85rem',
                      fontWeight: item.is_read ? 600 : 700,
                      color: item.is_read ? 'var(--text-main)' : '#fff',
                      lineHeight: 1.3,
                    }}
                  >
                    {item.title}
                  </span>
                  {!item.is_read && (
                    <span
                      style={{
                        width: 7,
                        height: 7,
                        borderRadius: 'var(--radius-full)',
                        backgroundColor: 'var(--primary)',
                        display: 'inline-block',
                        flexShrink: 0,
                      }}
                      title="Chưa đọc"
                    />
                  )}
                </div>

                <div
                  style={{
                    fontSize: '0.78rem',
                    color: 'var(--text-muted)',
                    lineHeight: 1.4,
                    marginBottom: 6,
                    display: '-webkit-box',
                    WebkitLineClamp: 2,
                    WebkitBoxOrient: 'vertical',
                    overflow: 'hidden',
                  }}
                >
                  {item.content}
                </div>

                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    fontSize: '0.72rem',
                    color: 'var(--text-dim)',
                  }}
                >
                  <span>{formatTimeAgo(item.created_at)}</span>

                  {item.link && (
                    <span
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 3,
                        color: 'var(--primary)',
                        fontWeight: 500,
                      }}
                    >
                      <span>Xem chi tiết</span>
                      <ExternalLink size={11} />
                    </span>
                  )}
                </div>
              </div>

              {/* Action buttons (hover) */}
              <div
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 4,
                  marginLeft: 4,
                }}
                onClick={e => e.stopPropagation()}
              >
                {!item.is_read && (
                  <button
                    onClick={() => markNotificationRead(item.id)}
                    title="Đánh dấu đã đọc"
                    style={{
                      background: 'transparent',
                      border: 'none',
                      color: 'var(--text-muted)',
                      cursor: 'pointer',
                      padding: 4,
                      borderRadius: 'var(--radius-sm)',
                    }}
                    onMouseEnter={e => (e.currentTarget.style.color = 'var(--primary)')}
                    onMouseLeave={e => (e.currentTarget.style.color = 'var(--text-muted)')}
                  >
                    <Check size={14} />
                  </button>
                )}
                <button
                  onClick={() => deleteNotification(item.id)}
                  title="Xóa thông báo"
                  style={{
                    background: 'transparent',
                    border: 'none',
                    color: 'var(--text-muted)',
                    cursor: 'pointer',
                    padding: 4,
                    borderRadius: 'var(--radius-sm)',
                  }}
                  onMouseEnter={e => (e.currentTarget.style.color = 'var(--danger)')}
                  onMouseLeave={e => (e.currentTarget.style.color = 'var(--text-muted)')}
                >
                  <Trash2 size={14} />
                </button>
              </div>
            </div>
          ))
        )}
      </div>

      {/* Footer */}
      <div
        style={{
          padding: '10px 16px',
          borderTop: '1px solid var(--border-color)',
          background: 'var(--bg-surface)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          fontSize: '0.74rem',
          color: 'var(--text-dim)',
        }}
      >
        Notifications
      </div>
    </div>
  );
};

