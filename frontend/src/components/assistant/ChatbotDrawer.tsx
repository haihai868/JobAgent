import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowRight,
  Clock,
  HelpCircle,
  History,
  Layers,
  Lock,
  MapPin,
  MessageSquare,
  Plus,
  RefreshCw,
  RotateCcw,
  Scale,
  Search,
  Send,
  SlidersHorizontal,
  Square,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  X,
} from 'lucide-react';
import { agentApi } from '../../services/api';
import { ApiError } from '../../services/apiClient';
import type {
  AgentMemoryResponse,
  ChatResponse,
  ChatThreadSummary,
  JobItemResponse,
  JobPickerOption,
  PendingActionPayload,
} from '../../types/api';
import {
  ClarifyCard,
  CVDraftMiniCard,
  FitAnalysisCard,
  JobComparisonMiniCard,
  JobPickerCard,
  PendingActionCard,
  SkillGapCard,
} from './ArtifactCards';

export type ChatbotDrawerView = 'chat' | 'context' | 'history' | 'memory';

export interface ChatMessageItem {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  response?: ChatResponse;
  hitlState?: 'confirmed' | 'cancelled';
  feedbackRating?: 'UP' | 'DOWN';
  feedbackComment?: string;
  isStreaming?: boolean;
  streamStatus?: string | null;
  stoppedByUser?: boolean;
}

interface ChatbotDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  drawerView: ChatbotDrawerView;
  onChangeDrawerView: (view: ChatbotDrawerView) => void;
  isAuthenticated: boolean;
  threadId: string;
  messages: ChatMessageItem[];
  setMessages: React.Dispatch<React.SetStateAction<ChatMessageItem[]>>;
  activeJob: { job: JobItemResponse; index: number } | null;
  onClearActiveJob: () => void;
  chatContextJobs: JobPickerOption[];
  chatContextSource: 'user' | 'cv' | 'saved' | 'random' | null;
  threads: ChatThreadSummary[];
  loadingThreads: boolean;
  onSelectThread: (threadId: string) => Promise<void>;
  onDeleteThread: (threadId: string) => Promise<void>;
  onRefreshThreads: () => void;
  onResetThread: () => void;
  onSendQuery: (query: string) => Promise<void>;
  onStopStream?: () => void;
  onActionCompleted: () => void;
  onOpenJobDetail: (jobId: string) => void;
  onRequireAuth: () => void;
  onCopyText: (text: string) => void;
  onDownloadMarkdown: (title: string, content: string) => void;
  isSending: boolean;
}

const SLASH_COMMANDS = [
  { cmd: '/search', desc: 'Tìm kiếm việc làm trong kho hệ thống' },
  { cmd: '/websearch', desc: 'Tìm kiếm việc làm mới trực tiếp trên Web' },
  { cmd: '/match', desc: 'Đánh giá độ phù hợp với công việc trong ngữ cảnh chat' },
  { cmd: '/gap', desc: 'Phân tích khoảng cách kỹ năng và lộ trình học' },
  { cmd: '/compare', desc: 'So sánh nhiều công việc trong ngữ cảnh chat' },
  { cmd: '/cv', desc: 'Tạo bản thảo CV chuẩn ATS từ hồ sơ cá nhân' },
  { cmd: '/saved', desc: 'Xem danh sách việc làm đã lưu' },
  { cmd: '/profile', desc: 'Xem tóm tắt hồ sơ năng lực hiện tại' },
  { cmd: '/clear', desc: 'Làm mới ngữ cảnh tìm kiếm hiện tại' },
  { cmd: '/help', desc: 'Xem hướng dẫn lệnh nhanh' },
];

function normalizeSearchText(text: string): string {
  return text
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim();
}

function formatThreadTime(isoString: string): string {
  try {
    return new Date(isoString).toLocaleString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return '';
  }
}

export const ChatbotDrawer: React.FC<ChatbotDrawerProps> = ({
  isOpen,
  onClose,
  drawerView,
  onChangeDrawerView,
  isAuthenticated,
  threadId,
  messages,
  setMessages,
  activeJob,
  onClearActiveJob,
  chatContextJobs,
  chatContextSource,
  threads,
  loadingThreads,
  onSelectThread,
  onDeleteThread,
  onRefreshThreads,
  onResetThread,
  onSendQuery,
  onStopStream,
  onActionCompleted,
  onOpenJobDetail,
  onRequireAuth,
  onCopyText,
  onDownloadMarkdown,
  isSending,
}) => {
  const [input, setInput] = useState('');
  const [resumingId, setResumingId] = useState<string | null>(null);
  const [feedbackBusyId, setFeedbackBusyId] = useState<string | null>(null);
  const [commentingMsgId, setCommentingMsgId] = useState<string | null>(null);
  const [feedbackDraft, setFeedbackDraft] = useState('');
  const [historyFilter, setHistoryFilter] = useState('');
  const [memoryData, setMemoryData] = useState<AgentMemoryResponse | null>(null);
  const [loadingMemory, setLoadingMemory] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const refreshThreadsRef = useRef(onRefreshThreads);
  refreshThreadsRef.current = onRefreshThreads;

  useEffect(() => {
    if (drawerView === 'chat') {
      endRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, isSending, drawerView]);

  useEffect(() => {
    if (!isOpen || drawerView !== 'history' || !isAuthenticated) return;
    refreshThreadsRef.current();
  }, [isOpen, drawerView, isAuthenticated]);

  useEffect(() => {
    if (!isOpen || drawerView !== 'memory') return;
    if (!isAuthenticated) {
      setMemoryData(null);
      setLoadingMemory(false);
      return;
    }
    let cancelled = false;
    setLoadingMemory(true);
    agentApi
      .getMemory(threadId)
      .then((mem) => {
        if (!cancelled) setMemoryData(mem);
      })
      .catch(() => {
        if (!cancelled) setMemoryData(null);
      })
      .finally(() => {
        if (!cancelled) setLoadingMemory(false);
      });
    return () => {
      cancelled = true;
    };
  }, [isOpen, drawerView, threadId, isAuthenticated]);

  const trimmed = input.trim();
  const showSlashMenu = drawerView === 'chat' && (trimmed.startsWith('/') || trimmed.includes('@'));

  const sourceLabel =
    chatContextSource === 'saved'
      ? 'Việc làm đã lưu gần nhất'
      : chatContextSource === 'random'
        ? 'Gợi ý ngẫu nhiên'
        : chatContextSource === 'cv'
          ? 'Tìm theo hồ sơ'
          : 'Tìm kiếm trong chat';

  const filteredThreads = useMemo(() => {
    const needle = historyFilter.trim().toLowerCase();
    if (!needle) return threads;
    return threads.filter(
      (th) =>
        th.title.toLowerCase().includes(needle) ||
        th.last_message_preview.toLowerCase().includes(needle),
    );
  }, [threads, historyFilter]);

  const popoverItems = useMemo(() => {
    if (!showSlashMenu) return [];
    const out: Array<{ label: string; desc: string; fill: string }> = [];

    const filterContextJobs = (rawFilter: string): JobPickerOption[] => {
      const needle = normalizeSearchText(rawFilter);
      if (!needle) return chatContextJobs.slice(0, 5);
      return chatContextJobs
        .filter((j) => {
          const hay = normalizeSearchText(
            `${j.ordinal} #${j.ordinal} ${j.title} ${j.company} ${j.location || ''}`,
          );
          return hay.includes(needle);
        })
        .slice(0, 5);
    };

    if (trimmed.startsWith('/')) {
      const parts = trimmed.split(/\s+/);
      const baseCmd = parts[0].toLowerCase();
      const hasArgSeparator = parts.length > 1 || input.endsWith(' ');
      const matchingCmds = SLASH_COMMANDS.filter((c) => c.cmd.startsWith(baseCmd));

      if (!hasArgSeparator) {
        for (const c of matchingCmds) {
          out.push({
            label: c.cmd,
            desc: c.desc,
            fill: `${c.cmd} `,
          });
        }
      } else if (['/match', '/gap', '/compare'].includes(baseCmd)) {
        const trailingArg = trimmed.slice(baseCmd.length).trim();
        const trailingForFilter = trailingArg.includes('@')
          ? trailingArg.split('@').pop() || ''
          : trailingArg;

        if (chatContextJobs.length > 0) {
          const matched = filterContextJobs(trailingForFilter);
          if (matched.length > 0) {
            matched.forEach((j) => {
              out.push({
                label: `${baseCmd} #${j.ordinal}`,
                desc: `${j.title} — ${j.company} (${sourceLabel})`,
                fill: `${baseCmd} ${j.ordinal}`,
              });
            });
          } else {
            out.push({
              label: `Không thấy '${trailingForFilter}'`,
              desc: `Chỉ tra cứu trong ${chatContextJobs.length} việc làm #1..#${chatContextJobs.length} của ngữ cảnh hiện tại`,
              fill: `${baseCmd} `,
            });
          }
        } else {
          out.push({
            label: baseCmd,
            desc: 'Ngữ cảnh chat đang trống — gửi lệnh để xem việc đã lưu hoặc gợi ý ngẫu nhiên',
            fill: baseCmd,
          });
        }
      }
    }

    if (trimmed.includes('@') && out.length === 0) {
      const mentionNeedle = trimmed.split('@').pop() || '';
      if (chatContextJobs.length > 0) {
        const matched = filterContextJobs(mentionNeedle);
        if (matched.length > 0) {
          matched.forEach((j) => {
            out.push({
              label: `#${j.ordinal} ${j.company}`,
              desc: `${j.title} (${sourceLabel})`,
              fill: input.replace(/@[^@\s]*$/, `#${j.ordinal} `),
            });
          });
        } else {
          out.push({
            label: `Không thấy '${mentionNeedle}'`,
            desc: `Chỉ gợi ý trong ${chatContextJobs.length} việc làm #1..#${chatContextJobs.length} của phiên chat`,
            fill: input,
          });
        }
      } else {
        out.push({
          label: 'Chưa có ngữ cảnh tìm kiếm',
          desc: 'Dùng /search, /websearch hoặc gửi /match để tải gợi ý từ việc đã lưu / ngẫu nhiên',
          fill: '/search ',
        });
      }
    }
    return out;
  }, [showSlashMenu, trimmed, input, chatContextJobs, sourceLabel]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = input.trim();
    if (!q || isSending) return;
    setInput('');
    await onSendQuery(q);
  };

  const handleSubmitFeedback = async (
    msgId: string,
    logId: string,
    rating: 'UP' | 'DOWN',
    comment?: string,
  ) => {
    setFeedbackBusyId(msgId);
    try {
      await agentApi.submitFeedback({
        log_id: logId,
        rating,
        comment: comment?.trim() || null,
      });
      setMessages((prev) =>
        prev.map((m) =>
          m.id === msgId
            ? {
                ...m,
                feedbackRating: rating,
                feedbackComment: comment?.trim() || m.feedbackComment,
              }
            : m,
        ),
      );
      if (rating === 'DOWN' && comment === undefined) {
        setCommentingMsgId(msgId);
        setFeedbackDraft('');
      } else {
        setCommentingMsgId(null);
        setFeedbackDraft('');
      }
    } catch {
      // keep silent so chat flow stays smooth
    } finally {
      setFeedbackBusyId(null);
    }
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
      if (isAuthenticated) {
        onRefreshThreads();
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

  const handleClearMemory = async () => {
    await agentApi.clearMemory('long_term');
    const mem = await agentApi.getMemory(threadId);
    setMemoryData(mem);
  };

  const runInChat = (commandText: string) => {
    onChangeDrawerView('chat');
    void onSendQuery(commandText);
  };

  const insertTokenAndFocusChat = (text: string) => {
    onChangeDrawerView('chat');
    setInput((prev) => {
      const clean = text.trim();
      if (clean.startsWith('/')) return `${clean} `;
      const base = prev.trimEnd();
      return base ? `${base} ${clean} ` : `${clean} `;
    });
    window.setTimeout(() => {
      inputRef.current?.focus();
    }, 30);
  };

  return (
    <aside className="chat-drawer" aria-label="Chatbot AI">
      <div className="chat-drawer-header">
        <div className="chat-header-top">
          <div className="chat-title-wrap">
            <MessageSquare size={17} style={{ color: 'var(--color-brand-text)' }} />
            <span>Chatbot AI</span>
          </div>
          <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
            {isAuthenticated && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => {
                  onResetThread();
                  onChangeDrawerView('chat');
                }}
                title="Bắt đầu đoạn hội thoại mới"
              >
                <RotateCcw size={12} />
                Hội thoại mới
              </button>
            )}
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

        {isAuthenticated && (
          <>
            <nav className="chat-box-tabs" aria-label="Chuyển trang trong Chatbot AI">
              <button
                type="button"
                className={`chat-box-tab ${drawerView === 'chat' ? 'active' : ''}`}
                onClick={() => onChangeDrawerView('chat')}
              >
                <MessageSquare size={12} />
                <span>Trò chuyện</span>
              </button>

              <button
                type="button"
                className={`chat-box-tab ${drawerView === 'context' ? 'active' : ''}`}
                onClick={() => onChangeDrawerView('context')}
              >
                <Layers size={12} />
                <span>Ngữ cảnh{chatContextJobs.length > 0 ? ` (${chatContextJobs.length})` : ''}</span>
              </button>

              <button
                type="button"
                className={`chat-box-tab ${drawerView === 'history' ? 'active' : ''}`}
                onClick={() => onChangeDrawerView('history')}
              >
                <History size={12} />
                <span>Lịch sử{threads.length > 0 ? ` (${threads.length})` : ''}</span>
              </button>

              <button
                type="button"
                className={`chat-box-tab ${drawerView === 'memory' ? 'active' : ''}`}
                onClick={() => onChangeDrawerView('memory')}
              >
                <SlidersHorizontal size={12} />
                <span>Ghi nhớ</span>
              </button>
            </nav>

            {drawerView === 'chat' && activeJob && (
              <div className="active-job-banner">
                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  Đang xem trên trang: #{activeJob.index} {activeJob.job.title} — {activeJob.job.company}
                </span>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={onClearActiveJob}
                  style={{ height: 22, padding: '0 4px', color: 'var(--color-brand-text)' }}
                  aria-label="Bỏ chọn công việc đang xem"
                >
                  <X size={13} />
                </button>
              </div>
            )}
          </>
        )}
      </div>

      {!isAuthenticated ? (
        <div className="chat-drawer-subpage">
          <div className="chat-box-card" style={{ alignItems: 'flex-start', gap: 10 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13.5, fontWeight: 600, color: 'var(--color-text-primary)' }}>
              <Lock size={15} style={{ color: 'var(--color-brand-text)' }} />
              <span>Đăng nhập để sử dụng Chatbot AI</span>
            </div>
            <p style={{ margin: 0, fontSize: 12.5, color: 'var(--color-text-secondary)', lineHeight: 1.55 }}>
              Chatbot AI hỗ trợ tìm việc theo hồ sơ, chấm điểm độ phù hợp, phân tích khoảng cách kỹ năng, lưu việc làm và tạo bản thảo CV chuẩn ATS. Vui lòng đăng nhập để bắt đầu trò chuyện.
            </p>
            <button type="button" className="btn btn-primary btn-sm" onClick={onRequireAuth}>
              Đăng nhập ngay
            </button>
          </div>
        </div>
      ) : (
        <>

      {drawerView === 'context' && (
        <div className="chat-drawer-subpage">
          <div className="chat-subpage-header">
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
              <strong style={{ fontSize: 13.5, color: 'var(--color-text-primary)' }}>
                Ngữ cảnh tham chiếu ({chatContextJobs.length})
              </strong>
              {chatContextJobs.length > 0 && (
                <span className="badge badge-accent" style={{ fontSize: 11 }}>
                  {sourceLabel}
                </span>
              )}
            </div>
            {chatContextJobs.length > 0 && (
              <button
                type="button"
                className="btn btn-outline-muted btn-sm"
                disabled={isSending}
                onClick={() => void onSendQuery('/clear')}
                style={{ height: 26, fontSize: 11 }}
              >
                <Trash2 size={11} />
                Xóa ngữ cảnh
              </button>
            )}
          </div>

          {chatContextJobs.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {chatContextJobs.length >= 2 && (
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={isSending}
                  onClick={() => runInChat('/compare 1, 2')}
                  style={{ width: '100%' }}
                >
                  <Scale size={13} />
                  So sánh nhanh #1 & #2
                </button>
              )}

              {chatContextJobs.map((job) => (
                <div key={job.id} className="chat-box-card">
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                    <div style={{ minWidth: 0, flex: 1 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap', marginBottom: 3 }}>
                        <span className="badge badge-index">#{job.ordinal}</span>
                        <span
                          className={job.salary_range ? 'badge badge-emerald' : 'badge'}
                          style={{ fontSize: 10.5, padding: '1px 6px' }}
                        >
                          {job.salary_range || 'Thỏa thuận'}
                        </span>
                        {job.is_remote && <span className="badge badge-accent" style={{ fontSize: 10.5, padding: '1px 6px' }}>Remote</span>}
                        {job.is_saved && <span className="badge" style={{ fontSize: 10.5, padding: '1px 6px' }}>Đã lưu</span>}
                      </div>
                      <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--color-text-primary)', lineHeight: 1.35 }}>
                        {job.title}
                      </div>
                      <div style={{ fontSize: 11.5, color: 'var(--color-text-muted)', marginTop: 2, display: 'flex', alignItems: 'center', gap: 4, flexWrap: 'wrap' }}>
                        <span>{job.company}</span>
                        {job.location && (
                          <>
                            <span>•</span>
                            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 2 }}>
                              <MapPin size={11} />
                              {job.location}
                            </span>
                          </>
                        )}
                      </div>
                    </div>
                  </div>

                  {job.required_skills.length > 0 && (
                    <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                      {job.required_skills.slice(0, 3).map((skill) => (
                        <span key={skill} className="badge" style={{ fontSize: 10.5, padding: '1px 6px' }}>
                          {skill}
                        </span>
                      ))}
                    </div>
                  )}

                  <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap', paddingTop: 6, borderTop: '1px solid var(--color-border-subtle)' }}>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      disabled={isSending}
                      onClick={() => runInChat(`/match ${job.ordinal}`)}
                      style={{ height: 26, fontSize: 11, padding: '0 8px' }}
                    >
                      Match #{job.ordinal}
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={isSending}
                      onClick={() => runInChat(`/gap ${job.ordinal}`)}
                      style={{ height: 26, fontSize: 11, padding: '0 8px' }}
                    >
                      Gap #{job.ordinal}
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={() => insertTokenAndFocusChat(`#${job.ordinal}`)}
                      style={{ height: 26, fontSize: 11, padding: '0 8px' }}
                    >
                      Chèn #{job.ordinal}
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => onOpenJobDetail(job.id)}
                      style={{ height: 26, fontSize: 11, padding: '0 6px' }}
                    >
                      Chi tiết
                      <ArrowRight size={11} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="chat-box-card" style={{ alignItems: 'flex-start' }}>
              <div style={{ fontSize: 12.5, fontWeight: 600, color: 'var(--color-text-primary)' }}>
                Chưa có việc làm trong ngữ cảnh chat
              </div>
              <p style={{ margin: 0, fontSize: 12, color: 'var(--color-text-secondary)', lineHeight: 1.5 }}>
                Tìm bằng <code>/search</code> hoặc <code>/websearch</code> để tạo danh sách <code>#1..#5</code>, hoặc gọi <code>/match</code> để nhận gợi ý từ việc làm đã lưu và ngẫu nhiên.
              </p>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={isSending}
                  onClick={() => runInChat('/search Python')}
                  style={{ height: 27, fontSize: 11.5 }}
                >
                  Thử /search Python
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={isSending}
                  onClick={() => runInChat('/match')}
                  style={{ height: 27, fontSize: 11.5 }}
                >
                  Gợi ý với /match
                </button>
              </div>
            </div>
          )}

          <div className="chat-guide-step">
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 600, fontSize: 12.5, color: 'var(--color-text-primary)' }}>
              <HelpCircle size={14} style={{ color: 'var(--color-brand-text)' }} />
              <span>Cách tham chiếu công việc chính xác</span>
            </div>
            <ul style={{ margin: '4px 0 0', paddingLeft: 16, fontSize: 12, color: 'var(--color-text-secondary)', lineHeight: 1.55 }}>
              <li>
                <strong>Bước 1 — Tạo danh sách:</strong> Gõ <code>/search &lt;từ khóa&gt;</code> hoặc <code>/websearch &lt;từ khóa&gt;</code> để đánh số <code>#1..#5</code> (tách biệt với bộ lọc ngoài trang Việc làm).
              </li>
              <li>
                <strong>Bước 2 — Tham chiếu:</strong> Dùng <code>/match</code>, <code>/gap</code>, <code>/compare</code> kèm số hoặc tên công ty (vd: <code>/match 1</code>, <code>/gap MoMo</code>, <code>/compare 1, 2</code>) hoặc gõ <code>@</code> để chọn nhanh.
              </li>
              <li>
                <strong>Khi trống &amp; lệnh CV:</strong> Nếu ngữ cảnh trống, hệ thống gợi ý việc làm đã lưu gần nhất hoặc ngẫu nhiên. Riêng <code>/cv</code> luôn dùng hồ sơ cá nhân của bạn.
              </li>
            </ul>
            <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap', marginTop: 4 }}>
              {['/search Hanoi', '/match 1', '/gap 1', '/compare 1, 2', '/cv'].map((cmd) => (
                <button
                  key={cmd}
                  type="button"
                  className="chip-btn"
                  style={{ fontSize: 11, padding: '2px 8px' }}
                  onClick={() => insertTokenAndFocusChat(cmd)}
                >
                  {cmd}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {drawerView === 'history' && (
        <div className="chat-drawer-subpage">
          <div className="chat-subpage-header">
            <strong style={{ fontSize: 13.5, color: 'var(--color-text-primary)' }}>
              Lịch sử hội thoại ({threads.length})
            </strong>
            <div style={{ display: 'flex', gap: 6 }}>
              {isAuthenticated && (
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  disabled={loadingThreads}
                  onClick={onRefreshThreads}
                  title="Tải lại danh sách hội thoại"
                  style={{ height: 26, padding: '0 7px' }}
                >
                  <RefreshCw size={12} />
                </button>
              )}
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => {
                  onResetThread();
                  onChangeDrawerView('chat');
                }}
                style={{ height: 26, fontSize: 11.5 }}
              >
                <Plus size={12} />
                Mới
              </button>
            </div>
          </div>

          {!isAuthenticated ? (
            <div className="chat-box-card">
              <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--color-text-primary)' }}>
                Đăng nhập để xem lịch sử các đoạn hội thoại
              </div>
              <p style={{ margin: 0, fontSize: 12, color: 'var(--color-text-secondary)', lineHeight: 1.5 }}>
                Ở chế độ khách, hội thoại chỉ giữ tạm trong tab hiện tại. Đăng nhập để lưu toàn bộ tin nhắn, thẻ phân tích và ngữ cảnh tìm kiếm.
              </p>
              <button type="button" className="btn btn-primary btn-sm" onClick={onRequireAuth}>
                Đăng nhập ngay
              </button>
            </div>
          ) : (
            <>
              {threads.length > 0 && (
                <div style={{ position: 'relative' }}>
                  <Search
                    size={13}
                    style={{
                      position: 'absolute',
                      left: 10,
                      top: '50%',
                      transform: 'translateY(-50%)',
                      color: 'var(--color-text-muted)',
                      pointerEvents: 'none',
                    }}
                  />
                  <input
                    type="text"
                    className="input"
                    style={{ height: 32, paddingLeft: 30, fontSize: 12 }}
                    placeholder="Tìm đoạn hội thoại cũ..."
                    value={historyFilter}
                    onChange={(e) => setHistoryFilter(e.target.value)}
                  />
                </div>
              )}

              {loadingThreads && threads.length === 0 ? (
                <div style={{ fontSize: 12.5, color: 'var(--color-text-muted)', padding: '12px 0' }}>
                  Đang tải danh sách các đoạn hội thoại...
                </div>
              ) : filteredThreads.length === 0 ? (
                <div className="chat-box-card">
                  <div style={{ fontSize: 12.5, fontWeight: 600, color: 'var(--color-text-primary)' }}>
                    {threads.length === 0 ? 'Chưa có đoạn hội thoại nào được lưu' : 'Không tìm thấy đoạn hội thoại phù hợp'}
                  </div>
                  <p style={{ margin: 0, fontSize: 12, color: 'var(--color-text-secondary)', lineHeight: 1.5 }}>
                    {threads.length === 0
                      ? 'Hãy bắt đầu trò chuyện hoặc tìm việc ở tab Trò chuyện để lưu lịch sử tại đây.'
                      : 'Thử xóa bộ lọc hoặc nhập từ khóa khác.'}
                  </p>
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {filteredThreads.map((th) => {
                    const isActive = th.thread_id === threadId;
                    return (
                      <div
                        key={th.thread_id}
                        className={`chat-history-drawer-item ${isActive ? 'active' : ''}`}
                        onClick={() => {
                          void onSelectThread(th.thread_id).then(() => {
                            onChangeDrawerView('chat');
                          });
                        }}
                        role="button"
                        tabIndex={0}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault();
                            void onSelectThread(th.thread_id).then(() => {
                              onChangeDrawerView('chat');
                            });
                          }
                        }}
                      >
                        <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 4 }}>
                          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                            <strong
                              style={{
                                fontSize: 12.5,
                                color: 'var(--color-text-primary)',
                                overflow: 'hidden',
                                textOverflow: 'ellipsis',
                                whiteSpace: 'nowrap',
                              }}
                            >
                              {th.title}
                            </strong>
                            {isActive && (
                              <span className="badge badge-accent" style={{ fontSize: 10, padding: '1px 5px' }}>
                                Đang mở
                              </span>
                            )}
                          </div>

                          {th.last_message_preview && (
                            <div
                              style={{
                                fontSize: 11.5,
                                color: 'var(--color-text-secondary)',
                                overflow: 'hidden',
                                textOverflow: 'ellipsis',
                                whiteSpace: 'nowrap',
                              }}
                            >
                              {th.last_message_preview.replace(/\*\*/g, '')}
                            </div>
                          )}

                          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', fontSize: 10.5, color: 'var(--color-text-muted)' }}>
                            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                              <Clock size={10} />
                              {formatThreadTime(th.updated_at)}
                            </span>
                            <span>• {th.message_count} tin nhắn</span>
                            {th.context_job_count > 0 && (
                              <span style={{ color: 'var(--color-brand-text)' }}>
                                • {th.context_job_count} việc làm
                              </span>
                            )}
                          </div>
                        </div>

                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={(e) => {
                            e.stopPropagation();
                            void onDeleteThread(th.thread_id);
                          }}
                          aria-label={`Xóa hội thoại ${th.title}`}
                          title="Xóa đoạn hội thoại này"
                          style={{ height: 28, padding: '0 6px', flexShrink: 0 }}
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {drawerView === 'memory' && (
        <div className="chat-drawer-subpage">
          <div className="chat-subpage-header">
            <strong style={{ fontSize: 13.5, color: 'var(--color-text-primary)' }}>
              Sở thích nghề nghiệp đã ghi nhớ
            </strong>
            {isAuthenticated && (
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={handleClearMemory}
                style={{ height: 26, fontSize: 11 }}
              >
                <Trash2 size={12} />
                Xóa sở thích
              </button>
            )}
          </div>
          {!isAuthenticated ? (
            <div className="chat-box-card" style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
              Bạn đang ở chế độ khách. Đăng nhập để Chatbot AI ghi nhớ sở thích tìm việc lâu dài.
            </div>
          ) : loadingMemory && !memoryData ? (
            <div style={{ color: 'var(--color-text-muted)', fontSize: 12.5 }}>Đang tải dữ liệu...</div>
          ) : (
            <div className="chat-box-card" style={{ fontSize: 12 }}>
              <div style={{ color: 'var(--color-text-secondary)', whiteSpace: 'pre-wrap', lineHeight: 1.55 }}>
                {memoryData?.long_term.memory_block ||
                  'Chưa có sở thích nào được ghi nhận. Hãy trao đổi về vị trí, kỹ năng hoặc khu vực bạn quan tâm.'}
              </div>
              {memoryData?.short_term.session_summary && (
                <div style={{ color: 'var(--color-text-muted)', fontSize: 11, paddingTop: 6, borderTop: '1px solid var(--color-border-subtle)' }}>
                  Tóm tắt phiên hiện tại: {memoryData.short_term.session_summary}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {drawerView === 'chat' && (
        <>
          <div className="chat-messages">
            {messages.map((m) =>
              m.role === 'user' ? (
                <div key={m.id} className="chat-msg-user-row">
                  <div className="chat-bubble-user">{m.content}</div>
                </div>
              ) : (
                <div key={m.id} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {m.isStreaming && !m.content && !m.response && m.streamStatus && (
                    <div className="chat-status-line" role="status" aria-live="polite">
                      <span className="chat-status-spinner" aria-hidden="true" />
                      <span>{m.streamStatus}</span>
                    </div>
                  )}
                  {m.content && (
                    <div className="chat-bubble-ai">{m.content.replace(/\*\*/g, '')}</div>
                  )}
                  {m.stoppedByUser && (
                    <div className="chat-stopped-note">Đã dừng tạo phản hồi</div>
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
                      resolvedState={m.hitlState ?? m.response.hitl_state ?? undefined}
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
                  {m.response?.job_picker && (
                    <JobPickerCard
                      data={m.response.job_picker}
                      disabled={isSending}
                      onSelectCommand={(cmdText) => {
                        void onSendQuery(cmdText);
                      }}
                    />
                  )}
                  {m.response?.log_id && !m.stoppedByUser && (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: -2 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        <button
                          type="button"
                          className={`btn btn-ghost btn-sm`}
                          disabled={feedbackBusyId === m.id}
                          aria-label="Hữu ích"
                          title="Phản hồi hữu ích"
                          style={{
                            height: 24,
                            padding: '0 7px',
                            fontSize: 11,
                            color:
                              m.feedbackRating === 'UP'
                                ? 'var(--color-emerald-text)'
                                : 'var(--color-text-muted)',
                            backgroundColor:
                              m.feedbackRating === 'UP' ? 'var(--color-emerald-bg)' : undefined,
                          }}
                          onClick={() => void handleSubmitFeedback(m.id, m.response!.log_id!, 'UP')}
                        >
                          <ThumbsUp size={12} />
                        </button>
                        <button
                          type="button"
                          className={`btn btn-ghost btn-sm`}
                          disabled={feedbackBusyId === m.id}
                          aria-label="Chưa hữu ích"
                          title="Phản hồi chưa hữu ích"
                          style={{
                            height: 24,
                            padding: '0 7px',
                            fontSize: 11,
                            color:
                              m.feedbackRating === 'DOWN'
                                ? 'var(--color-amber-text)'
                                : 'var(--color-text-muted)',
                            backgroundColor:
                              m.feedbackRating === 'DOWN' ? 'var(--color-amber-bg)' : undefined,
                          }}
                          onClick={() => void handleSubmitFeedback(m.id, m.response!.log_id!, 'DOWN')}
                        >
                          <ThumbsDown size={12} />
                        </button>
                        {m.feedbackRating && (
                          <span style={{ fontSize: 11, color: 'var(--color-text-muted)' }}>
                            {m.feedbackRating === 'UP'
                              ? 'Cảm ơn đánh giá của bạn'
                              : m.feedbackComment
                                ? 'Đã ghi nhận góp ý'
                                : 'Đã ghi nhận phản hồi'}
                          </span>
                        )}
                      </div>
                      {commentingMsgId === m.id && m.response.log_id && (
                        <form
                          style={{ display: 'flex', gap: 6, alignItems: 'center' }}
                          onSubmit={(e) => {
                            e.preventDefault();
                            void handleSubmitFeedback(m.id, m.response!.log_id!, 'DOWN', feedbackDraft);
                          }}
                        >
                          <input
                            type="text"
                            className="input"
                            style={{ height: 28, fontSize: 11.5, flex: 1 }}
                            placeholder="Góp ý ngắn để cải thiện Chatbot AI (tùy chọn)..."
                            maxLength={500}
                            value={feedbackDraft}
                            onChange={(e) => setFeedbackDraft(e.target.value)}
                          />
                          <button
                            type="submit"
                            className="btn btn-secondary btn-sm"
                            style={{ height: 28, fontSize: 11 }}
                            disabled={feedbackBusyId === m.id}
                          >
                            Gửi
                          </button>
                          <button
                            type="button"
                            className="btn btn-ghost btn-sm"
                            style={{ height: 28, padding: '0 6px' }}
                            aria-label="Đóng góp ý"
                            onClick={() => setCommentingMsgId(null)}
                          >
                            <X size={12} />
                          </button>
                        </form>
                      )}
                    </div>
                  )}
                </div>
              ),
            )}

            {isSending && !messages.some((m) => m.isStreaming) && (
              <div className="chat-status-line" role="status" aria-live="polite">
                <span className="chat-status-spinner" aria-hidden="true" />
                <span>Đang xử lý yêu cầu...</span>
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
                    onClick={() => {
                      setInput(item.fill);
                      inputRef.current?.focus();
                    }}
                  >
                    <span className="slash-cmd">{item.label}</span>
                    <span className="slash-desc">{item.desc}</span>
                  </button>
                ))}
              </div>
            )}

            <form onSubmit={handleSubmit} className="chat-input-row">
              <input
                ref={inputRef}
                className="input"
                type="text"
                placeholder="Nhập yêu cầu hoặc gõ / hoặc @ để tham chiếu..."
                value={input}
                onChange={(e) => setInput(e.target.value)}
                disabled={isSending}
              />
              {isSending && onStopStream ? (
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={onStopStream}
                  aria-label="Dừng tạo phản hồi"
                  title="Dừng tạo phản hồi"
                  style={{ padding: '0 14px' }}
                >
                  <Square size={13} />
                  Dừng
                </button>
              ) : (
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={isSending || !input.trim()}
                  style={{ padding: '0 14px' }}
                >
                  <Send size={14} />
                  Gửi
                </button>
              )}
            </form>
          </div>
        </>
      )}
        </>
      )}
    </aside>
  );
};
