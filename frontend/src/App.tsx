import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bookmark,
  FileText,
  LayoutDashboard,
  LogIn,
  LogOut,
  MessageSquare,
  Moon,
  Search,
  ShieldCheck,
  Sun,
  User,
  X,
} from 'lucide-react';
import {
  agentApi,
  analysisApi,
  authApi,
  cvApi,
  jobsApi,
  notificationsApi,
  profileApi,
  savedJobsApi,
} from './services/api';
import { ApiError, tokenStorage } from './services/apiClient';
import type {
  CandidateProfileResponse,
  CandidateProfileUpdate,
  ChatThreadSummary,
  CVDraftResponse,
  CVResponse,
  JobComparisonResponse,
  JobDetailResponse,
  JobItemResponse,
  JobPickerOption,
  NotificationResponse,
  SavedJobResponse,
  UserResponse,
} from './types/api';
import { AuthModal } from './components/auth/AuthModal';
import {
  ChatbotDrawer,
  type ChatbotDrawerView,
  type ChatMessageItem,
} from './components/assistant/ChatbotDrawer';
import { JobsView } from './components/jobs/JobsView';
import { JobDetailSlideOver } from './components/jobs/JobDetailSlideOver';
import { CVsView } from './components/cv/CVsView';
import { ProfileView } from './components/profile/ProfileView';
import { SavedJobsView } from './components/saved/SavedJobsView';
import { OverviewView } from './components/overview/OverviewView';
import { NotificationBell } from './components/notifications/NotificationBell';

type TabKey = 'overview' | 'jobs' | 'saved' | 'cvs' | 'profile';
type ThemeMode = 'light' | 'dark';

const TAB_LABELS: Record<TabKey, string> = {
  overview: 'Tổng quan',
  jobs: 'Tìm kiếm việc làm',
  saved: 'Việc làm đã lưu & So sánh',
  cvs: 'Quản lý CV & Bản thảo ATS',
  profile: 'Hồ sơ năng lực',
};

interface ToastMessage {
  id: string;
  text: string;
  accent?: boolean;
}

const THEME_KEY = 'jobagent_theme';
const THREAD_KEY = 'jobagent_thread_id';
const GUEST_CHAT_KEY = 'jobagent_guest_chat';

function getOrCreateThreadId(): string {
  const existing = localStorage.getItem(THREAD_KEY);
  if (existing) return existing;
  const fresh = crypto.randomUUID();
  localStorage.setItem(THREAD_KEY, fresh);
  return fresh;
}

const WELCOME_MSG: ChatMessageItem = {
  id: 'welcome',
  role: 'assistant',
  content:
    'Xin chào! Tôi là Chatbot AI của JobAgent.\n• Tìm việc ngay trong chat bằng /search <từ khóa> hoặc /websearch <từ khóa> — kết quả sẽ hiển thị từ #1 đến #5 ở thanh Ngữ cảnh tham chiếu.\n• Gõ lệnh kèm số thứ tự hoặc tên công ty: /match 1, /gap FPT, /compare 1, 2 (hoặc gõ @ để chọn nhanh). Khi chưa có kết quả tìm kiếm, tôi sẽ tự gợi ý việc làm đã lưu gần nhất hoặc ngẫu nhiên.\n• Riêng lệnh /cv luôn tạo bản thảo CV chuẩn từ hồ sơ cá nhân của bạn.',
};

export function App() {
  const navigate = useNavigate();
  const [tab, setTab] = useState<TabKey>('overview');
  const [theme, setTheme] = useState<ThemeMode>(() => {
    const saved = localStorage.getItem(THEME_KEY);
    return saved === 'dark' ? 'dark' : 'light';
  });

  // Auth & Account
  const [user, setUser] = useState<UserResponse | null>(null);
  const [authOpen, setAuthOpen] = useState(false);

  // Jobs state
  const [jobs, setJobs] = useState<JobItemResponse[]>([]);
  const [jobsTotal, setJobsTotal] = useState(0);
  const [jobsPage, setJobsPage] = useState(1);
  const [jobsTotalPages, setJobsTotalPages] = useState(1);
  const [loadingJobs, setLoadingJobs] = useState(false);

  // Job detail slide-over
  const [detailJob, setDetailJob] = useState<JobDetailResponse | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Saved Jobs & Comparison
  const [savedJobs, setSavedJobs] = useState<SavedJobResponse[]>([]);
  const [loadingSaved, setLoadingSaved] = useState(false);
  const [comparison, setComparison] = useState<JobComparisonResponse | null>(null);
  const [comparing, setComparing] = useState(false);

  // CVs & ATS Draft
  const [cvs, setCvs] = useState<CVResponse[]>([]);
  const [loadingCvs, setLoadingCvs] = useState(false);
  const [cvDraft, setCvDraft] = useState<CVDraftResponse | null>(null);
  const [generatingDraft, setGeneratingDraft] = useState(false);

  // Profile
  const [profile, setProfile] = useState<CandidateProfileResponse | null>(null);
  const [loadingProfile, setLoadingProfile] = useState(false);

  // Notifications
  const [notifications, setNotifications] = useState<NotificationResponse[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  // Chatbot AI Drawer
  const [chatOpen, setChatOpen] = useState(true);
  const [drawerView, setDrawerView] = useState<ChatbotDrawerView>('chat');
  const [threadId, setThreadId] = useState<string>(() => getOrCreateThreadId());
  const [messages, setMessages] = useState<ChatMessageItem[]>([WELCOME_MSG]);
  const [isSendingChat, setIsSendingChat] = useState(false);
  const chatAbortRef = useRef<AbortController | null>(null);
  const streamingMsgIdRef = useRef<string | null>(null);
  const [activeJob, setActiveJob] = useState<{ job: JobItemResponse; index: number } | null>(null);
  const [chatContextJobs, setChatContextJobs] = useState<JobPickerOption[]>([]);
  const [chatContextSource, setChatContextSource] = useState<'user' | 'cv' | 'saved' | 'random' | null>(null);
  const [threads, setThreads] = useState<ChatThreadSummary[]>([]);
  const [loadingThreads, setLoadingThreads] = useState(false);

  // Toasts
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const pushToast = useCallback((text: string, accent = true) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setToasts((prev) => [...prev, { id, text, accent }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3600);
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  const fetchJobs = useCallback(
    async (params?: {
      query?: string;
      location?: string;
      skills?: string[];
      remote?: boolean | null;
      minSalary?: number | null;
      maxSalary?: number | null;
      salaryCurrency?: 'VND' | 'USD' | null;
      useProfile?: boolean;
      searchMode?: 'db' | 'web' | 'hybrid';
      page?: number;
    }) => {
      setLoadingJobs(true);
      try {
        const hasSalaryFilter =
          (params?.minSalary !== undefined && params?.minSalary !== null) ||
          (params?.maxSalary !== undefined && params?.maxSalary !== null);
        const res = await jobsApi.search({
          query: params?.query || undefined,
          location: params?.location || undefined,
          skills: params?.skills && params.skills.length > 0 ? params.skills : undefined,
          remote: params?.remote ?? undefined,
          min_salary: params?.minSalary ?? undefined,
          max_salary: params?.maxSalary ?? undefined,
          salary_currency: hasSalaryFilter ? params?.salaryCurrency || 'VND' : undefined,
          use_candidate_profile: Boolean(params?.useProfile),
          search_mode: params?.searchMode || 'db',
          page: params?.page || 1,
          page_size: 10,
        });
        setJobs(res.items);
        setJobsTotal(res.total_items);
        setJobsPage(res.page);
        setJobsTotalPages(res.total_pages);
      } catch (err) {
        pushToast(err instanceof ApiError ? err.detail : 'Không thể tải danh sách việc làm.');
      } finally {
        setLoadingJobs(false);
      }
    },
    [pushToast],
  );

  const loadUserWorkspace = useCallback(async () => {
    setLoadingSaved(true);
    setLoadingCvs(true);
    setLoadingProfile(true);
    try {
      const [savedRes, cvsRes, profRes, notifRes] = await Promise.all([
        savedJobsApi.list(1, 50),
        cvApi.list(),
        profileApi.get(),
        notificationsApi.list(1, 20, false),
      ]);
      setSavedJobs(savedRes.items);
      setCvs(cvsRes);
      setProfile(profRes);
      setNotifications(notifRes.items);
      setUnreadCount(notifRes.unread_count);
    } catch {
      // ignore partial failures during initial hydration
    } finally {
      setLoadingSaved(false);
      setLoadingCvs(false);
      setLoadingProfile(false);
    }
  }, []);

  const hydrateThread = useCallback(async (targetThreadId: string) => {
    try {
      const detail = await agentApi.getThreadDetail(targetThreadId);
      const restored: ChatMessageItem[] = [
        WELCOME_MSG,
        ...detail.messages.map((m) => ({
          id: m.id,
          role: m.role,
          content: m.content,
          response: m.payload || undefined,
          hitlState: m.payload?.hitl_state ?? undefined,
        })),
      ];
      setMessages(restored);
      setChatContextJobs(detail.search_context_jobs || []);
      setChatContextSource(detail.search_context_source ?? null);
    } catch {
      // Brand-new thread without saved messages yet
      setMessages([WELCOME_MSG]);
      setChatContextJobs([]);
      setChatContextSource(null);
    }
  }, []);

  const loadUserThreads = useCallback(async (): Promise<ChatThreadSummary[]> => {
    setLoadingThreads(true);
    try {
      const res = await agentApi.listThreads();
      const list = res.threads || [];
      setThreads(list);
      return list;
    } catch {
      setThreads([]);
      return [];
    } finally {
      setLoadingThreads(false);
    }
  }, []);

  const handleRefreshThreads = useCallback(() => {
    if (user) {
      void loadUserThreads();
    }
  }, [user, loadUserThreads]);

  useEffect(() => {
    const initialThreadId = getOrCreateThreadId();
    void fetchJobs({ page: 1 });
    if (tokenStorage.getAccess()) {
      authApi
        .me()
        .then((u) => {
          setUser(u);
          void loadUserWorkspace();
          void loadUserThreads().then((list) => {
            if (list.some((t) => t.thread_id === initialThreadId)) {
              void hydrateThread(initialThreadId);
            }
          });
        })
        .catch(() => {
          tokenStorage.clear();
          setUser(null);
        });
    } else {
      try {
        const raw = sessionStorage.getItem(GUEST_CHAT_KEY);
        if (raw) {
          const parsed = JSON.parse(raw) as {
            threadId?: string;
            messages?: ChatMessageItem[];
            chatContextJobs?: JobPickerOption[];
            chatContextSource?: 'user' | 'cv' | 'saved' | 'random' | null;
          };
          if (parsed.threadId === initialThreadId && Array.isArray(parsed.messages) && parsed.messages.length > 0) {
            setMessages(parsed.messages);
            setChatContextJobs(parsed.chatContextJobs || []);
            setChatContextSource(parsed.chatContextSource ?? null);
          }
        }
      } catch {
        // ignore invalid guest snapshot
      }
    }
  }, [fetchJobs, loadUserWorkspace, loadUserThreads, hydrateThread]);

  useEffect(() => {
    if (user) return;
    try {
      sessionStorage.setItem(
        GUEST_CHAT_KEY,
        JSON.stringify({ threadId, messages, chatContextJobs, chatContextSource }),
      );
    } catch {
      // ignore storage quota errors
    }
  }, [user, threadId, messages, chatContextJobs, chatContextSource]);

  const handleAuthenticated = async (u: UserResponse) => {
    setUser(u);
    sessionStorage.removeItem(GUEST_CHAT_KEY);
    const fresh = crypto.randomUUID();
    localStorage.setItem(THREAD_KEY, fresh);
    setThreadId(fresh);
    setMessages([WELCOME_MSG]);
    setChatContextJobs([]);
    setChatContextSource(null);
    pushToast(`Chào mừng ${u.full_name || u.email} quay trở lại.`);
    await Promise.all([loadUserWorkspace(), loadUserThreads(), fetchJobs({ page: jobsPage })]);
  };

  const handleLogout = () => {
    authApi.logout();
    sessionStorage.removeItem(GUEST_CHAT_KEY);
    const fresh = crypto.randomUUID();
    localStorage.setItem(THREAD_KEY, fresh);
    setUser(null);
    setThreadId(fresh);
    setMessages([WELCOME_MSG]);
    setChatContextJobs([]);
    setChatContextSource(null);
    setThreads([]);
    setActiveJob(null);
    setSavedJobs([]);
    setCvs([]);
    setProfile(null);
    setNotifications([]);
    setUnreadCount(0);
    setComparison(null);
    setCvDraft(null);
    pushToast('Đã đăng xuất tài khoản.');
    void fetchJobs({ page: 1 });
  };

  const handleOpenDetail = async (jobId: string) => {
    setLoadingDetail(true);
    setDetailJob(null);
    try {
      const detail = await jobsApi.detail(jobId);
      setDetailJob(detail);
    } catch (err) {
      pushToast(err instanceof ApiError ? err.detail : 'Không thể tải chi tiết công việc.');
    } finally {
      setLoadingDetail(false);
    }
  };

  const handleToggleSave = async (jobId: string, currentlySaved: boolean) => {
    if (!user) {
      setAuthOpen(true);
      return;
    }
    try {
      if (currentlySaved) {
        await savedJobsApi.unsave(jobId);
        pushToast('Đã bỏ lưu công việc khỏi danh sách.');
      } else {
        await savedJobsApi.save(jobId);
        pushToast('Đã lưu công việc vào danh sách theo dõi.');
      }
      setJobs((prev) =>
        prev.map((j) => (j.id === jobId ? { ...j, is_saved: !currentlySaved } : j)),
      );
      setDetailJob((prev) =>
        prev && prev.id === jobId ? { ...prev, is_saved: !currentlySaved } : prev,
      );
      const savedRes = await savedJobsApi.list(1, 50);
      setSavedJobs(savedRes.items);
    } catch (err) {
      pushToast(err instanceof ApiError ? err.detail : 'Thao tác lưu việc làm thất bại.');
    }
  };

  const handleCopyText = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      pushToast('Đã sao chép nội dung vào khay nhớ tạm.');
    } catch {
      pushToast('Không thể sao chép tự động trên trình duyệt này.', false);
    }
  };

  const handleDownloadMarkdown = (title: string, content: string) => {
    const safeName = title.toLowerCase().replace(/[^a-z0-9]+/gi, '_').slice(0, 48) || 'cv_draft';
    const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${safeName}.md`;
    a.click();
    URL.revokeObjectURL(url);
    pushToast(`Đã tải xuống ${safeName}.md.`);
  };

  const handleQuickAction = async (
    action: 'match' | 'gap' | 'cv',
    job: JobItemResponse | JobDetailResponse,
    index: number,
  ) => {
    if (!user) {
      setAuthOpen(true);
      pushToast('Vui lòng đăng nhập để phân tích dựa trên hồ sơ năng lực của bạn.');
      return;
    }

    const asJobItem: JobItemResponse = {
      id: job.id,
      title: job.title,
      company: job.company,
      location: job.location,
      employment_type: job.employment_type,
      is_remote: job.is_remote,
      required_skills: job.required_skills,
      preferred_skills: job.preferred_skills,
      source: job.source,
      url: job.url,
      published_at: job.published_at,
      expires_at: job.expires_at,
      is_saved: job.is_saved,
    };

    setActiveJob({ job: asJobItem, index });
    setChatOpen(true);
    setDrawerView('chat');
    setIsSendingChat(true);

    const userPrompt =
      action === 'match'
        ? `Đánh giá độ phù hợp cho #${index} ${job.title} (${job.company})`
        : action === 'gap'
          ? `Phân tích khoảng cách kỹ năng cho #${index} ${job.title} (${job.company})`
          : `Tạo bản thảo CV chuẩn ATS cho #${index} ${job.title} (${job.company})`;

    setMessages((prev) => [
      ...prev,
      { id: `u-${Date.now()}`, role: 'user', content: userPrompt },
    ]);

    try {
      if (action === 'match') {
        const res = await analysisApi.match(job.id);
        setMessages((prev) => [
          ...prev,
          {
            id: `ai-${Date.now()}`,
            role: 'assistant',
            content: `Kết quả đánh giá mức độ phù hợp cho vị trí ${job.title} tại ${job.company}:`,
            response: { final_answer: '', fit_analysis: res },
          },
        ]);
      } else if (action === 'gap') {
        const res = await analysisApi.skillGap(job.id);
        setMessages((prev) => [
          ...prev,
          {
            id: `ai-${Date.now()}`,
            role: 'assistant',
            content: `Phân tích khoảng cách kỹ năng cho vị trí ${job.title} tại ${job.company}:`,
            response: { final_answer: '', skill_gap_analysis: res },
          },
        ]);
      } else {
        const res = await analysisApi.generateCv({ target_job_id: job.id, language: 'vi' });
        setCvDraft(res);
        setMessages((prev) => [
          ...prev,
          {
            id: `ai-${Date.now()}`,
            role: 'assistant',
            content: `Đã tạo bản thảo CV chuẩn ATS cho vị trí ${job.title} tại ${job.company}:`,
            response: { final_answer: '', cv_draft: res },
          },
        ]);
      }
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : 'Không thể thực hiện phân tích lúc này.';
      setMessages((prev) => [
        ...prev,
        { id: `err-${Date.now()}`, role: 'assistant', content: msg },
      ]);
    } finally {
      setIsSendingChat(false);
    }
  };

  const handleStopChat = useCallback(() => {
    chatAbortRef.current?.abort();
    chatAbortRef.current = null;
    const targetId = streamingMsgIdRef.current;
    streamingMsgIdRef.current = null;

    if (targetId) {
      setMessages((prev) =>
        prev.flatMap((m) => {
          if (m.id !== targetId) return [m];
          if (m.content.trim().length > 0) {
            return [
              {
                ...m,
                isStreaming: false,
                streamStatus: null,
                stoppedByUser: true,
              },
            ];
          }
          // Hidden if stopped before any text token arrived
          return [];
        }),
      );
    }
    setIsSendingChat(false);
  }, []);

  const handleSendChat = async (query: string) => {
    if (!user) {
      setAuthOpen(true);
      return;
    }

    if (chatAbortRef.current) {
      chatAbortRef.current.abort();
    }
    const controller = new AbortController();
    chatAbortRef.current = controller;

    const nowTs = Date.now();
    const userMsgId = `u-${nowTs}`;
    const assistantMsgId = `ai-${nowTs}-${Math.random().toString(36).slice(2, 6)}`;
    streamingMsgIdRef.current = assistantMsgId;

    setMessages((prev) => [
      ...prev,
      { id: userMsgId, role: 'user', content: query },
      {
        id: assistantMsgId,
        role: 'assistant',
        content: '',
        isStreaming: true,
        streamStatus: 'Đang xử lý yêu cầu...',
      },
    ]);
    setIsSendingChat(true);

    let finalized = false;

    try {
      await agentApi.chatStream(
        query,
        threadId,
        {
          onStatus: (payload) => {
            if (controller.signal.aborted) return;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId && !m.content
                  ? { ...m, streamStatus: payload.message }
                  : m,
              ),
            );
          },
          onToken: (payload) => {
            if (controller.signal.aborted || !payload.content) return;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      content: m.content + payload.content,
                      streamStatus: null,
                    }
                  : m,
              ),
            );
          },
          onFinalResult: (res) => {
            if (controller.signal.aborted) return;
            finalized = true;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      content: res.final_answer,
                      response: res,
                      isStreaming: false,
                      streamStatus: null,
                    }
                  : m,
              ),
            );
            if (res.cv_draft) setCvDraft(res.cv_draft);
            if (res.job_comparison) setComparison(res.job_comparison);
            if (res.search_context_jobs !== undefined && res.search_context_jobs !== null) {
              setChatContextJobs(res.search_context_jobs);
              setChatContextSource(res.search_context_source ?? null);
            } else if (/^\/(clear|reset)(\s+all)?$/i.test(query.trim())) {
              setChatContextJobs([]);
              setChatContextSource(null);
            }
            if (user) {
              void loadUserThreads();
            }
          },
          onError: (payload) => {
            if (controller.signal.aborted) return;
            finalized = true;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? {
                      ...m,
                      content: payload.message || 'Không thể xử lý yêu cầu lúc này.',
                      isStreaming: false,
                      streamStatus: null,
                    }
                  : m,
              ),
            );
          },
          onDone: () => {
            if (controller.signal.aborted) return;
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? { ...m, isStreaming: false, streamStatus: null }
                  : m,
              ),
            );
          },
        },
        controller.signal,
      );

      if (!finalized && !controller.signal.aborted) {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId
              ? { ...m, isStreaming: false, streamStatus: null }
              : m,
          ),
        );
      }
    } catch (err) {
      const isAbort =
        controller.signal.aborted ||
        (err instanceof DOMException && err.name === 'AbortError') ||
        (err instanceof Error && err.name === 'AbortError');
      if (isAbort) {
        return;
      }
      const msg = err instanceof ApiError ? err.detail : 'Không thể gửi tin nhắn tới Chatbot AI.';
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantMsgId
            ? {
                ...m,
                content: msg,
                isStreaming: false,
                streamStatus: null,
              }
            : m,
        ),
      );
    } finally {
      if (chatAbortRef.current === controller) {
        chatAbortRef.current = null;
      }
      if (streamingMsgIdRef.current === assistantMsgId) {
        streamingMsgIdRef.current = null;
      }
      setIsSendingChat(false);
    }
  };

  const handleResetThread = async () => {
    const fresh = crypto.randomUUID();
    localStorage.setItem(THREAD_KEY, fresh);
    setThreadId(fresh);
    setMessages([WELCOME_MSG]);
    setActiveJob(null);
    setChatContextJobs([]);
    setChatContextSource(null);
    sessionStorage.removeItem(GUEST_CHAT_KEY);
    pushToast('Đã bắt đầu phiên hội thoại mới.');
  };

  const handleSelectThread = async (targetThreadId: string) => {
    localStorage.setItem(THREAD_KEY, targetThreadId);
    setThreadId(targetThreadId);
    setActiveJob(null);
    await hydrateThread(targetThreadId);
  };

  const handleDeleteThread = async (targetThreadId: string) => {
    try {
      await agentApi.deleteThread(targetThreadId);
      setThreads((prev) => prev.filter((t) => t.thread_id !== targetThreadId));
      if (targetThreadId === threadId) {
        await handleResetThread();
      } else {
        pushToast('Đã xóa đoạn hội thoại.');
      }
    } catch (err) {
      pushToast(err instanceof ApiError ? err.detail : 'Không thể xóa đoạn hội thoại.', false);
    }
  };

  // CV & Profile Handlers
  const handleUploadCv = async (file: File, updateProfileFlag: boolean) => {
    try {
      const res = await cvApi.upload(file, updateProfileFlag);
      pushToast(
        updateProfileFlag
          ? `Đã tải lên ${res.file_name} và đồng bộ hồ sơ năng lực.`
          : `Đã lưu tệp ${res.file_name} (Hồ sơ năng lực giữ nguyên).`,
      );
      await loadUserWorkspace();
    } catch (err) {
      pushToast(err instanceof ApiError ? err.detail : 'Tải lên CV thất bại.');
    }
  };

  const handleDeleteCv = async (cvId: string) => {
    try {
      await cvApi.remove(cvId);
      setCvs((prev) => prev.filter((c) => c.id !== cvId));
      pushToast('Đã xóa tệp CV. Hồ sơ năng lực cá nhân của bạn vẫn được giữ nguyên.');
    } catch (err) {
      pushToast(err instanceof ApiError ? err.detail : 'Không thể xóa tệp CV.');
    }
  };

  const handleExtractToProfile = async (cvId: string) => {
    try {
      const updated = await cvApi.extractToProfile(cvId);
      setProfile(updated);
      pushToast('Đã trích xuất và chuẩn hóa dữ liệu CV sang hồ sơ năng lực.');
      const notifRes = await notificationsApi.list(1, 20, false);
      setNotifications(notifRes.items);
      setUnreadCount(notifRes.unread_count);
    } catch (err) {
      pushToast(err instanceof ApiError ? err.detail : 'Không thể trích xuất CV sang hồ sơ.');
    }
  };

  const handleGenerateDraft = async (params: {
    targetJobId: string | null;
    naturalLanguageInput: string;
    language: 'vi' | 'en';
  }) => {
    setGeneratingDraft(true);
    try {
      const res = await analysisApi.generateCv({
        target_job_id: params.targetJobId,
        natural_language_input: params.naturalLanguageInput || null,
        language: params.language,
      });
      setCvDraft(res);
      pushToast('Đã tạo bản thảo CV chuẩn ATS.');
    } catch (err) {
      pushToast(err instanceof ApiError ? err.detail : 'Không thể tạo bản thảo CV.');
    } finally {
      setGeneratingDraft(false);
    }
  };

  const handleSaveProfile = async (payload: CandidateProfileUpdate) => {
    try {
      const updated = await profileApi.update(payload);
      setProfile(updated);
      pushToast('Đã lưu và chuẩn hóa danh mục kỹ năng trong hồ sơ năng lực.');
    } catch (err) {
      pushToast(err instanceof ApiError ? err.detail : 'Không thể lưu hồ sơ năng lực.');
    }
  };

  const handleCompare = async (jobIds: string[]) => {
    setComparing(true);
    try {
      const res = await analysisApi.compare(jobIds);
      setComparison(res);
      pushToast(`Đã hoàn tất so sánh ${res.total_jobs} công việc.`);
    } catch (err) {
      pushToast(err instanceof ApiError ? err.detail : 'Không thể so sánh các công việc này.');
    } finally {
      setComparing(false);
    }
  };

  // Notifications handlers
  const handleMarkNotifRead = async (id: string) => {
    try {
      await notificationsApi.markRead(id);
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)),
      );
      setUnreadCount((c) => Math.max(0, c - 1));
    } catch {
      // ignore
    }
  };

  const handleMarkAllNotifRead = async () => {
    try {
      await notificationsApi.markAllRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
      pushToast('Đã đánh dấu tất cả thông báo là đã đọc.');
    } catch {
      // ignore
    }
  };

  const handleDeleteNotif = async (id: string) => {
    try {
      const target = notifications.find((n) => n.id === id);
      await notificationsApi.remove(id);
      setNotifications((prev) => prev.filter((n) => n.id !== id));
      if (target && !target.is_read) setUnreadCount((c) => Math.max(0, c - 1));
    } catch {
      // ignore
    }
  };

  const userInitials = (user?.full_name || user?.email || 'KH')
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join('');

  const availableJobsPool: JobItemResponse[] = [
    ...jobs,
    ...savedJobs
      .map((s) => s.job)
      .filter((sj) => !jobs.some((j) => j.id === sj.id)),
  ];

  return (
    <div className="app-shell">
      {/* Left Navigation Sidebar */}
      <aside className="sidebar">
        <div className="brand-header">
          <div className="brand-mark">JA</div>
          <div>
            <div className="brand-title">JobAgent</div>
            <div className="brand-subtitle">Trợ lý sự nghiệp</div>
          </div>
        </div>

        <nav className="sidebar-nav" aria-label="Điều hướng chính">
          <button
            type="button"
            className={`nav-item ${tab === 'overview' ? 'active' : ''}`}
            onClick={() => setTab('overview')}
          >
            <LayoutDashboard size={16} />
            <span>Tổng quan</span>
          </button>

          <button
            type="button"
            className={`nav-item ${tab === 'jobs' ? 'active' : ''}`}
            onClick={() => setTab('jobs')}
          >
            <Search size={16} />
            <span>Tìm kiếm việc làm</span>
          </button>

          <button
            type="button"
            className={`nav-item ${tab === 'saved' ? 'active' : ''}`}
            onClick={() => setTab('saved')}
          >
            <Bookmark size={16} />
            <span>Việc làm đã lưu</span>
            {savedJobs.length > 0 && <span className="nav-count">{savedJobs.length}</span>}
          </button>

          <button
            type="button"
            className={`nav-item ${tab === 'cvs' ? 'active' : ''}`}
            onClick={() => setTab('cvs')}
          >
            <FileText size={16} />
            <span>Quản lý CV</span>
            {cvs.length > 0 && <span className="nav-count">{cvs.length}</span>}
          </button>

          <button
            type="button"
            className={`nav-item ${tab === 'profile' ? 'active' : ''}`}
            onClick={() => setTab('profile')}
          >
            <User size={16} />
            <span>Hồ sơ năng lực</span>
          </button>

          {user?.role === 'ADMIN' && (
            <button
              type="button"
              className="nav-item"
              style={{ marginTop: 8, borderTop: '1px solid var(--color-border-subtle)', paddingTop: 10 }}
              onClick={() => navigate('/admin/dashboard')}
            >
              <ShieldCheck size={16} />
              <span>Khu vực quản trị</span>
            </button>
          )}
        </nav>

        <div className="sidebar-footer">
          <div className="theme-toggle-row" role="group" aria-label="Chọn giao diện sáng hoặc tối">
            <button
              type="button"
              className={`theme-btn ${theme === 'light' ? 'active' : ''}`}
              onClick={() => setTheme('light')}
            >
              <Sun size={13} />
              Sáng
            </button>
            <button
              type="button"
              className={`theme-btn ${theme === 'dark' ? 'active' : ''}`}
              onClick={() => setTheme('dark')}
            >
              <Moon size={13} />
              Tối
            </button>
          </div>

          {user ? (
            <div className="user-pill">
              <div className="user-avatar">{userInitials}</div>
              <div className="user-meta">
                <div className="user-name">{user.full_name || 'Ứng viên'}</div>
                <div className="user-email">{user.email}</div>
              </div>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                style={{ height: 28, padding: '0 6px' }}
                onClick={handleLogout}
                title="Đăng xuất"
                aria-label="Đăng xuất"
              >
                <LogOut size={14} />
              </button>
            </div>
          ) : (
            <button
              type="button"
              className="btn btn-primary"
              style={{ width: '100%' }}
              onClick={() => setAuthOpen(true)}
            >
              <LogIn size={14} />
              Đăng nhập / Đăng ký
            </button>
          )}
        </div>
      </aside>

      {/* Main Content + Global Top Utility Bar + Docked Chatbot AI Drawer */}
      <div className="workspace-body">
        <div className="main-column">
          <header className="workspace-header-bar">
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
              <span style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>Không gian làm việc</span>
              <span style={{ fontSize: 12, color: 'var(--color-border-strong)' }}>/</span>
              <strong style={{ fontSize: 13, color: 'var(--color-text-primary)' }}>
                {TAB_LABELS[tab]}
              </strong>
            </div>

            <div className="header-actions">
              <NotificationBell
                notifications={notifications}
                unreadCount={unreadCount}
                isAuthenticated={Boolean(user)}
                onMarkRead={(id) => void handleMarkNotifRead(id)}
                onMarkAllRead={() => void handleMarkAllNotifRead()}
                onDelete={(id) => void handleDeleteNotif(id)}
                onRequireAuth={() => setAuthOpen(true)}
              />
              <button
                type="button"
                className={`btn btn-sm ${chatOpen ? 'btn-secondary' : 'btn-primary'}`}
                onClick={() => setChatOpen((o) => !o)}
              >
                <MessageSquare size={14} />
                {chatOpen ? 'Ẩn Chatbot AI' : 'Mở Chatbot AI'}
              </button>
            </div>
          </header>

          <main className="main-viewport">
            {tab === 'overview' && (
              <OverviewView
                isAuthenticated={Boolean(user)}
                user={user}
                profile={profile}
                cvs={cvs}
                savedJobs={savedJobs}
                jobs={jobs}
                totalJobsCount={jobsTotal}
                onNavigateTab={(target) => setTab(target)}
                onQuickSearch={(p) => {
                  setTab('jobs');
                  void fetchJobs({ ...p, page: 1 });
                }}
                onOpenJobDetail={(id) => void handleOpenDetail(id)}
                onToggleSaveJob={(id, saved) => void handleToggleSave(id, saved)}
                onQuickAction={(action, job, ordinal) => void handleQuickAction(action, job, ordinal)}
                onRequireAuth={() => setAuthOpen(true)}
              />
            )}

            {tab === 'jobs' && (
              <JobsView
                jobs={jobs}
                totalItems={jobsTotal}
                page={jobsPage}
                totalPages={jobsTotalPages}
                loading={loadingJobs}
                isAuthenticated={Boolean(user)}
                activeJobId={activeJob?.job.id || null}
                onSearch={(p) => void fetchJobs(p)}
                onOpenDetail={(id) => void handleOpenDetail(id)}
                onToggleSave={(id, saved) => void handleToggleSave(id, saved)}
                onQuickAction={(action, job, ordinal) => void handleQuickAction(action, job, ordinal)}
                onRequireAuth={() => setAuthOpen(true)}
              />
            )}

            {tab === 'cvs' && (
              <CVsView
                isAuthenticated={Boolean(user)}
                cvs={cvs}
                loadingCvs={loadingCvs}
                availableJobs={availableJobsPool}
                cvDraft={cvDraft}
                generatingDraft={generatingDraft}
                onUploadCv={handleUploadCv}
                onDeleteCv={handleDeleteCv}
                onExtractToProfile={handleExtractToProfile}
                onGenerateDraft={handleGenerateDraft}
                onCopyText={(txt) => void handleCopyText(txt)}
                onDownloadMarkdown={handleDownloadMarkdown}
                onRequireAuth={() => setAuthOpen(true)}
              />
            )}

            {tab === 'profile' && (
              <ProfileView
                isAuthenticated={Boolean(user)}
                profile={profile}
                cvs={cvs}
                loading={loadingProfile}
                onSaveProfile={handleSaveProfile}
                onExtractFromLatestCv={handleExtractToProfile}
                onRequireAuth={() => setAuthOpen(true)}
              />
            )}

            {tab === 'saved' && (
              <SavedJobsView
                isAuthenticated={Boolean(user)}
                savedJobs={savedJobs}
                loading={loadingSaved}
                comparison={comparison}
                comparing={comparing}
                onUnsave={(id) => handleToggleSave(id, true)}
                onCompare={handleCompare}
                onQuickAction={(action, job, ordinal) => void handleQuickAction(action, job, ordinal)}
                onRequireAuth={() => setAuthOpen(true)}
              />
            )}
          </main>
        </div>

        <ChatbotDrawer
          isOpen={chatOpen}
          onClose={() => setChatOpen(false)}
          drawerView={drawerView}
          onChangeDrawerView={setDrawerView}
          isAuthenticated={Boolean(user)}
          threadId={threadId}
          messages={messages}
          setMessages={setMessages}
          activeJob={activeJob}
          onClearActiveJob={() => setActiveJob(null)}
          chatContextJobs={chatContextJobs}
          chatContextSource={chatContextSource}
          threads={threads}
          loadingThreads={loadingThreads}
          onSelectThread={(id) => handleSelectThread(id)}
          onDeleteThread={(id) => handleDeleteThread(id)}
          onRefreshThreads={handleRefreshThreads}
          onResetThread={() => void handleResetThread()}
          onSendQuery={handleSendChat}
          onStopStream={handleStopChat}
          onActionCompleted={() => {
            if (user) void loadUserWorkspace();
            void fetchJobs({ page: jobsPage });
          }}
          onOpenJobDetail={(id) => void handleOpenDetail(id)}
          onRequireAuth={() => setAuthOpen(true)}
          onCopyText={(txt) => void handleCopyText(txt)}
          onDownloadMarkdown={handleDownloadMarkdown}
          isSending={isSendingChat}
        />
      </div>

      {/* Modals & Slide-overs */}
      <AuthModal
        isOpen={authOpen}
        onClose={() => setAuthOpen(false)}
        onAuthenticated={(u) => void handleAuthenticated(u)}
      />

      <JobDetailSlideOver
        job={detailJob}
        loading={loadingDetail}
        onClose={() => setDetailJob(null)}
        onToggleSave={(id, saved) => void handleToggleSave(id, saved)}
        onRunAction={(action, job) => {
          const idx = jobs.findIndex((j) => j.id === job.id);
          void handleQuickAction(action, job, idx >= 0 ? idx + 1 : 1);
        }}
      />

      {/* Toasts */}
      {toasts.length > 0 && (
        <div className="toast-container" aria-live="polite">
          {toasts.map((t) => (
            <div key={t.id} className={`toast-item ${t.accent ? 'accent' : ''}`}>
              <span>{t.text}</span>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                style={{ height: 22, padding: '0 4px' }}
                onClick={() => setToasts((prev) => prev.filter((x) => x.id !== t.id))}
                aria-label="Đóng thông báo"
              >
                <X size={13} />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default App;
