import React, { useState, useEffect, useRef } from 'react';
import { useApp } from '../../context/AppContext';
import { agentService } from '../../services/agentService';
import { ChatMessage, PendingAction } from '../../types';
import { PendingActionCard } from './PendingActionCard';
import { ClarifyCard } from './ClarifyCard';
import { FitAnalysisCard } from './FitAnalysisCard';
import { SkillGapCard } from './SkillGapCard';
import { JobComparisonCard } from './JobComparisonCard';
import { CVDraftCard } from './CVDraftCard';
import { Sparkles, Send, X, Bot, Trash2, Terminal } from 'lucide-react';

const SLASH_COMMANDS = [
  { cmd: '/match #1', label: '/match', desc: 'Đánh giá độ phù hợp & thế mạnh (AG-12)' },
  { cmd: '/gap #1', label: '/gap', desc: 'Phân tích lỗ hổng kỹ năng & kế hoạch bổ sung (AG-13)' },
  { cmd: '/compare 1, 2', label: '/compare', desc: 'So sánh đa chiều 2–5 cơ hội việc làm (AG-14)' },
  { cmd: '/cv', label: '/cv', desc: 'May đo bản thảo CV chuẩn ATS (AG-17)' },
  { cmd: '/profile', label: '/profile', desc: 'Xem nhanh thông tin hồ sơ ứng viên' },
  { cmd: '/saved', label: '/saved', desc: 'Xem danh sách các công việc đã lưu' },
  { cmd: '/search Backend Python', label: '/search', desc: 'Tìm kiếm cơ hội việc làm' },
  { cmd: '/clear', label: '/clear', desc: 'Làm mới ngữ cảnh và bộ nhớ làm việc' },
  { cmd: '/help', label: '/help', desc: 'Hướng dẫn sử dụng lệnh nhanh' },
];

export const AIAssistantDrawer: React.FC = () => {
  const { isAIDrawerOpen, setIsAIDrawerOpen, initialAIPrompt, setInitialAIPrompt, addToast } = useApp();
  const [messages, setMessages] = useState<ChatMessage[]>(() => [agentService.getInitialWelcomeMessage()]);
  const [inputQuery, setInputQuery] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  // Handle triggered prompt from other pages (e.g. "Đánh giá Fit với AI" from JobCard)
  useEffect(() => {
    if (initialAIPrompt && isAIDrawerOpen) {
      handleSendQuery(initialAIPrompt);
      setInitialAIPrompt(null);
    }
  }, [initialAIPrompt, isAIDrawerOpen]);

  const handleSendQuery = async (queryToSend?: string) => {
    const q = (queryToSend || inputQuery).trim();
    if (!q || isLoading) return;

    const userMsg: ChatMessage = {
      id: 'msg_' + Date.now(),
      sender: 'user',
      content: q,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    setMessages(prev => [...prev, userMsg]);
    setInputQuery('');
    setIsLoading(true);

    try {
      const botResponse = await agentService.sendMessage(q);
      setMessages(prev => [...prev, botResponse]);
    } catch {
      setMessages(prev => [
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
      setMessages(prev => [...prev, resumeResponse]);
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
    '/cv cho vị trí Backend Developer',
    'Tìm việc Python tại TP.HCM',
    '/profile',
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
          title="Mở Trợ lý Tìm việc AI"
        >
          <Sparkles size={20} />
          <span>Trợ lý AI</span>
        </button>
      )}

      {/* Slide-in Drawer Container */}
      <div className={`ai-drawer ${isAIDrawerOpen ? 'open' : ''}`}>
        {/* Drawer Header */}
        <div className="ai-drawer-header">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <div
              style={{
                width: 34,
                height: 34,
                borderRadius: 'var(--radius-md)',
                background: 'linear-gradient(135deg, var(--primary), var(--hitl-accent))',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#fff',
              }}
            >
              <Bot size={20} />
            </div>
            <div>
              <div style={{ fontWeight: 700, fontSize: '0.98rem', color: 'var(--text-main)' }}>
                JobAgent Career Assistant
              </div>
              <div style={{ fontSize: '0.72rem', color: 'var(--hitl-border)', fontWeight: 600 }}>
                Trợ lý Thông minh • Sẵn sàng hỗ trợ
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', gap: 6 }}>
            <button
              className="btn btn-secondary btn-icon-only btn-sm"
              onClick={() => {
                agentService.sendMessage('/clear').then(res => setMessages([res]));
              }}
              title="Làm mới cuộc trò chuyện"
            >
              <Trash2 size={15} />
            </button>
            <button
              className="btn btn-secondary btn-icon-only btn-sm"
              onClick={() => setIsAIDrawerOpen(false)}
            >
              <X size={16} />
            </button>
          </div>
        </div>

        {/* Drawer Message Stream */}
        <div className="ai-drawer-body">
          {messages.map(msg => (
            <div
              key={msg.id}
              style={{
                display: 'flex',
                flexDirection: 'column',
                alignItems: msg.sender === 'user' ? 'flex-end' : 'flex-start',
              }}
            >
              {/* Message Header Avatar & Time */}
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  marginBottom: 4,
                  fontSize: '0.72rem',
                  color: 'var(--text-dim)',
                }}
              >
                {msg.sender === 'user' ? (
                  <>
                    <span>Bạn</span>
                    <span>• {msg.timestamp}</span>
                  </>
                ) : (
                  <>
                    <Sparkles size={12} color="var(--primary)" />
                    <span>JobAgent AI</span>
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
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '10px 14px', background: 'var(--bg-surface-elevated)', borderRadius: 'var(--radius-md)', alignSelf: 'flex-start', width: 'fit-content' }}>
              <Sparkles size={16} color="var(--primary)" className="spin" />
              <span style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                AI đang xử lý yêu cầu và tra cứu dữ liệu...
              </span>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Drawer Footer & Input */}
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
                boxShadow: '0 4px 20px rgba(0,0,0,0.3)',
                padding: '6px 0',
                marginBottom: 8,
                maxHeight: 220,
                overflowY: 'auto',
                zIndex: 10,
              }}
            >
              <div style={{ padding: '6px 12px', fontSize: '0.72rem', color: 'var(--text-dim)', fontWeight: 700, borderBottom: '1px solid var(--border-color)', display: 'flex', alignItems: 'center', gap: 5 }}>
                <Terminal size={12} color="var(--primary)" /> LỆNH NHANH (SLASH COMMANDS)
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
                  onMouseEnter={e => (e.currentTarget.style.background = 'rgba(99, 102, 241, 0.12)')}
                  onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
                >
                  <div>
                    <strong style={{ color: 'var(--primary)' }}>{sc.label}</strong>
                    <span style={{ color: 'var(--text-dim)', marginLeft: 8, fontSize: '0.78rem' }}>{sc.desc}</span>
                  </div>
                  <span style={{ fontSize: '0.7rem', color: 'var(--text-dim)', fontStyle: 'italic' }}>chọn</span>
                </div>
              ))}
            </div>
          )}

          {/* Quick prompt suggestions chips */}
          <div style={{ marginBottom: 10 }}>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)', fontWeight: 600, marginBottom: 4 }}>
              Gợi ý câu hỏi & lệnh nhanh:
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
              placeholder="Nhập yêu cầu hoặc gõ / để xem lệnh nhanh (/match, /gap, /compare, /cv)..."
              value={inputQuery}
              onChange={e => setInputQuery(e.target.value)}
              disabled={isLoading}
            />
            <button
              type="submit"
              className="btn btn-primary"
              disabled={!inputQuery.trim() || isLoading}
            >
              <Send size={16} />
            </button>
          </form>
        </div>
      </div>
    </>
  );
};
