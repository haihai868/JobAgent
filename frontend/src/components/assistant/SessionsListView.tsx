import React from 'react';
import { ChatSession } from '../../types';
import { MessageSquare, Plus, Trash2, Clock, Check } from 'lucide-react';

interface SessionsListViewProps {
  sessions: ChatSession[];
  activeSessionId: string;
  onSelectSession: (sessionId: string) => void;
  onCreateNewSession: () => void;
  onDeleteSession: (sessionId: string) => void;
}

export const SessionsListView: React.FC<SessionsListViewProps> = ({
  sessions,
  activeSessionId,
  onSelectSession,
  onCreateNewSession,
  onDeleteSession,
}) => {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {/* Top action */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', paddingBottom: 8, borderBottom: '1px solid var(--border-color)' }}>
        <div>
          <div style={{ fontWeight: 600, fontSize: '0.88rem', color: 'var(--text-main)' }}>
            Danh sách phiên trò chuyện
          </div>
          <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)' }}>
            Mỗi phiên duy trì nội dung riêng biệt và cùng đồng bộ với sở thích của bạn
          </div>
        </div>
        <button
          className="btn btn-primary btn-sm"
          onClick={onCreateNewSession}
          style={{ padding: '6px 12px', fontSize: '0.78rem', display: 'flex', alignItems: 'center', gap: 6 }}
        >
          <Plus size={14} /> Phiên mới
        </button>
      </div>

      {/* Sessions list */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 420, overflowY: 'auto' }}>
        {sessions.map(s => {
          const isActive = s.id === activeSessionId;
          const timeFormatted = new Date(s.updatedAt || s.createdAt).toLocaleDateString([], {
            month: 'numeric',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
          });
          const messageCount = s.messages.length;

          return (
            <div
              key={s.id}
              onClick={() => onSelectSession(s.id)}
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '10px 14px',
                borderRadius: 'var(--radius-md)',
                background: isActive ? 'var(--primary-light)' : 'var(--bg-surface-elevated)',
                border: `1px solid ${isActive ? 'var(--primary)' : 'var(--border-color)'}`,
                cursor: 'pointer',
                transition: 'all 0.15s ease',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0, flex: 1 }}>
                <div
                  style={{
                    width: 32,
                    height: 32,
                    borderRadius: 'var(--radius-sm)',
                    background: isActive ? 'var(--primary)' : 'var(--border-color)',
                    color: isActive ? '#fff' : 'var(--text-muted)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    flexShrink: 0,
                  }}
                >
                  <MessageSquare size={16} />
                </div>
                <div style={{ minWidth: 0, flex: 1 }}>
                  <div
                    style={{
                      fontSize: '0.86rem',
                      fontWeight: isActive ? 700 : 500,
                      color: isActive ? 'var(--primary)' : 'var(--text-main)',
                      whiteSpace: 'nowrap',
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                    }}
                  >
                    {s.title}
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: 2 }}>
                    <span style={{ display: 'flex', alignItems: 'center', gap: 3 }}>
                      <Clock size={11} /> {timeFormatted}
                    </span>
                    <span>•</span>
                    <span>{messageCount} tin nhắn</span>
                    {isActive && (
                      <span className="badge badge-success" style={{ padding: '1px 6px', fontSize: '0.65rem' }}>
                        <Check size={9} /> Đang mở
                      </span>
                    )}
                  </div>
                </div>
              </div>

              {sessions.length > 1 && (
                <button
                  className="btn btn-secondary btn-icon-only btn-sm"
                  onClick={(e) => {
                    e.stopPropagation();
                    if (window.confirm(`Bạn có chắc chắn muốn xóa "${s.title}"?`)) {
                      onDeleteSession(s.id);
                    }
                  }}
                  title="Xóa phiên này"
                  style={{ marginLeft: 8, color: 'var(--text-dim)' }}
                >
                  <Trash2 size={13} />
                </button>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};

