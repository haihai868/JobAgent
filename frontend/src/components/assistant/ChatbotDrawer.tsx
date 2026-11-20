import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  MessageSquare,
  RotateCcw,
  Send,
  SlidersHorizontal,
  Trash2,
  X,
} from 'lucide-react';
import { agentApi } from '../../services/api';
import { ApiError } from '../../services/apiClient';
import type {
  AgentMemoryResponse,
  ChatResponse,
  JobItemResponse,
  PendingActionPayload,
} from '../../types/api';
import {
  ClarifyCard,
  CVDraftMiniCard,
  FitAnalysisCard,
  JobComparisonMiniCard,
  PendingActionCard,
  SkillGapCard,
} from './ArtifactCards';

export interface ChatMessageItem {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  response?: ChatResponse;
  hitlState?: 'confirmed' | 'cancelled';
}

interface ChatbotDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  isAuthenticated: boolean;
  threadId: string;
  messages: ChatMessageItem[];
  setMessages: React.Dispatch<React.SetStateAction<ChatMessageItem[]>>;
  activeJob: { job: JobItemResponse; index: number } | null;
  onClearActiveJob: () => void;
  availableJobs: JobItemResponse[];
  onResetThread: () => void;
  onSendQuery: (query: string) => Promise<void>;
  onActionCompleted: () => void;
  onCopyText: (text: string) => void;
  onDownloadMarkdown: (title: string, content: string) => void;
  isSending: boolean;
}

const SLASH_COMMANDS = [
  { cmd: '/match', desc: 'Đánh giá độ phù hợp với hồ sơ năng lực' },
  { cmd: '/gap', desc: 'Phân tích khoảng cách kỹ năng và lộ trình học' },
  { cmd: '/cv', desc: 'Tạo bản thảo CV chuẩn ATS theo công việc' },
  { cmd: '/compare', desc: 'So sánh nhiều công việc cạnh nhau' },
  { cmd: '/saved', desc: 'Xem danh sách việc làm đã lưu' },
  { cmd: '/profile', desc: 'Xem tóm tắt hồ sơ năng lực hiện tại' },
  { cmd: '/help', desc: 'Xem hướng dẫn lệnh nhanh' },
];

export const ChatbotDrawer: React.FC<ChatbotDrawerProps> = ({
  isOpen,
  onClose,
  isAuthenticated,
  threadId,
  messages,
  setMessages,
  activeJob,
  onClearActiveJob,
  availableJobs,
  onResetThread,
  onSendQuery,
  onActionCompleted,
  onCopyText,
  onDownloadMarkdown,
  isSending,
}) => {
  const [input, setInput] = useState('');
  const [resumingId, setResumingId] = useState<string | null>(null);
  const [showMemory, setShowMemory] = useState(false);
  const [memoryData, setMemoryData] = useState<AgentMemoryResponse | null>(null);
  const [loadingMemory, setLoadingMemory] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isSending]);

  const trimmed = input.trim();
  const showSlashMenu = trimmed.startsWith('/') || trimmed.includes('@');

  const popoverItems = useMemo(() => {
    if (!showSlashMenu) return [];
    const lower = trimmed.toLowerCase();
    const out: Array<{ label: string; desc: string; fill: string }> = [];

    if (trimmed.startsWith('/')) {
      const parts = trimmed.split(/\s+/);
      const baseCmd = parts[0].toLowerCase();
      const matchingCmds = SLASH_COMMANDS.filter((c) => c.cmd.startsWith(baseCmd));
      if (parts.length === 1 && !trimmed.endsWith(' ')) {
        for (const c of matchingCmds) {
          const suffix =
            ['/match', '/gap', '/cv'].includes(c.cmd) && activeJob
              ? ` #${activeJob.index}`
              : '';
          out.push({
            label: `${c.cmd}${suffix}`,
            desc: activeJob && suffix ? `${c.desc} • ${activeJob.job.company}` : c.desc,
            fill: `${c.cmd}${suffix} `,
          });
        }
      } else if (['/match', '/gap', '/cv', '/compare'].includes(baseCmd)) {
        availableJobs.slice(0, 5).forEach((j, idx) => {
          out.push({
            label: `${baseCmd} #${idx + 1}`,
            desc: `${j.title} — ${j.company}`,
            fill: `${baseCmd} ${idx + 1}`,
          });
        });
      }
    }

    if (trimmed.includes('@') || (lower.startsWith('/gap ') || lower.startsWith('/match '))) {
      if (out.length === 0) {
        availableJobs.slice(0, 5).forEach((j, idx) => {
          out.push({
            label: `#${idx + 1} ${j.company}`,
            desc: j.title,
            fill: trimmed.replace(/@\S*$/, `#${idx + 1} ${j.title}`),
          });
        });
      }
    }
    return out;
  }, [showSlashMenu, trimmed, activeJob, availableJobs]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = input.trim();
    if (!q || isSending) return;
    setInput('');
    await onSendQuery(q);
  };

  const handleHitlDecision = async (
    msgId: string,
    _action: PendingActionPayload,
    confirmed: boolean,
  ) => {
    setResumingId(msgId);
    try {
      const res = await agentApi.resume(threadId, confirmed);
      setMessages((prev) => [
        ...prev.map((m) =>
          m.id === msgId
            ? { ...m, hitlState: confirmed ? ('confirmed' as const) : ('cancelled' as const) }
            : m,
        ),
        {
          id: `ai-${Date.now()}`,
          role: 'assistant',
          content: res.final_answer,
        },
      ]);
      if (confirmed) {
        onActionCompleted();
      }
    } catch (err) {
      const msg =
        err instanceof ApiError ? err.detail : 'Không thể hoàn tất bước xác nhận thao tác.';
      setMessages((prev) => [
        ...prev,
        { id: `err-${Date.now()}`, role: 'assistant', content: msg },
      ]);
    } finally {
      setResumingId(null);
    }
  };

  const handleToggleMemory = async () => {
    if (showMemory) {
      setShowMemory(false);
      return;
    }
    setShowMemory(true);
    setLoadingMemory(true);
    try {
      const mem = await agentApi.getMemory(threadId);
      setMemoryData(mem);
    } catch {
      setMemoryData(null);
    } finally {
      setLoadingMemory(false);
    }
  };

  const handleClearMemory = async () => {
    await agentApi.clearMemory('long_term');
    const mem = await agentApi.getMemory(threadId);
    setMemoryData(mem);
  };

  return (
    <aside className="chat-drawer" aria-label="Chatbot AI">
      <div className="chat-drawer-header">
        <div className="chat-header-top">
          <div className="chat-title-wrap">
            <MessageSquare size={17} style={{ color: 'var(--color-brand-text)' }} />
            <span>Chatbot AI</span>
          </div>
          <div style={{ display: 'flex', gap: 6 }}>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={handleToggleMemory}
              title="Xem tiêu chí đã ghi nhớ"
            >
              <SlidersHorizontal size={12} />
              Ghi nhớ
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={onResetThread}
              title="Làm mới hội thoại"
            >
              <RotateCcw size={12} />
              Hội thoại mới
            </button>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={onClose}
              aria-label="Thu gọn Chatbot AI"
              style={{ padding: '0 6px' }}
            >
              <X size={15} />
            </button>
          </div>
        </div>

        {activeJob && (
          <div className="active-job-banner">
            <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              Đang chọn: #{activeJob.index} {activeJob.job.title} — {activeJob.job.company}
            </span>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={onClearActiveJob}
              style={{ height: 22, padding: '0 4px', color: 'var(--color-brand-text)' }}
              aria-label="Bỏ chọn ngữ cảnh công việc"
            >
              <X size={13} />
            </button>
          </div>
        )}
      </div>

      {showMemory && (
        <div
          style={{
            padding: '12px 16px',
            borderBottom: '1px solid var(--color-border-subtle)',
            backgroundColor: 'var(--color-bg-elevated)',
            display: 'flex',
            flexDirection: 'column',
            gap: 8,
            fontSize: 12,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <strong>Sở thích nghề nghiệp đã ghi nhớ</strong>
            {isAuthenticated && (
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={handleClearMemory}
                style={{ height: 24, fontSize: 11 }}
              >
                <Trash2 size={12} />
                Xóa sở thích
              </button>
            )}
          </div>
          {!isAuthenticated ? (
            <div style={{ color: 'var(--color-text-muted)' }}>
              Bạn đang ở chế độ khách. Đăng nhập để Chatbot AI ghi nhớ sở thích tìm việc lâu dài.
            </div>
          ) : loadingMemory ? (
            <div style={{ color: 'var(--color-text-muted)' }}>Đang tải dữ liệu...</div>
          ) : (
            <>
              <div style={{ color: 'var(--color-text-secondary)', whiteSpace: 'pre-wrap' }}>
                {memoryData?.long_term.memory_block ||
                  'Chưa có sở thích nào được ghi nhận. Hãy trao đổi về vị trí, kỹ năng hoặc khu vực bạn quan tâm.'}
              </div>
              {memoryData?.short_term.session_summary && (
                <div style={{ color: 'var(--color-text-muted)', fontSize: 11 }}>
                  Tóm tắt phiên hiện tại: {memoryData.short_term.session_summary}
                </div>
              )}
            </>
          )}
        </div>
      )}

      <div className="chat-messages">
        {messages.map((m) =>
          m.role === 'user' ? (
            <div key={m.id} className="chat-msg-user-row">
              <div className="chat-bubble-user">{m.content}</div>
            </div>
          ) : (
            <div key={m.id} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {m.content && (
                <div className="chat-bubble-ai">{m.content.replace(/\*\*/g, '')}</div>
              )}
              {m.response?.fit_analysis && <FitAnalysisCard data={m.response.fit_analysis} />}
              {m.response?.skill_gap_analysis && (
                <SkillGapCard data={m.response.skill_gap_analysis} />
              )}
              {m.response?.job_comparison && (
                <JobComparisonMiniCard data={m.response.job_comparison} />
              )}
              {m.response?.cv_draft && (
                <CVDraftMiniCard
                  data={m.response.cv_draft}
                  onCopy={onCopyText}
                  onDownload={onDownloadMarkdown}
                />
              )}
              {m.response?.pending_action && (
                <PendingActionCard
                  action={m.response.pending_action}
                  resolvedState={m.hitlState}
                  loading={resumingId === m.id}
                  onConfirm={() => handleHitlDecision(m.id, m.response!.pending_action!, true)}
                  onCancel={() => handleHitlDecision(m.id, m.response!.pending_action!, false)}
                />
              )}
              {m.response?.clarify_data && (
                <ClarifyCard
                  data={m.response.clarify_data}
                  onQuickSelect={(text) => {
                    void onSendQuery(text);
                  }}
                />
              )}
            </div>
          ),
        )}

        {isSending && (
          <div className="chat-bubble-ai" style={{ color: 'var(--color-text-muted)' }}>
            Đang xử lý yêu cầu...
          </div>
        )}
        <div ref={endRef} />
      </div>

      <div className="chat-composer-wrap">
        {popoverItems.length > 0 && (
          <div className="slash-popover">
            <div className="slash-popover-title">Gợi ý lệnh nhanh và công việc (gõ / hoặc @)</div>
            {popoverItems.map((item, idx) => (
              <button
                key={`${item.label}-${idx}`}
                type="button"
                className="slash-option"
                onClick={() => setInput(item.fill)}
              >
                <span className="slash-cmd">{item.label}</span>
                <span className="slash-desc">{item.desc}</span>
              </button>
            ))}
          </div>
        )}

        <form onSubmit={handleSubmit} className="chat-input-row">
          <input
            className="input"
            type="text"
            placeholder="Nhập yêu cầu hoặc gõ / để chọn lệnh nhanh..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={isSending}
          />
          <button
            type="submit"
            className="btn btn-primary"
            disabled={isSending || !input.trim()}
            style={{ padding: '0 14px' }}
          >
            <Send size={14} />
            Gửi
          </button>
        </form>
      </div>
    </aside>
  );
};
