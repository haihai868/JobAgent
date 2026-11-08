import React, { useState, useEffect, useRef } from 'react';
import { useApp } from '../../context/AppContext';
import { agentService, setThreadId, getThreadId } from '../../services/agentService';
import { ChatMessage, PendingAction, ChatSession } from '../../types';
import { PendingActionCard } from './PendingActionCard';
import { ClarifyCard } from './ClarifyCard';
import { FitAnalysisCard } from './FitAnalysisCard';
import { SkillGapCard } from './SkillGapCard';
import { JobComparisonCard } from './JobComparisonCard';
import { CVDraftCard } from './CVDraftCard';
import { MemoryInspectorView } from './MemoryInspectorView';
import { SessionsListView } from './SessionsListView';
import {
  Sparkles,
  Send,
  X,
  Trash2,
  Terminal,
  BrainCircuit,
  MessageSquare,
  Plus,
  Compass,
  ArrowRight,
  Database,
  Cpu,
} from 'lucide-react';

const SLASH_COMMANDS = [
  { cmd: '/match #1', label: '/match', desc: 'Đánh giá độ phù hợp & thế mạnh (AG-12)' },
  { cmd: '/gap #1', label: '/gap', desc: 'Phân tích lỗ hổng kỹ năng & lộ trình bổ sung (AG-13)' },
  { cmd: '/compare 1, 2', label: '/compare', desc: 'So sánh đối chiếu 2–5 cơ hội việc làm (AG-14)' },
  { cmd: '/cv', label: '/cv', desc: 'May đo bản thảo CV chuẩn ATS (AG-17)' },
  { cmd: '/memory', label: '/memory', desc: 'Xem bộ nhớ dài hạn & sở thích đã ghi nhận' },
  { cmd: '/profile', label: '/profile', desc: 'Xem nhanh thông tin hồ sơ ứng viên' },
  { cmd: '/saved', label: '/saved', desc: 'Xem danh sách các công việc đã lưu' },
  { cmd: '/search Backend Python', label: '/search', desc: 'Tìm kiếm cơ hội việc làm' },
  { cmd: '/clear', label: '/clear', desc: 'Làm mới ngữ cảnh short-term' },
  { cmd: '/clear all', label: '/clear all', desc: 'Làm mới cả short-term và long-term memory' },
  { cmd: '/help', label: '/help', desc: 'Hướng dẫn sử dụng lệnh nhanh' },
];

export const AIAssistantDrawer: React.FC = () => {
  const { isAIDrawerOpen, setIsAIDrawerOpen, initialAIPrompt, setInitialAIPrompt, addToast } = useApp();

  // Multi-session state
  const [sessions, setSessions] = useState<ChatSession[]>(() => agentService.getSessions());
  const [activeSessionId, setActiveSessionId] = useState<string>(() => {
    const loaded = agentService.getSessions();
    return loaded[0]?.id || getThreadId();
  });

  const [activeDrawerTab, setActiveDrawerTab] = useState<'chat' | 'sessions' | 'memory'>('chat');
  const [inputQuery, setInputQuery] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Current session & messages
  const activeSession = sessions.find(s => s.id === activeSessionId) || sessions[0];
  const messages = activeSession?.messages || [agentService.getInitialWelcomeMessage()];

  const setMessagesForCurrentSession = (updater: (prev: ChatMessage[]) => ChatMessage[]) => {
    setSessions(prevSessions => {
      const updated = prevSessions.map(s => {
        if (s.id === activeSessionId) {
          const newMsgs = updater(s.messages);
          return {
            ...s,
            messages: newMsgs,
            updatedAt: new Date().toISOString(),
          };
        }
        return s;
      });
      agentService.saveSessions(updated);
      return updated;
    });
  };

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    if (activeDrawerTab === 'chat') {
      scrollToBottom();
    }
  }, [messages, isLoading, activeDrawerTab]);

  // Handle triggered prompt from other pages (e.g. "Đánh giá Fit với AI" from JobCard)
  useEffect(() => {
    if (initialAIPrompt && isAIDrawerOpen) {
      setActiveDrawerTab('chat');
      handleSendQuery(initialAIPrompt);
      setInitialAIPrompt(null);
    }
  }, [initialAIPrompt, isAIDrawerOpen]);

  const handleSelectSession = (sessionId: string) => {
    setActiveSessionId(sessionId);
    setThreadId(sessionId);
    setActiveDrawerTab('chat');
  };

  const handleCreateNewSession = () => {
    const fresh = agentService.createNewSession();
    setSessions(agentService.getSessions());
    setActiveSessionId(fresh.id);
    setActiveDrawerTab('chat');
    addToast('Đã tạo phiên trò chuyện mới!', 'info');
  };

  const handleDeleteSession = (sessionId: string) => {
    const updated = agentService.deleteSession(sessionId);
    setSessions(updated);
    if (activeSessionId === sessionId) {
      setActiveSessionId(updated[0].id);
      setThreadId(updated[0].id);
    }
    addToast('Đã xóa phiên trò chuyện.', 'info');
  };

  const handleSendQuery = async (queryToSend?: string) => {
    const q = (queryToSend || inputQuery).trim();
    if (!q || isLoading) return;

    const userMsg: ChatMessage = {
      id: 'msg_' + Date.now(),
      sender: 'user',
      content: q,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    // Update session title if default
    setSessions(prevSessions => {
      const updated = prevSessions.map(s => {
        if (s.id === activeSessionId) {
          const isDefaultTitle = s.title.startsWith('Phiên tìm việc #') || s.title === 'Hội thoại chính';
          const newTitle = isDefaultTitle && !q.startsWith('/') ? q.substring(0, 32) : s.title;
          return {
            ...s,
            title: newTitle,
            messages: [...s.messages, userMsg],
            updatedAt: new Date().toISOString(),
          };
        }
        return s;
      });
      agentService.saveSessions(updated);
      return updated;
    });

    setInputQuery('');
    setIsLoading(true);

    try {
      const botResponse = await agentService.sendMessage(q, undefined, activeSessionId);
      setMessagesForCurrentSession(prev => [...prev, botResponse]);
    } catch {
      setMessagesForCurrentSession(prev => [
        ...prev,
        {
          id: 'msg_err_' + Date.now(),
          sender: 'assistant',
          content: 'Xin lỗi, đã xảy ra lỗi kết nối với Trợ lý AI. Vui lòng thử lại sau giây lát.',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleConfirmAction = async (action: PendingAction, confirmed: boolean) => {
    setIsLoading(true);
    try {
      const resumeResponse = await agentService.resumeAction(action, confirmed);
      setMessagesForCurrentSession(prev => [...prev, resumeResponse]);
      if (confirmed) {
        addToast('Thao tác đã được thực hiện thành công!', 'success');
      } else {
        addToast('Đã hủy bỏ thao tác.', 'info');
      }
    } catch {
      addToast('Lỗi khi phản hồi xác nhận.', 'error');
    } finally {
      setIsLoading(false);
    }
  };

  const quickChips = [
    '/match #1',
    '/gap #1',
    '/compare 1, 2',
    '/cv cho Backend Developer',
    'Tìm việc Python Remote',
    '/memory',
  ];

  const showSlashMenu = inputQuery.startsWith('/');
  const filteredCommands = showSlashMenu
    ? SLASH_COMMANDS.filter(s => s.label.toLowerCase().includes(inputQuery.toLowerCase().trim()))
    : [];

  return (
    <>
      {/* Floating launcher button when drawer is closed */}
      {!isAIDrawerOpen && (
        <button
          className="floating-ai-btn"
          onClick={() => setIsAIDrawerOpen(true)}
          title="Mở chatbot AI & trò chuyện"
        >
          <Compass size={18} />
          <span>Chatbot AI</span>
          <span
            style={{
              width: 7,
              height: 7,
              borderRadius: '50%',
              background: '#10B981',
              boxShadow: '0 0 6px #10B981',
            }}
          />
        </button>
      )}

      {/* Slide-in Drawer Container */}
      <div className={`ai-drawer ${isAIDrawerOpen ? 'open' : ''}`}>
        {/* Drawer Header */}
        <div className="ai-drawer-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <div
              style={{
                width: 32,
                height: 32,
                borderRadius: 'var(--radius-sm)',
                background: 'var(--primary)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#fff',
              }}
            >
              <Compass size={18} />
            </div>
            <div>
              <div style={{ fontWeight: 700, fontSize: '0.92rem', color: 'var(--text-main)', display: 'flex', alignItems: 'center', gap: 6 }}>
                Chatbot AI
                <span className="badge badge-success" style={{ fontSize: '0.62rem', padding: '1px 5px' }}>
                  v2.0
                </span>
              </div>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', display: 'flex', alignItems: 'center', gap: 4 }}>
                <span style={{ width: 6, height: 6, borderRadius: '50%', background: '#10B981' }} />
                <span>Sẵn sàng hỗ trợ</span>
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <button
              className="btn btn-secondary btn-icon-only btn-sm"
              onClick={handleCreateNewSession}
              title="Tạo phiên hội thoại mới"
            >
              <Plus size={15} />
            </button>
            <button
              className="btn btn-secondary btn-icon-only btn-sm"
              onClick={() => {
                agentService.sendMessage('/clear', undefined, activeSessionId).then(res => {
                  setMessagesForCurrentSession(() => [res]);
                });
              }}
              title="Làm mới phiên hội thoại hiện tại"
            >
              <Trash2 size={15} />
            </button>
            <button
              className="btn btn-secondary btn-icon-only btn-sm"
              onClick={() => setIsAIDrawerOpen(false)}
              title="Đóng bảng"
            >
              <X size={16} />
            </button>
          </div>
        </div>

        {/* Navigation Tabs inside Drawer */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            padding: '8px 16px',
            background: 'var(--bg-surface-elevated)',
            borderBottom: '1px solid var(--border-color)',
            gap: 8,
          }}
        >
          <button
            onClick={() => setActiveDrawerTab('chat')}
            style={{
              background: activeDrawerTab === 'chat' ? 'var(--bg-surface)' : 'transparent',
              color: activeDrawerTab === 'chat' ? 'var(--primary)' : 'var(--text-muted)',
              border: activeDrawerTab === 'chat' ? '1px solid var(--border-color)' : 'none',
              padding: '5px 12px',
              borderRadius: 'var(--radius-sm)',
              fontSize: '0.78rem',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: 6,
            }}
          >
            <MessageSquare size={13} /> Trò chuyện
          </button>

          <button
            onClick={() => setActiveDrawerTab('sessions')}
            style={{
              background: activeDrawerTab === 'sessions' ? 'var(--bg-surface)' : 'transparent',
              color: activeDrawerTab === 'sessions' ? 'var(--primary)' : 'var(--text-muted)',
              border: activeDrawerTab === 'sessions' ? '1px solid var(--border-color)' : 'none',
              padding: '5px 12px',
              borderRadius: 'var(--radius-sm)',
              fontSize: '0.78rem',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: 6,
            }}
          >
            <Cpu size={13} /> Phiên trò chuyện ({sessions.length})
          </button>

          <button
            onClick={() => setActiveDrawerTab('memory')}
            style={{
              background: activeDrawerTab === 'memory' ? 'var(--bg-surface)' : 'transparent',
              color: activeDrawerTab === 'memory' ? 'var(--primary)' : 'var(--text-muted)',
              border: activeDrawerTab === 'memory' ? '1px solid var(--border-color)' : 'none',
              padding: '5px 12px',
              borderRadius: 'var(--radius-sm)',
              fontSize: '0.78rem',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: 6,
            }}
          >
            <BrainCircuit size={13} /> Bộ nhớ trợ lý
          </button>
        </div>

        {/* Drawer Body: Switch View Based on Active Tab */}
        <div className="ai-drawer-body">
          {activeDrawerTab === 'sessions' && (
            <SessionsListView
              sessions={sessions}
              activeSessionId={activeSessionId}
              onSelectSession={handleSelectSession}
              onCreateNewSession={handleCreateNewSession}
              onDeleteSession={handleDeleteSession}
            />
          )}

          {activeDrawerTab === 'memory' && (
            <MemoryInspectorView
              threadId={activeSessionId}
              onClearMemoryNotification={() => {
                addToast('Đã làm mới dữ liệu bộ nhớ dài hạn.', 'info');
              }}
            />
          )}

          {activeDrawerTab === 'chat' && (
            <>
              {/* Active Session Title Sub-bar */}
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '6px 10px',
                  background: 'var(--bg-surface-elevated)',
                  borderRadius: 'var(--radius-sm)',
                  fontSize: '0.74rem',
                  color: 'var(--text-dim)',
                  border: '1px solid var(--border-color)',
                }}
              >
                <span style={{ fontWeight: 600, color: 'var(--text-muted)' }}>
                  Phiên: {activeSession?.title}
                </span>
                <button
                  onClick={() => setActiveDrawerTab('memory')}
                  style={{
                    background: 'none',
                    border: 'none',
                    color: 'var(--primary)',
                    cursor: 'pointer',
                    fontSize: '0.72rem',
                    fontWeight: 600,
                    display: 'flex',
                    alignItems: 'center',
                    gap: 3,
                  }}
                >
                  <Database size={11} /> Xem bộ nhớ
                </button>
              </div>

              {/* Message Stream */}
              {messages.map(msg => (
                <div
                  key={msg.id}
                  style={{
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: msg.sender === 'user' ? 'flex-end' : 'flex-start',
                    width: '100%',
                  }}
                >
                  {/* Sender & Timestamp */}
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 6,
                      marginBottom: 4,
                      fontSize: '0.7rem',
                      color: 'var(--text-dim)',
                    }}
                  >
                    {msg.sender === 'user' ? (
                      <>
                        <span style={{ fontWeight: 600 }}>Bạn</span>
                        <span>• {msg.timestamp}</span>
                      </>
                    ) : (
                      <>
                        <Compass size={12} color="var(--primary)" />
                        <span style={{ fontWeight: 600, color: 'var(--text-main)' }}>Chatbot AI</span>
                        <span>• {msg.timestamp}</span>
                      </>
                    )}
                  </div>

                  {/* Message Bubble Content */}
                  <div className={`chat-bubble ${msg.sender}`}>
                    <div style={{ whiteSpace: 'pre-line' }}>{msg.content}</div>

                    {/* Action Confirmation Card */}
                    {msg.pending_action && (
                      <PendingActionCard
                        action={msg.pending_action}
                        onConfirm={() => handleConfirmAction(msg.pending_action!, true)}
                        onCancel={() => handleConfirmAction(msg.pending_action!, false)}
                        disabled={isLoading}
                      />
                    )}

                    {/* Clarify Conversational Card */}
                    {msg.clarify_data && (
                      <ClarifyCard
                        data={msg.clarify_data}
                        onSelectOption={opt => handleSendQuery(opt)}
                      />
                    )}

                    {/* AG-12: Fit Analysis Visual Card */}
                    {msg.fit_analysis && (
                      <FitAnalysisCard data={msg.fit_analysis} />
                    )}

                    {/* AG-13: Deep-dive Skill Gap Analysis Card */}
                    {msg.skill_gap_analysis && (
                      <SkillGapCard data={msg.skill_gap_analysis} />
                    )}

                    {/* AG-14: Multi-Job Comparison Card */}
                    {msg.job_comparison && (
                      <JobComparisonCard
                        data={msg.job_comparison}
                        onSelectJob={jobId => handleSendQuery(`/match ${jobId}`)}
                      />
                    )}

                    {/* AG-17: ATS CV Draft Card */}
                    {msg.cv_draft && (
                      <CVDraftCard data={msg.cv_draft} />
                    )}
                  </div>
                </div>
              ))}

              {/* Typing Loading Indicator */}
              {isLoading && (
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 8,
                    padding: '10px 14px',
                    background: 'var(--bg-surface-elevated)',
                    borderRadius: 'var(--radius-md)',
                    alignSelf: 'flex-start',
                    border: '1px solid var(--border-color)',
                  }}
                >
                  <Compass size={15} color="var(--primary)" className="spin" />
                  <span style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
                    Chatbot AI đang tra cứu và xử lý...
                  </span>
                </div>
              )}

              <div ref={messagesEndRef} />
            </>
          )}
        </div>

        {/* Drawer Footer & Input (only visible in chat tab) */}
        {activeDrawerTab === 'chat' && (
          <div className="ai-drawer-footer" style={{ position: 'relative' }}>
            {/* Slash Commands Dropdown Menu */}
            {showSlashMenu && filteredCommands.length > 0 && (
              <div
                style={{
                  position: 'absolute',
                  bottom: '100%',
                  left: 14,
                  right: 14,
                  background: 'var(--bg-surface-elevated)',
                  border: '1px solid var(--border-color)',
                  borderRadius: 'var(--radius-md)',
                  boxShadow: 'var(--shadow-md)',
                  padding: '6px 0',
                  marginBottom: 8,
                  maxHeight: 220,
                  overflowY: 'auto',
                  zIndex: 20,
                }}
              >
                <div
                  style={{
                    padding: '6px 12px',
                    fontSize: '0.72rem',
                    color: 'var(--text-dim)',
                    fontWeight: 700,
                    borderBottom: '1px solid var(--border-color)',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 5,
                  }}
                >
                  <Terminal size={12} color="var(--primary)" /> Gợi ý lệnh nhanh
                </div>
                {filteredCommands.map((sc, i) => (
                  <div
                    key={i}
                    onClick={() => {
                      setInputQuery(sc.cmd);
                    }}
                    style={{
                      padding: '8px 12px',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      cursor: 'pointer',
                      fontSize: '0.82rem',
                      borderBottom: i < filteredCommands.length - 1 ? '1px solid rgba(255,255,255,0.05)' : 'none',
                    }}
                  >
                    <div>
                      <span style={{ fontWeight: 700, color: 'var(--primary)', fontFamily: 'var(--font-mono)' }}>
                        {sc.label}
                      </span>
                      <span style={{ color: 'var(--text-muted)', marginLeft: 8, fontSize: '0.78rem' }}>
                        {sc.desc}
                      </span>
                    </div>
                    <span style={{ fontSize: '0.7rem', color: 'var(--text-dim)' }}>chọn</span>
                  </div>
                ))}
              </div>
            )}

            {/* Quick prompt suggestions chips */}
            <div style={{ marginBottom: 10 }}>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-dim)', fontWeight: 600, marginBottom: 4 }}>
                Gợi ý lệnh nhanh & tác vụ:
              </div>
              <div className="prompt-chips">
                {quickChips.map((chip, idx) => (
                  <button
                    key={idx}
                    className="chip"
                    onClick={() => handleSendQuery(chip)}
                    disabled={isLoading}
                  >
                    {chip}
                  </button>
                ))}
              </div>
            </div>

            {/* Input Form */}
            <form
              onSubmit={e => {
                e.preventDefault();
                handleSendQuery();
              }}
              style={{ display: 'flex', gap: 8 }}
            >
              <input
                type="text"
                className="form-input"
                placeholder="Nhập yêu cầu hoặc gõ / (/match, /gap, /compare, /cv, /memory)..."
                value={inputQuery}
                onChange={e => setInputQuery(e.target.value)}
                disabled={isLoading}
              />
              <button
                type="submit"
                className="btn btn-primary"
                disabled={!inputQuery.trim() || isLoading}
                title="Gửi tin nhắn"
              >
                <Send size={16} />
              </button>
            </form>
          </div>
        )}
      </div>
    </>
  );
};
