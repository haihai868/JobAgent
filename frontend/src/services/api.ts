import { ApiError, apiFetch, apiRawFetch, tokenStorage } from './apiClient';
import type {
  AdminAILogListResponse,
  AdminAIMetricsResponse,
  AdminCVBatchRetryResponse,
  AdminCVListResponse,
  AdminCVRetryResponse,
  AdminDashboardOverviewResponse,
  AdminJobBulkImportResponse,
  AdminJobDeleteResponse,
  AdminJobDuplicateGroupsResponse,
  AdminJobExpireOverdueResponse,
  AdminJobItem,
  AdminJobListResponse,
  AdminJobMergeResponse,
  AdminJobStatus,
  AdminJobUpsertPayload,
  AdminMutableJobStatus,
  AdminUserDetailResponse,
  AdminUserListResponse,
  AdminUserMutationResponse,
  AgentFeedbackResponse,
  AgentMemoryResponse,
  CandidateProfileResponse,
  CandidateProfileUpdate,
  ChatResponse,
  ChatThreadDetail,
  ChatThreadSummary,
  CVDraftResponse,
  CVResponse,
  CVUploadResponse,
  JobComparisonResponse,
  JobDetailResponse,
  JobSearchRequest,
  JobSearchResponse,
  MatchAnalysisResponse,
  NotificationListResponse,
  SavedJobListResponse,
  SkillGapAnalysisResponse,
  TokenResponse,
  UserResponse,
} from '../types/api';

export const authApi = {
  async login(email: string, password: string): Promise<UserResponse> {
    const tokens = await apiFetch<TokenResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
      skipAuthRetry: true,
    });
    tokenStorage.setTokens(tokens);
    return authApi.me();
  },

  async register(email: string, password: string, full_name?: string): Promise<UserResponse> {
    await apiFetch<UserResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password, full_name: full_name || null }),
      skipAuthRetry: true,
    });
    return authApi.login(email, password);
  },

  me(): Promise<UserResponse> {
    return apiFetch<UserResponse>('/auth/me');
  },

  logout(): void {
    tokenStorage.clear();
  },
};

export const cvApi = {
  list(): Promise<CVResponse[]> {
    return apiFetch<CVResponse[]>('/cvs');
  },

  upload(file: File, updateProfile: boolean): Promise<CVUploadResponse> {
    const form = new FormData();
    form.append('file', file);
    form.append('update_profile', String(updateProfile));
    return apiFetch<CVUploadResponse>('/cvs', {
      method: 'POST',
      body: form,
    });
  },

  remove(cvId: string): Promise<{ message: string }> {
    return apiFetch<{ message: string }>(`/cvs/${cvId}`, { method: 'DELETE' });
  },

  extractToProfile(cvId: string): Promise<CandidateProfileResponse> {
    return apiFetch<CandidateProfileResponse>(`/cvs/${cvId}/extract-to-profile`, {
      method: 'POST',
    });
  },
};

export const profileApi = {
  get(): Promise<CandidateProfileResponse> {
    return apiFetch<CandidateProfileResponse>('/candidate-profile');
  },

  update(payload: CandidateProfileUpdate): Promise<CandidateProfileResponse> {
    return apiFetch<CandidateProfileResponse>('/candidate-profile', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },
};

export const jobsApi = {
  search(payload: JobSearchRequest): Promise<JobSearchResponse> {
    return apiFetch<JobSearchResponse>('/jobs/search', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  detail(jobId: string): Promise<JobDetailResponse> {
    return apiFetch<JobDetailResponse>(`/jobs/${jobId}`);
  },
};

export const savedJobsApi = {
  list(page = 1, pageSize = 50): Promise<SavedJobListResponse> {
    return apiFetch<SavedJobListResponse>(`/saved-jobs?page=${page}&page_size=${pageSize}`);
  },

  save(jobId: string): Promise<{ id: string; job_id: string; message: string }> {
    return apiFetch(`/saved-jobs/${jobId}`, { method: 'POST' });
  },

  unsave(jobId: string): Promise<{ message: string }> {
    return apiFetch(`/saved-jobs/${jobId}`, { method: 'DELETE' });
  },
};

export const notificationsApi = {
  list(page = 1, pageSize = 20, unreadOnly = false): Promise<NotificationListResponse> {
    return apiFetch<NotificationListResponse>(
      `/notifications?page=${page}&page_size=${pageSize}&unread_only=${unreadOnly}`,
    );
  },

  unreadCount(): Promise<{ unread_count: number }> {
    return apiFetch<{ unread_count: number }>('/notifications/unread-count');
  },

  markRead(id: string): Promise<{ id: string; is_read: boolean }> {
    return apiFetch(`/notifications/${id}/read`, { method: 'PATCH' });
  },

  markAllRead(): Promise<{ updated_count: number; message: string }> {
    return apiFetch('/notifications/read-all', { method: 'PATCH' });
  },

  remove(id: string): Promise<{ message: string }> {
    return apiFetch(`/notifications/${id}`, { method: 'DELETE' });
  },
};

export const analysisApi = {
  match(jobId: string): Promise<MatchAnalysisResponse> {
    return apiFetch<MatchAnalysisResponse>('/analysis/match', {
      method: 'POST',
      body: JSON.stringify({ job_id: jobId }),
    });
  },

  skillGap(jobId: string): Promise<SkillGapAnalysisResponse> {
    return apiFetch<SkillGapAnalysisResponse>('/analysis/skill-gap', {
      method: 'POST',
      body: JSON.stringify({ job_id: jobId }),
    });
  },

  compare(jobIds: string[]): Promise<JobComparisonResponse> {
    return apiFetch<JobComparisonResponse>('/analysis/compare', {
      method: 'POST',
      body: JSON.stringify({ job_ids: jobIds }),
    });
  },

  generateCv(params: {
    target_job_id?: string | null;
    natural_language_input?: string | null;
    language?: 'vi' | 'en';
  }): Promise<CVDraftResponse> {
    return apiFetch<CVDraftResponse>('/analysis/generate-cv', {
      method: 'POST',
      body: JSON.stringify({
        target_job_id: params.target_job_id || null,
        natural_language_input: params.natural_language_input || null,
        language: params.language || 'vi',
      }),
    });
  },
};

export interface StreamChatCallbacks {
  onStatus?: (payload: { stage: string; message: string }) => void;
  onToken?: (payload: { content: string }) => void;
  onFinalResult?: (payload: ChatResponse) => void;
  onError?: (payload: { code: string; message: string }) => void;
  onDone?: (payload: { status: string; log_id?: string | null; ttft_ms?: number | null }) => void;
}

export const agentApi = {
  chat(query: string, threadId?: string | null): Promise<ChatResponse> {
    return apiFetch<ChatResponse>('/agent/chat', {
      method: 'POST',
      body: JSON.stringify({ query, thread_id: threadId || null }),
    });
  },

  async chatStream(
    query: string,
    threadId: string | null | undefined,
    callbacks: StreamChatCallbacks,
    signal?: AbortSignal,
  ): Promise<void> {
    let receivedAnyEvent = false;
    let receivedTerminal = false;

    const dispatchFrame = (rawFrame: string) => {
      const normalized = rawFrame.replace(/\r\n/g, '\n').trim();
      if (!normalized) return;

      const lines = normalized.split('\n');
      let eventName = 'message';
      const dataLines: string[] = [];

      for (const line of lines) {
        if (!line || line.startsWith(':')) continue;
        if (line.startsWith('event:')) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith('data:')) {
          dataLines.push(line.slice(5).trimStart());
        }
      }

      if (dataLines.length === 0) return;
      const rawJson = dataLines.join('\n');
      let parsed: unknown;
      try {
        parsed = JSON.parse(rawJson);
      } catch {
        return;
      }

      receivedAnyEvent = true;
      if (eventName === 'status') {
        callbacks.onStatus?.(parsed as { stage: string; message: string });
      } else if (eventName === 'token') {
        callbacks.onToken?.(parsed as { content: string });
      } else if (eventName === 'final_result') {
        callbacks.onFinalResult?.(parsed as ChatResponse);
      } else if (eventName === 'error') {
        callbacks.onError?.(parsed as { code: string; message: string });
      } else if (eventName === 'done') {
        receivedTerminal = true;
        callbacks.onDone?.(
          parsed as { status: string; log_id?: string | null; ttft_ms?: number | null },
        );
      }
    };

    try {
      const res = await apiRawFetch('/agent/chat/stream', {
        method: 'POST',
        headers: { Accept: 'text/event-stream' },
        body: JSON.stringify({ query, thread_id: threadId || null }),
        signal,
      });

      const contentType = res.headers.get('content-type') || '';
      if (!res.body || !contentType.includes('text/event-stream')) {
        if (contentType.includes('application/json')) {
          const jsonRes = (await res.json()) as ChatResponse;
          receivedAnyEvent = true;
          receivedTerminal = true;
          callbacks.onFinalResult?.(jsonRes);
          callbacks.onDone?.({ status: 'SUCCESS', log_id: jsonRes.log_id ?? null });
          return;
        }
        throw new Error('SSE stream body unavailable');
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const frames = buffer.split(/\r?\n\r?\n/);
        buffer = frames.pop() ?? '';
        for (const frame of frames) {
          dispatchFrame(frame);
        }
      }

      buffer += decoder.decode();
      if (buffer.trim()) {
        for (const frame of buffer.split(/\r?\n\r?\n/)) {
          dispatchFrame(frame);
        }
      }

      if (!receivedTerminal && !signal?.aborted) {
        callbacks.onDone?.({ status: 'SUCCESS' });
      }
    } catch (err) {
      const isAbort =
        (err instanceof DOMException && err.name === 'AbortError') ||
        (err instanceof Error && err.name === 'AbortError') ||
        Boolean(signal?.aborted);
      if (isAbort) {
        throw err;
      }

      if (!receivedAnyEvent && !(err instanceof ApiError && err.status >= 400 && err.status < 500)) {
        const fallbackRes = await this.chat(query, threadId);
        callbacks.onFinalResult?.(fallbackRes);
        callbacks.onDone?.({ status: 'SUCCESS', log_id: fallbackRes.log_id ?? null });
        return;
      }

      throw err;
    }
  },

  resume(threadId: string, resumeValue: boolean): Promise<{ final_answer: string; log_id?: string | null }> {
    return apiFetch<{ final_answer: string; log_id?: string | null }>('/agent/resume', {
      method: 'POST',
      body: JSON.stringify({ thread_id: threadId, resume_value: resumeValue }),
    });
  },

  submitFeedback(payload: {
    log_id: string;
    rating: 'UP' | 'DOWN';
    comment?: string | null;
  }): Promise<AgentFeedbackResponse> {
    return apiFetch<AgentFeedbackResponse>('/agent/feedback', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getMemory(threadId?: string | null): Promise<AgentMemoryResponse> {
    const q = threadId ? `?thread_id=${encodeURIComponent(threadId)}` : '';
    return apiFetch<AgentMemoryResponse>(`/agent/memory${q}`);
  },

  updatePreferences(payload: {
    target_roles?: string[];
    preferred_skills?: string[];
    preferred_locations?: string[];
    workplace_type?: string;
    min_salary?: number;
  }): Promise<{ message: string }> {
    return apiFetch('/agent/memory/preferences', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  clearMemory(scope: 'long_term' | 'all' = 'long_term'): Promise<{ message: string }> {
    return apiFetch(`/agent/memory?scope=${scope}`, { method: 'DELETE' });
  },

  listThreads(): Promise<{ threads: ChatThreadSummary[] }> {
    return apiFetch<{ threads: ChatThreadSummary[] }>('/agent/threads');
  },

  getThreadDetail(threadId: string): Promise<ChatThreadDetail> {
    return apiFetch<ChatThreadDetail>(`/agent/threads/${encodeURIComponent(threadId)}`);
  },

  deleteThread(threadId: string): Promise<{ message: string; thread_id: string }> {
    return apiFetch<{ message: string; thread_id: string }>(
      `/agent/threads/${encodeURIComponent(threadId)}`,
      { method: 'DELETE' },
    );
  },
};

export const adminApi = {
  getDashboardOverview(days: 7 | 30 = 7): Promise<AdminDashboardOverviewResponse> {
    return apiFetch<AdminDashboardOverviewResponse>(`/admin/dashboard/overview?days=${days}`);
  },

  listUsers(params?: {
    page?: number;
    pageSize?: number;
    search?: string;
    role?: 'USER' | 'ADMIN' | '';
    isActive?: 'all' | 'active' | 'locked';
    sortBy?: 'created_at' | 'email' | 'role';
    sortOrder?: 'asc' | 'desc';
  }): Promise<AdminUserListResponse> {
    const sp = new URLSearchParams();
    sp.set('page', String(params?.page || 1));
    sp.set('page_size', String(params?.pageSize || 20));
    if (params?.search?.trim()) sp.set('search', params.search.trim());
    if (params?.role) sp.set('role', params.role);
    if (params?.isActive === 'active') sp.set('is_active', 'true');
    if (params?.isActive === 'locked') sp.set('is_active', 'false');
    if (params?.sortBy) sp.set('sort_by', params.sortBy);
    if (params?.sortOrder) sp.set('sort_order', params.sortOrder);
    return apiFetch<AdminUserListResponse>(`/admin/users?${sp.toString()}`);
  },

  getUserDetail(userId: string): Promise<AdminUserDetailResponse> {
    return apiFetch<AdminUserDetailResponse>(`/admin/users/${encodeURIComponent(userId)}`);
  },

  updateUserStatus(
    userId: string,
    payload: { is_active: boolean; reason?: string | null },
  ): Promise<AdminUserMutationResponse> {
    return apiFetch<AdminUserMutationResponse>(`/admin/users/${encodeURIComponent(userId)}/status`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  updateUserRole(
    userId: string,
    payload: { role: 'USER' | 'ADMIN'; reason?: string | null },
  ): Promise<AdminUserMutationResponse> {
    return apiFetch<AdminUserMutationResponse>(`/admin/users/${encodeURIComponent(userId)}/role`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  // --- IMP-37: Admin Jobs ---
  listJobs(params?: {
    page?: number;
    pageSize?: number;
    search?: string;
    status?: AdminJobStatus | '';
    source?: string;
    isRemote?: 'all' | 'remote' | 'onsite';
    salaryCurrency?: 'VND' | 'USD' | '';
    hasSalary?: 'all' | 'yes' | 'no';
    sortBy?: 'created_at' | 'title' | 'salary_max';
    sortOrder?: 'asc' | 'desc';
  }): Promise<AdminJobListResponse> {
    const sp = new URLSearchParams();
    sp.set('page', String(params?.page || 1));
    sp.set('page_size', String(params?.pageSize || 15));
    if (params?.search?.trim()) sp.set('search', params.search.trim());
    if (params?.status) sp.set('status', params.status);
    if (params?.source?.trim()) sp.set('source', params.source.trim());
    if (params?.isRemote === 'remote') sp.set('is_remote', 'true');
    if (params?.isRemote === 'onsite') sp.set('is_remote', 'false');
    if (params?.salaryCurrency) sp.set('salary_currency', params.salaryCurrency);
    if (params?.hasSalary === 'yes') sp.set('has_salary', 'true');
    if (params?.hasSalary === 'no') sp.set('has_salary', 'false');
    if (params?.sortBy) sp.set('sort_by', params.sortBy);
    if (params?.sortOrder) sp.set('sort_order', params.sortOrder);
    return apiFetch<AdminJobListResponse>(`/admin/jobs?${sp.toString()}`);
  },

  createJob(payload: AdminJobUpsertPayload): Promise<AdminJobItem> {
    return apiFetch<AdminJobItem>('/admin/jobs', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  updateJob(jobId: string, payload: AdminJobUpsertPayload): Promise<AdminJobItem> {
    return apiFetch<AdminJobItem>(`/admin/jobs/${encodeURIComponent(jobId)}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  updateJobStatus(
    jobId: string,
    payload: { status: AdminMutableJobStatus; reason?: string | null },
  ): Promise<AdminJobItem> {
    return apiFetch<AdminJobItem>(`/admin/jobs/${encodeURIComponent(jobId)}/status`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  deleteJob(jobId: string): Promise<AdminJobDeleteResponse> {
    return apiFetch<AdminJobDeleteResponse>(`/admin/jobs/${encodeURIComponent(jobId)}`, {
      method: 'DELETE',
    });
  },

  expireOverdueJobs(): Promise<AdminJobExpireOverdueResponse> {
    return apiFetch<AdminJobExpireOverdueResponse>('/admin/jobs/expire-overdue', {
      method: 'POST',
    });
  },

  bulkImportJobs(payload: {
    items?: Array<Record<string, unknown>>;
    csv_content?: string;
    on_duplicate: 'skip' | 'update';
  }): Promise<AdminJobBulkImportResponse> {
    return apiFetch<AdminJobBulkImportResponse>('/admin/jobs/bulk-import', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  listDuplicateJobs(): Promise<AdminJobDuplicateGroupsResponse> {
    return apiFetch<AdminJobDuplicateGroupsResponse>('/admin/jobs/duplicates');
  },

  mergeDuplicateJobs(payload: {
    primary_job_id: string;
    duplicate_job_ids: string[];
    reason?: string | null;
  }): Promise<AdminJobMergeResponse> {
    return apiFetch<AdminJobMergeResponse>('/admin/jobs/merge-duplicates', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  // --- IMP-38: Admin CVs ---
  listCvs(params?: {
    page?: number;
    pageSize?: number;
    search?: string;
    status?: string;
    fileType?: '' | 'pdf' | 'docx';
    errorCode?: string;
    sortBy?: 'created_at' | 'file_size' | 'processing_duration_ms' | 'retry_count';
    sortOrder?: 'asc' | 'desc';
  }): Promise<AdminCVListResponse> {
    const sp = new URLSearchParams();
    sp.set('page', String(params?.page || 1));
    sp.set('page_size', String(params?.pageSize || 15));
    if (params?.search?.trim()) sp.set('search', params.search.trim());
    if (params?.status) sp.set('status', params.status);
    if (params?.fileType) sp.set('file_type', params.fileType);
    if (params?.errorCode) sp.set('error_code', params.errorCode);
    if (params?.sortBy) sp.set('sort_by', params.sortBy);
    if (params?.sortOrder) sp.set('sort_order', params.sortOrder);
    return apiFetch<AdminCVListResponse>(`/admin/cvs?${sp.toString()}`);
  },

  retryCv(cvId: string, reason?: string | null): Promise<AdminCVRetryResponse> {
    return apiFetch<AdminCVRetryResponse>(`/admin/cvs/${encodeURIComponent(cvId)}/retry`, {
      method: 'POST',
      body: JSON.stringify({ reason: reason || null }),
    });
  },

  retryFailedCvs(payload?: {
    error_code?: string | null;
    limit?: number;
    reason?: string | null;
  }): Promise<AdminCVBatchRetryResponse> {
    return apiFetch<AdminCVBatchRetryResponse>('/admin/cvs/retry-failed', {
      method: 'POST',
      body: JSON.stringify({
        error_code: payload?.error_code || null,
        limit: payload?.limit || 50,
        reason: payload?.reason || null,
      }),
    });
  },

  // --- IMP-39: Admin AI Monitoring ---
  getAIMetrics(params?: { days?: 7 | 30; provider?: string }): Promise<AdminAIMetricsResponse> {
    const sp = new URLSearchParams();
    sp.set('days', String(params?.days || 7));
    if (params?.provider?.trim()) sp.set('provider', params.provider.trim());
    return apiFetch<AdminAIMetricsResponse>(`/admin/ai/metrics?${sp.toString()}`);
  },

  listAILogs(params?: {
    page?: number;
    pageSize?: number;
    days?: number;
    status?: string;
    routeType?: string;
    llmProvider?: string;
    errorType?: string;
    hitlDecision?: string;
    feedbackRating?: string;
    search?: string;
    sortBy?: 'created_at' | 'latency_ms' | 'total_tokens';
    sortOrder?: 'asc' | 'desc';
  }): Promise<AdminAILogListResponse> {
    const sp = new URLSearchParams();
    sp.set('page', String(params?.page || 1));
    sp.set('page_size', String(params?.pageSize || 15));
    if (params?.days) sp.set('days', String(params.days));
    if (params?.status) sp.set('status', params.status);
    if (params?.routeType) sp.set('route_type', params.routeType);
    if (params?.llmProvider) sp.set('llm_provider', params.llmProvider);
    if (params?.errorType) sp.set('error_type', params.errorType);
    if (params?.hitlDecision) sp.set('hitl_decision', params.hitlDecision);
    if (params?.feedbackRating) sp.set('feedback_rating', params.feedbackRating);
    if (params?.search?.trim()) sp.set('search', params.search.trim());
    if (params?.sortBy) sp.set('sort_by', params.sortBy);
    if (params?.sortOrder) sp.set('sort_order', params.sortOrder);
    return apiFetch<AdminAILogListResponse>(`/admin/ai/logs?${sp.toString()}`);
  },
};
