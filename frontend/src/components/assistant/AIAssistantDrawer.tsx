import React, { useState, useEffect, useRef } from 'react';
import { useApp } from '../../context/AppContext';
import { agentService } from '../../services/agentService';
import { ChatMessage, PendingAction } from '../../types';
import { PendingActionCard } from './PendingActionCard';
import { ClarifyCard } from './ClarifyCard';
import { FitAnalysisCard } from './FitAnalysisCard';
import { Sparkles, Send, X, Bot, User, Trash2 } from 'lucide-react';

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
          content: 'Xin lỗi, đã xảy ra lỗi kết nối với Agent. Vui lòng thử lại sau giây lát.',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleResumeHITL = async (action: PendingAction, confirmed: boolean) => {
    setIsLoading(true);
    try {
      const resumeResponse = await agentService.resumeAction(action, confirmed);
      setMessages(prev => [...prev, resumeResponse]);
      if (confirmed) {
        addToast('Thao tác ghi cơ sở dữ liệu đã hoàn tất thành công!', 'success');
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
    'Tìm việc làm Python tại Hà Nội',
    'Đánh giá job #1 với hồ sơ của tôi',
    'Phân tích skill gap job #2',
    'Lưu job #1 vào danh sách',
    'Cập nhật hồ sơ thêm kỹ năng Docker',
  ];

  return (
    <>
      {/* Floating launcher button when drawer is closed */}
      {!isAIDrawerOpen && (
        <button
          className="floating-ai-btn"
          onClick={() => setIsAIDrawerOpen(true)}
          title="Mở Trợ lý Tìm việc AI (Hỗ trợ Human-in-the-Loop)"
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
                LangGraph Multi-Agent • HITL Guard Active
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', gap: 6 }}>
            <button
              className="btn btn-secondary btn-icon-only btn-sm"
              onClick={() => setMessages([agentService.getInitialWelcomeMessage()])}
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

                {/* HITL Programmatic Card */}
                {msg.pending_action && (
                  <PendingActionCard
                    action={msg.pending_action}
                    onConfirm={() => handleResumeHITL(msg.pending_action!, true)}
                    onCancel={() => handleResumeHITL(msg.pending_action!, false)}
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

                {/* Fit Analysis Visual Card */}
                {msg.fit_analysis && (
                  <FitAnalysisCard data={msg.fit_analysis} />
                )}
              </div>
            </div>
          ))}

          {/* Typing Loading Indicator */}
          {isLoading && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '10px 14px', background: 'var(--bg-surface-elevated)', borderRadius: 'var(--radius-md)', alignSelf: 'flex-start', width: 'fit-content' }}>
              <Sparkles size={16} color="var(--primary)" className="spin" />
              <span style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                Tác tử đang suy nghĩ & tra cứu dữ liệu...
              </span>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Drawer Footer & Input */}
        <div className="ai-drawer-footer">
          {/* Quick prompt suggestions chips */}
          <div style={{ marginBottom: 10 }}>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)', fontWeight: 600, marginBottom: 4 }}>
              Gợi ý câu hỏi nhanh:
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
              placeholder="Nhập yêu cầu (vd: Đánh giá job #1, Lưu job #2...)"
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
