import React, { useState, useEffect } from 'react';
import { agentService } from '../../services/agentService';
import { AgentMemoryState, LongTermPreferences } from '../../types';
import {
  BrainCircuit,
  Database,
  Clock,
  Trash2,
  Plus,
  X,
  Layers,
  Cpu,
  CheckCircle2,
  RefreshCw,
} from 'lucide-react';

interface MemoryInspectorViewProps {
  threadId: string;
  onClearMemoryNotification?: () => void;
}

export const MemoryInspectorView: React.FC<MemoryInspectorViewProps> = ({
  threadId,
  onClearMemoryNotification,
}) => {
  const [memoryState, setMemoryState] = useState<AgentMemoryState | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeSubTab, setActiveSubTab] = useState<'all' | 'short' | 'long'>('all');
  const [newSkill, setNewSkill] = useState('');
  const [newRole, setNewRole] = useState('');
  const [isUpdating, setIsUpdating] = useState(false);

  const fetchMemory = async () => {
    setLoading(true);
    try {
      const data = await agentService.getMemory(threadId);
      setMemoryState(data);
    } catch {
      // Handled in agentService fallback
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMemory();
  }, [threadId]);

  const handleAddSkill = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSkill.trim() || !memoryState) return;
    const currentSkills = memoryState.long_term.preferences.preferred_skills || [];
    if (currentSkills.includes(newSkill.trim())) {
      setNewSkill('');
      return;
    }
    const updatedSkills = [...currentSkills, newSkill.trim()];
    setIsUpdating(true);
    try {
      const updated = await agentService.updatePreferences({ preferred_skills: updatedSkills });
      setMemoryState(prev => prev ? {
        ...prev,
        long_term: {
          ...prev.long_term,
          preferences: { ...prev.long_term.preferences, ...updated },
        },
      } : null);
      setNewSkill('');
    } finally {
      setIsUpdating(false);
    }
  };

  const handleRemoveSkill = async (skillToRemove: string) => {
    if (!memoryState) return;
    const currentSkills = memoryState.long_term.preferences.preferred_skills || [];
    const updatedSkills = currentSkills.filter(s => s !== skillToRemove);
    setIsUpdating(true);
    try {
      const updated = await agentService.updatePreferences({ preferred_skills: updatedSkills });
      setMemoryState(prev => prev ? {
        ...prev,
        long_term: {
          ...prev.long_term,
          preferences: { ...prev.long_term.preferences, ...updated },
        },
      } : null);
    } finally {
      setIsUpdating(false);
    }
  };

  const handleAddRole = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newRole.trim() || !memoryState) return;
    const currentRoles = memoryState.long_term.preferences.target_roles || [];
    if (currentRoles.includes(newRole.trim())) {
      setNewRole('');
      return;
    }
    const updatedRoles = [...currentRoles, newRole.trim()];
    setIsUpdating(true);
    try {
      const updated = await agentService.updatePreferences({ target_roles: updatedRoles });
      setMemoryState(prev => prev ? {
        ...prev,
        long_term: {
          ...prev.long_term,
          preferences: { ...prev.long_term.preferences, ...updated },
        },
      } : null);
      setNewRole('');
    } finally {
      setIsUpdating(false);
    }
  };

  const handleRemoveRole = async (roleToRemove: string) => {
    if (!memoryState) return;
    const currentRoles = memoryState.long_term.preferences.target_roles || [];
    const updatedRoles = currentRoles.filter(r => r !== roleToRemove);
    setIsUpdating(true);
    try {
      const updated = await agentService.updatePreferences({ target_roles: updatedRoles });
      setMemoryState(prev => prev ? {
        ...prev,
        long_term: {
          ...prev.long_term,
          preferences: { ...prev.long_term.preferences, ...updated },
        },
      } : null);
    } finally {
      setIsUpdating(false);
    }
  };

  const handleClearLongTerm = async () => {
    if (window.confirm('Bạn có chắc chắn muốn xóa toàn bộ thông tin sở thích và dữ liệu đã ghi nhớ?')) {
      setIsUpdating(true);
      try {
        await agentService.clearMemory('long_term', threadId);
        await fetchMemory();
        onClearMemoryNotification?.();
      } finally {
        setIsUpdating(false);
      }
    }
  };

  if (loading) {
    return (
      <div style={{ padding: 24, textAlign: 'center', color: 'var(--text-muted)' }}>
        <RefreshCw size={20} className="spin" style={{ marginBottom: 8 }} />
        <div style={{ fontSize: '0.85rem' }}>Đang tải thông tin bộ nhớ...</div>
      </div>
    );
  }

  if (!memoryState) {
    return (
      <div style={{ padding: 24, textAlign: 'center', color: 'var(--text-muted)' }}>
        Không thể tải thông tin bộ nhớ.
      </div>
    );
  }

  const { short_term, long_term } = memoryState;
  const tokenPercent = Math.min(100, Math.round((short_term.estimated_tokens / short_term.max_token_budget) * 100));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* Sub-tab selection */}
      <div style={{ display: 'flex', gap: 6, borderBottom: '1px solid var(--border-color)', paddingBottom: 10 }}>
        <button
          className={`btn btn-sm ${activeSubTab === 'all' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setActiveSubTab('all')}
          style={{ padding: '4px 10px', fontSize: '0.78rem' }}
        >
          <Layers size={13} /> Tất cả
        </button>
        <button
          className={`btn btn-sm ${activeSubTab === 'short' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setActiveSubTab('short')}
          style={{ padding: '4px 10px', fontSize: '0.78rem' }}
        >
          <Clock size={13} /> Cuộc trò chuyện này
        </button>
        <button
          className={`btn btn-sm ${activeSubTab === 'long' ? 'btn-primary' : 'btn-secondary'}`}
          onClick={() => setActiveSubTab('long')}
          style={{ padding: '4px 10px', fontSize: '0.78rem' }}
        >
          <Database size={13} /> Thông tin đã lưu
        </button>
      </div>

      {/* BỘ NHỚ TRONG CUỘC TRÒ CHUYỆN (Short-term) */}
      {(activeSubTab === 'all' || activeSubTab === 'short') && (
        <div className="card" style={{ padding: 16, border: '1px solid var(--border-color)', background: 'var(--bg-surface)' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <div
                style={{
                  width: 28,
                  height: 28,
                  borderRadius: 'var(--radius-sm)',
                  background: 'var(--primary-light)',
                  color: 'var(--primary)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                <Cpu size={16} />
              </div>
              <div>
                <div style={{ fontWeight: 600, fontSize: '0.88rem', color: 'var(--text-main)' }}>
                  Bộ nhớ trong cuộc trò chuyện
                </div>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>
                  Ghi nhớ các câu hỏi và phản hồi gần nhất để trao đổi liền mạch
                </div>
              </div>
            </div>
            <span className="badge badge-info" style={{ fontSize: '0.68rem' }}>
              Đang hoạt động
            </span>
          </div>

          {/* Token usage Progress Bar */}
          <div style={{ background: 'var(--bg-surface-elevated)', padding: 12, borderRadius: 'var(--radius-md)', marginBottom: 12 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', marginBottom: 6 }}>
              <span style={{ color: 'var(--text-muted)' }}>Mức độ sử dụng bộ nhớ:</span>
              <span style={{ fontWeight: 600, color: tokenPercent > 80 ? 'var(--warning)' : 'var(--text-main)', fontFamily: 'var(--font-mono)' }}>
                {tokenPercent}%
              </span>
            </div>
            <div style={{ height: 6, background: 'var(--border-color)', borderRadius: 3, overflow: 'hidden' }}>
              <div
                style={{
                  width: `${tokenPercent}%`,
                  height: '100%',
                  background: tokenPercent > 80 ? 'var(--warning)' : 'var(--primary)',
                  transition: 'width 0.3s ease',
                }}
              />
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.7rem', color: 'var(--text-dim)', marginTop: 4 }}>
              <span>Lưu giữ {short_term.window_size} lượt đối thoại gần nhất</span>
              <span>Trạng thái: Ổn định</span>
            </div>
          </div>

          {/* Active Session Summary */}
          <div>
            <div style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-dim)', marginBottom: 4 }}>
              Tóm tắt ngữ cảnh cuộc trò chuyện:
            </div>
            <div
              style={{
                fontSize: '0.8rem',
                color: 'var(--text-muted)',
                background: 'var(--bg-surface-elevated)',
                padding: '8px 12px',
                borderRadius: 'var(--radius-sm)',
                lineHeight: 1.5,
                borderLeft: '3px solid var(--primary)',
              }}
            >
              {short_term.session_summary || 'Chưa có tóm tắt (toàn bộ nội dung đang được lưu giữ trực tiếp trong cuộc hội thoại).'}
            </div>
          </div>
        </div>
      )}

      {/* SỞ THÍCH VÀ THÔNG TIN ĐÃ LƯU (Long-term) */}
      {(activeSubTab === 'all' || activeSubTab === 'long') && (
        <div className="card" style={{ padding: 16, border: '1px solid var(--border-color)', background: 'var(--bg-surface)' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <div
                style={{
                  width: 28,
                  height: 28,
                  borderRadius: 'var(--radius-sm)',
                  background: 'rgba(16, 185, 129, 0.12)',
                  color: 'var(--success)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                <BrainCircuit size={16} />
              </div>
              <div>
                <div style={{ fontWeight: 600, fontSize: '0.88rem', color: 'var(--text-main)' }}>
                  Sở thích và thông tin đã lưu
                </div>
                <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>
                  Tự động ghi nhận thông tin bạn quan tâm để gợi ý việc làm chính xác hơn
                </div>
              </div>
            </div>

            <button
              className="btn btn-danger btn-sm"
              onClick={handleClearLongTerm}
              disabled={isUpdating}
              title="Xóa toàn bộ sở thích đã ghi nhận"
              style={{ padding: '4px 8px', fontSize: '0.72rem' }}
            >
              <Trash2 size={12} /> Xóa thông tin đã nhớ
            </button>
          </div>

          {/* Vị trí mục tiêu */}
          <div style={{ marginBottom: 14 }}>
            <div style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-dim)', marginBottom: 6 }}>
              Vị trí mục tiêu:
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>
              {(long_term.preferences.target_roles || []).map((role, idx) => (
                <span
                  key={idx}
                  className="badge badge-primary"
                  style={{ display: 'inline-flex', alignItems: 'center', gap: 4, padding: '3px 8px' }}
                >
                  {role}
                  <button
                    onClick={() => handleRemoveRole(role)}
                    style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', padding: 0, display: 'flex' }}
                    title="Xóa vị trí này"
                  >
                    <X size={11} />
                  </button>
                </span>
              ))}
              {(!long_term.preferences.target_roles || long_term.preferences.target_roles.length === 0) && (
                <span style={{ fontSize: '0.78rem', color: 'var(--text-dim)', fontStyle: 'italic' }}>
                  Chưa ghi nhận vị trí mục tiêu
                </span>
              )}
            </div>
            <form onSubmit={handleAddRole} style={{ display: 'flex', gap: 6 }}>
              <input
                type="text"
                placeholder="Thêm vị trí (ví dụ: Kỹ sư AI, Backend Developer)..."
                value={newRole}
                onChange={e => setNewRole(e.target.value)}
                style={{
                  fontSize: '0.78rem',
                  padding: '4px 8px',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border-color)',
                  background: 'var(--bg-surface-elevated)',
                  color: 'var(--text-main)',
                  flex: 1,
                }}
              />
              <button type="submit" className="btn btn-secondary btn-sm" style={{ padding: '4px 8px' }} disabled={!newRole.trim() || isUpdating}>
                <Plus size={12} />
              </button>
            </form>
          </div>

          {/* Kỹ năng cốt lõi */}
          <div style={{ marginBottom: 14 }}>
            <div style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-dim)', marginBottom: 6 }}>
              Kỹ năng ưu tiên:
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>
              {(long_term.preferences.preferred_skills || []).map((sk, idx) => (
                <span
                  key={idx}
                  className="badge badge-info"
                  style={{ display: 'inline-flex', alignItems: 'center', gap: 4, padding: '3px 8px' }}
                >
                  {sk}
                  <button
                    onClick={() => handleRemoveSkill(sk)}
                    style={{ background: 'none', border: 'none', color: 'inherit', cursor: 'pointer', padding: 0, display: 'flex' }}
                    title="Xóa kỹ năng này"
                  >
                    <X size={11} />
                  </button>
                </span>
              ))}
              {(!long_term.preferences.preferred_skills || long_term.preferences.preferred_skills.length === 0) && (
                <span style={{ fontSize: '0.78rem', color: 'var(--text-dim)', fontStyle: 'italic' }}>
                  Chưa ghi nhận kỹ năng
                </span>
              )}
            </div>
            <form onSubmit={handleAddSkill} style={{ display: 'flex', gap: 6 }}>
              <input
                type="text"
                placeholder="Thêm kỹ năng (ví dụ: Python, Docker, React)..."
                value={newSkill}
                onChange={e => setNewSkill(e.target.value)}
                style={{
                  fontSize: '0.78rem',
                  padding: '4px 8px',
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--border-color)',
                  background: 'var(--bg-surface-elevated)',
                  color: 'var(--text-main)',
                  flex: 1,
                }}
              />
              <button type="submit" className="btn btn-secondary btn-sm" style={{ padding: '4px 8px' }} disabled={!newSkill.trim() || isUpdating}>
                <Plus size={12} />
              </button>
            </form>
          </div>

          {/* Địa điểm & Lương */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: 12 }}>
            <div style={{ background: 'var(--bg-surface-elevated)', padding: '8px 12px', borderRadius: 'var(--radius-sm)' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', fontWeight: 600 }}>Địa điểm và hình thức</div>
              <div style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-main)', marginTop: 2 }}>
                {(long_term.preferences.preferred_locations || []).join(', ') || 'Chưa rõ'}
                {long_term.preferences.workplace_type ? ` (${long_term.preferences.workplace_type})` : ''}
              </div>
            </div>

            <div style={{ background: 'var(--bg-surface-elevated)', padding: '8px 12px', borderRadius: 'var(--radius-sm)' }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', fontWeight: 600 }}>Lương kỳ vọng tối thiểu</div>
              <div style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-main)', marginTop: 2 }}>
                {long_term.preferences.min_salary
                  ? `>= ${(long_term.preferences.min_salary / 1000000).toFixed(0)} triệu VND`
                  : 'Chưa đặt'}
              </div>
            </div>
          </div>

          {/* Lịch sử sự kiện tương tác */}
          {long_term.episodic_events && long_term.episodic_events.length > 0 && (
            <div>
              <div style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-dim)', marginBottom: 6 }}>
                Lịch sử tương tác gần đây:
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                {long_term.episodic_events.slice(0, 4).map((ev, i) => (
                  <div
                    key={i}
                    style={{
                      display: 'flex',
                      alignItems: 'flex-start',
                      gap: 8,
                      fontSize: '0.76rem',
                      color: 'var(--text-muted)',
                      background: 'var(--bg-surface-elevated)',
                      padding: '6px 10px',
                      borderRadius: 'var(--radius-sm)',
                    }}
                  >
                    <CheckCircle2 size={13} color="var(--success)" style={{ marginTop: 2, flexShrink: 0 }} />
                    <div style={{ flex: 1 }}>{ev.summary}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
