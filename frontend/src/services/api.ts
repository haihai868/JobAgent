import { apiFetch, tokenStorage } from './apiClient';
import type {
  AdminDashboardOverviewResponse,
  AdminUserDetailResponse,
  AdminUserListResponse,
  AdminUserMutationResponse,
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

export const agentApi = {
  chat(query: string, threadId?: string | null): Promise<ChatResponse> {
    return apiFetch<ChatResponse>('/agent/chat', {
      method: 'POST',
      body: JSON.stringify({ query, thread_id: threadId || null }),
    });
  },

  resume(threadId: string, resumeValue: boolean): Promise<{ final_answer: string }> {
    return apiFetch<{ final_answer: string }>('/agent/resume', {
      method: 'POST',
      body: JSON.stringify({ thread_id: threadId, resume_value: resumeValue }),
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
};
