import { CV, CandidateProfile, Job, SavedJob, JobFilter, User, FitAnalysisData, SkillGapData, ComparisonData, CVDraftData, NotificationItem, NotificationListResponse } from '../types';
import { initialProfile, initialCVs, initialJobs, initialSavedJobs, initialUser } from './mockData';

const API_BASE = (import.meta.env?.VITE_API_URL as string) || 'http://localhost:8000/api/v1';

const STORAGE_KEYS = {
  USER: 'jobagent_user',
  TOKEN: 'jobagent_token',
  PROFILE: 'jobagent_profile',
  CVS: 'jobagent_cvs',
  SAVED_JOBS: 'jobagent_saved_jobs',
  NOTIFICATIONS: 'jobagent_notifications',
};

const initialNotifications: NotificationItem[] = [
  {
    id: 'notif_welcome',
    user_id: 'usr_me',
    title: 'Chào mừng bạn đến với JobAgent!',
    content: 'Hệ thống trợ lý nghề nghiệp thông minh đã sẵn sàng. Hãy bắt đầu bằng cách tải lên CV hoặc hoàn thiện hồ sơ ứng viên của bạn.',
    type: 'SYSTEM',
    is_read: false,
    link: '/profile',
    metadata: { source: 'onboarding' },
    created_at: new Date(Date.now() - 3600 * 1000).toISOString(),
    read_at: null,
  },
  {
    id: 'notif_job_alert',
    user_id: 'usr_me',
    title: 'Gợi ý việc làm mới phù hợp',
    content: "Phát hiện vị trí 'Junior Python/FastAPI Developer' tại SmartTech Vietnam phù hợp với hồ sơ kỹ năng của bạn.",
    type: 'JOB_ALERT',
    is_read: false,
    link: '/jobs',
    metadata: { target: 'job_recommendation' },
    created_at: new Date(Date.now() - 7200 * 1000).toISOString(),
    read_at: null,
  },
  {
    id: 'notif_ai_ready',
    user_id: 'usr_me',
    title: 'Trợ lý AI đã sẵn sàng',
    content: 'Bạn có thể sử dụng các lệnh nhanh như /match, /gap, /compare hoặc /cv để chuẩn bị phỏng vấn tốt nhất.',
    type: 'MATCH_READY',
    is_read: true,
    link: '/assistant',
    metadata: { feature: 'ai_assistant' },
    created_at: new Date(Date.now() - 86400 * 1000).toISOString(),
    read_at: new Date(Date.now() - 80000 * 1000).toISOString(),
  },
];


// Local storage helpers
function getStored<T>(key: string, defaultVal: T): T {
  try {
    const item = localStorage.getItem(key);
    return item ? JSON.parse(item) : defaultVal;
  } catch {
    return defaultVal;
  }
}

function setStored<T>(key: string, value: T): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch (err) {
    console.error(`Failed to save to localStorage [${key}]`, err);
  }
}

export function getToken(): string | null {
  const t = localStorage.getItem(STORAGE_KEYS.TOKEN);
  if (!t) return null;
  const trimmed = t.trim();
  if (trimmed.startsWith('"') && trimmed.endsWith('"')) {
    try {
      return JSON.parse(trimmed);
    } catch {
      return trimmed.slice(1, -1);
    }
  }
  return trimmed;
}

export function setToken(token: string): void {
  const clean = token.trim().replace(/^["']|["']$/g, '');
  localStorage.setItem(STORAGE_KEYS.TOKEN, clean);
}

export function removeToken(): void {
  localStorage.removeItem(STORAGE_KEYS.TOKEN);
}

function getAuthHeaders(): Record<string, string> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
}

export const apiService = {
  // Authentication
  getUser: async (): Promise<User | null> => {
    const token = getToken();
    if (!token) {
      // Clear legacy mock user if token is missing
      localStorage.removeItem(STORAGE_KEYS.USER);
      return null;
    }

    try {
      const res = await fetch(`${API_BASE}/auth/me`, {
        headers: getAuthHeaders(),
      });
      if (res.ok) {
        const data = await res.json();
        const user: User = {
          id: String(data.id),
          email: data.email,
          full_name: data.full_name || data.email.split('@')[0],
          is_active: data.is_active,
          created_at: data.created_at,
        };
        setStored(STORAGE_KEYS.USER, user);
        return user;
      } else if (res.status === 401) {
        // Token expired or invalid
        removeToken();
        localStorage.removeItem(STORAGE_KEYS.USER);
        return null;
      }
    } catch {
      // Backend offline fallback: return cached user if exists
    }

    return getStored<User | null>(STORAGE_KEYS.USER, null);
  },

  login: async (email: string, password: string): Promise<{ user: User; token: string }> => {
    try {
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email.trim(), password }),
      });

      if (res.ok) {
        const tokenData = await res.json();
        const token = tokenData.access_token;
        setToken(token);

        // Fetch user info from /auth/me
        let user: User;
        try {
          const meRes = await fetch(`${API_BASE}/auth/me`, {
            headers: getAuthHeaders(),
          });
          if (meRes.ok) {
            const meData = await meRes.json();
            user = {
              id: String(meData.id),
              email: meData.email,
              full_name: meData.full_name || email.split('@')[0],
              is_active: meData.is_active,
              created_at: meData.created_at,
            };
          } else {
            user = {
              id: 'usr_' + Date.now(),
              email,
              full_name: email.split('@')[0],
              is_active: true,
            };
          }
        } catch {
          user = {
            id: 'usr_' + Date.now(),
            email,
            full_name: email.split('@')[0],
            is_active: true,
          };
        }

        setStored(STORAGE_KEYS.USER, user);
        return { user, token };
      } else {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || 'Email hoặc mật khẩu không chính xác.');
      }
    } catch (err: any) {
      if (err.message && err.message !== 'Failed to fetch') {
        throw err;
      }
      // Offline fallback: simulate local login
      const user: User = {
        id: 'usr_' + Date.now(),
        email,
        full_name: email.split('@')[0],
        is_active: true,
      };
      const token = 'jwt_token_sample_' + Date.now();
      setStored(STORAGE_KEYS.USER, user);
      setToken(token);
      return { user, token };
    }
  },

  register: async (email: string, password: string, fullName: string): Promise<{ user: User; token: string }> => {
    try {
      const res = await fetch(`${API_BASE}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email,
          password,
          full_name: fullName,
        }),
      });

      if (res.ok) {
        // Automatically login with newly created credentials
        return await apiService.login(email, password);
      } else {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || 'Đăng ký không thành công. Vui lòng thử lại.');
      }
    } catch (err: any) {
      if (err.message && err.message !== 'Failed to fetch') {
        throw err;
      }
      // Offline fallback
      const user: User = {
        id: 'usr_' + Date.now(),
        email,
        full_name: fullName.trim() || email.split('@')[0],
        is_active: true,
      };
      const token = 'jwt_token_sample_' + Date.now();
      setStored(STORAGE_KEYS.USER, user);
      setToken(token);
      return { user, token };
    }
  },

  logout: async (): Promise<void> => {
    removeToken();
    localStorage.removeItem(STORAGE_KEYS.USER);
    localStorage.removeItem(STORAGE_KEYS.PROFILE);
    localStorage.removeItem(STORAGE_KEYS.CVS);
    localStorage.removeItem(STORAGE_KEYS.SAVED_JOBS);
  },

  // Candidate Profile
  getProfile: async (): Promise<CandidateProfile | null> => {
    const token = getToken();
    if (!token) {
      return null;
    }

    try {
      const res = await fetch(`${API_BASE}/candidate-profile`, {
        headers: getAuthHeaders(),
      });
      if (res.ok) {
        const data = await res.json();
        setStored(STORAGE_KEYS.PROFILE, data);
        return data;
      }
    } catch {
      // Fallback
    }
    return getStored<CandidateProfile | null>(STORAGE_KEYS.PROFILE, null);
  },

  updateProfile: async (updated: Partial<CandidateProfile>): Promise<CandidateProfile> => {
    const token = getToken();
    try {
      const res = await fetch(`${API_BASE}/candidate-profile`, {
        method: 'PUT',
        headers: getAuthHeaders(),
        body: JSON.stringify(updated),
      });
      if (res.ok) {
        const data = await res.json();
        setStored(STORAGE_KEYS.PROFILE, data);
        return data;
      } else {
        const errJson = await res.json().catch(() => ({}));
        console.error('Failed to update candidate profile:', res.status, errJson);
        throw new Error(errJson.detail || `Lỗi cập nhật hồ sơ (HTTP ${res.status})`);
      }
    } catch (err: any) {
      if (err.message && !err.message.includes('Failed to fetch')) {
        throw err;
      }
      // Offline fallback
      const current = getStored<CandidateProfile | null>(STORAGE_KEYS.PROFILE, null) || {
        user_id: 'usr_me',
        summary: '',
        target_roles: [],
        skills: [],
        educations: [],
        experiences: [],
        projects: [],
        certifications: [],
        languages: [],
      };
      const merged = { ...current, ...updated, updated_at: new Date().toISOString() };
      setStored(STORAGE_KEYS.PROFILE, merged);
      return merged;
    }
  },

  // CV Management
  getCVs: async (): Promise<CV[]> => {
    const token = getToken();
    if (!token) {
      return [];
    }

    try {
      const res = await fetch(`${API_BASE}/cvs`, {
        headers: getAuthHeaders(),
      });
      if (res.ok) {
        const data = await res.json();
        const mappedCVs: CV[] = (data || []).map((c: any) => ({
          id: String(c.id),
          user_id: String(c.user_id || ''),
          file_name: c.file_name,
          file_path: c.file_path || '',
          file_type: (c.file_type || (c.file_name?.endsWith('.docx') ? 'docx' : 'pdf')) as 'pdf' | 'docx',
          file_size: c.file_size || 0,
          status: c.status || 'COMPLETED',
          created_at: c.created_at || new Date().toISOString(),
          updated_at: c.updated_at || new Date().toISOString(),
        }));
        setStored(STORAGE_KEYS.CVS, mappedCVs);
        return mappedCVs;
      }
    } catch {
      // Fallback
    }
    return getStored<CV[]>(STORAGE_KEYS.CVS, []);
  },

  uploadCV: async (file: File, syncToProfile: boolean): Promise<{ cv: CV; profileUpdated: boolean }> => {
    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('update_profile', String(syncToProfile));

      const token = getToken();
      const res = await fetch(`${API_BASE}/cvs`, {
        method: 'POST',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: formData,
      });

      if (res.ok) {
        const data = await res.json();
        const refreshedCVs = await apiService.getCVs();
        let profileUpdated = false;
        if (syncToProfile) {
          await apiService.getProfile();
          profileUpdated = true;
        }
        const createdCV = refreshedCVs.find(c => c.id === String(data.id)) || {
          id: String(data.id),
          user_id: '',
          file_name: data.file_name || file.name,
          file_path: '/storage/cvs/' + file.name,
          file_type: (file.name.endsWith('.docx') ? 'docx' : 'pdf') as 'pdf' | 'docx',
          file_size: file.size,
          status: data.status || 'COMPLETED',
          created_at: data.created_at || new Date().toISOString(),
          updated_at: new Date().toISOString(),
        };
        return { cv: createdCV, profileUpdated };
      }
    } catch {
      // Fallback
    }

    const currentCVs = getStored<CV[]>(STORAGE_KEYS.CVS, []);
    const newCV: CV = {
      id: 'cv_' + Date.now(),
      user_id: 'usr_me',
      file_name: file.name,
      file_path: '/storage/cvs/' + file.name,
      file_type: file.name.endsWith('.docx') ? 'docx' : 'pdf',
      file_size: file.size,
      status: 'COMPLETED',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };

    const updatedList = [newCV, ...currentCVs];
    setStored(STORAGE_KEYS.CVS, updatedList);

    let profileUpdated = false;
    if (syncToProfile) {
      const currentProfile = getStored<CandidateProfile | null>(STORAGE_KEYS.PROFILE, null);
      if (currentProfile) {
        const enhancedSummary = `${currentProfile.summary} (Được đồng bộ mới nhất từ CV '${file.name}')`;
        const updatedProf = { ...currentProfile, summary: enhancedSummary, updated_at: new Date().toISOString() };
        setStored(STORAGE_KEYS.PROFILE, updatedProf);
        profileUpdated = true;
      }
    }

    return { cv: newCV, profileUpdated };
  },

  deleteCV: async (cvId: string): Promise<void> => {
    try {
      const res = await fetch(`${API_BASE}/cvs/${cvId}`, {
        method: 'DELETE',
        headers: getAuthHeaders(),
      });
      if (res.ok) {
        await apiService.getCVs();
        return;
      }
    } catch {
      // Fallback
    }
    const currentCVs = getStored<CV[]>(STORAGE_KEYS.CVS, []);
    const filtered = currentCVs.filter(c => c.id !== cvId);
    setStored(STORAGE_KEYS.CVS, filtered);
  },

  extractCVToProfile: async (cvId: string): Promise<CandidateProfile> => {
    try {
      const res = await fetch(`${API_BASE}/cvs/${cvId}/extract-to-profile`, {
        method: 'POST',
        headers: getAuthHeaders(),
      });
      if (res.ok) {
        const data = await res.json();
        setStored(STORAGE_KEYS.PROFILE, data);
        return data;
      }
    } catch {
      // Fallback
    }
    const p = await apiService.getProfile();
    return p || {
      user_id: 'usr_me',
      summary: '',
      target_roles: [],
      skills: [],
      educations: [],
      experiences: [],
      projects: [],
      certifications: [],
      languages: [],
    };
  },

  // Jobs
  searchJobs: async (filter: JobFilter): Promise<{ items: Job[]; total: number }> => {
    try {
      const res = await fetch(`${API_BASE}/jobs/search`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({
          query: filter.query,
          target_role: filter.query,
          location: filter.location,
          workplace_type: filter.workplace_type,
          remote: filter.workplace_type === 'REMOTE' ? true : undefined,
          job_type: filter.job_type,
          employment_type: filter.job_type,
          experience_level: filter.experience_level,
          skills: filter.skills,
          min_salary: filter.min_salary,
          page: filter.page,
          page_size: filter.size,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        return {
          items: data.items.map((j: any) => ({
            id: String(j.id),
            title: j.title,
            company: j.company,
            location: j.location || 'Toàn quốc',
            job_type: j.employment_type === 'Part-time' ? 'PART_TIME' : j.employment_type === 'Internship' ? 'INTERNSHIP' : 'FULL_TIME',
            workplace_type: j.is_remote ? 'REMOTE' : 'ONSITE',
            experience_level: j.experience_level || 'MID',
            min_salary: j.min_salary || 15000000,
            max_salary: j.max_salary || 35000000,
            salary_currency: j.salary_currency || 'VND',
            required_skills: j.required_skills || [],
            preferred_skills: j.preferred_skills || [],
            description: j.description_snippet || j.description || '',
            is_active: j.is_active ?? true,
            posted_at: j.published_at || new Date().toISOString(),
            is_saved: j.is_saved ?? false,
          })),
          total: data.total_items || data.items.length,
        };
      }
    } catch {
      // Fallback
    }

    const token = getToken();
    const saved = token ? getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, []) : [];
    const savedJobIds = new Set(saved.map(s => s.job_id));

    let results = initialJobs.map(j => ({
      ...j,
      is_saved: token ? savedJobIds.has(j.id) : false,
    }));

    if (filter.query) {
      const q = filter.query.toLowerCase();
      results = results.filter(j =>
        j.title.toLowerCase().includes(q) ||
        j.company.toLowerCase().includes(q) ||
        j.required_skills.some(s => s.toLowerCase().includes(q))
      );
    }

    if (filter.location) {
      const loc = filter.location.toLowerCase();
      results = results.filter(j => j.location.toLowerCase().includes(loc));
    }

    if (filter.workplace_type) {
      results = results.filter(j => j.workplace_type === filter.workplace_type);
    }

    if (filter.experience_level) {
      results = results.filter(j => j.experience_level === filter.experience_level);
    }

    if (filter.min_salary) {
      results = results.filter(j => (j.min_salary || 0) >= (filter.min_salary || 0));
    }

    return {
      items: results,
      total: results.length,
    };
  },

  // Saved Jobs (Bookmark)
  getSavedJobs: async (): Promise<SavedJob[]> => {
    const token = getToken();
    if (!token) {
      return [];
    }

    try {
      const res = await fetch(`${API_BASE}/saved-jobs`, {
        headers: getAuthHeaders(),
      });
      if (res.ok) {
        const data = await res.json();
        const mappedList: SavedJob[] = (data.items || []).map((item: any) => ({
          id: String(item.saved_id),
          user_id: '',
          job_id: String(item.job?.id),
          note: '',
          created_at: item.saved_at,
          job: {
            id: String(item.job?.id),
            title: item.job?.title || 'Công việc',
            company: item.job?.company || 'Doanh nghiệp',
            location: item.job?.location || 'Toàn quốc',
            job_type: item.job?.employment_type === 'Part-time' ? 'PART_TIME' : item.job?.employment_type === 'Internship' ? 'INTERNSHIP' : 'FULL_TIME',
            workplace_type: item.job?.is_remote ? 'REMOTE' : 'ONSITE',
            experience_level: 'MID',
            min_salary: 15000000,
            max_salary: 35000000,
            salary_currency: 'VND',
            required_skills: item.job?.required_skills || [],
            preferred_skills: item.job?.preferred_skills || [],
            description: item.job?.description_snippet || '',
            is_active: true,
            posted_at: item.job?.published_at || item.saved_at,
            is_saved: true,
          },
        }));
        setStored(STORAGE_KEYS.SAVED_JOBS, mappedList);
        return mappedList;
      }
    } catch {
      // Fallback
    }
    return getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, []);
  },

  saveJob: async (jobId: string, note: string = ''): Promise<SavedJob> => {
    try {
      const res = await fetch(`${API_BASE}/saved-jobs/${jobId}`, {
        method: 'POST',
        headers: getAuthHeaders(),
      });
      if (res.ok) {
        const refreshedList = await apiService.getSavedJobs();
        const found = refreshedList.find(s => s.job_id === jobId);
        if (found) {
          return found;
        }
      }
    } catch {
      // Fallback
    }

    const current = getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, []);
    const job = initialJobs.find(j => j.id === jobId) || initialJobs[0];

    const existing = current.find(s => s.job_id === jobId);
    if (existing) {
      return existing;
    }

    const newSaved: SavedJob = {
      id: 'saved_' + Date.now(),
      user_id: 'usr_me',
      job_id: jobId,
      note,
      created_at: new Date().toISOString(),
      job: { ...job, is_saved: true },
    };

    const updated = [newSaved, ...current];
    setStored(STORAGE_KEYS.SAVED_JOBS, updated);
    return newSaved;
  },

  unsaveJob: async (jobId: string): Promise<void> => {
    try {
      const res = await fetch(`${API_BASE}/saved-jobs/${jobId}`, {
        method: 'DELETE',
        headers: getAuthHeaders(),
      });
      if (res.ok) {
        await apiService.getSavedJobs();
        return;
      }
    } catch {
      // Fallback
    }
    const current = getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, []);
    const updated = current.filter(s => s.job_id !== jobId);
    setStored(STORAGE_KEYS.SAVED_JOBS, updated);
  },

  updateSavedJobNote: async (savedJobId: string, note: string): Promise<void> => {
    const current = getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, []);
    const updated = current.map(s => (s.id === savedJobId ? { ...s, note } : s));
    setStored(STORAGE_KEYS.SAVED_JOBS, updated);
  },

  // AG-12: Match Analysis
  analyzeMatch: async (jobId: string): Promise<FitAnalysisData> => {
    try {
      const res = await fetch(`${API_BASE}/analysis/match`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({ job_id: jobId }),
      });
      if (res.ok) {
        return await res.json();
      }
    } catch {
      // Fallback
    }

    const job = initialJobs.find(j => j.id === jobId) || initialJobs[0];
    return {
      job_id: job.id,
      job_title: job.title,
      company: job.company,
      location: job.location,
      score: 84,
      fit_level: 'Rất phù hợp (Strong Match)',
      matched_skills: ['Python', 'FastAPI', 'Docker', 'PostgreSQL'],
      missing_skills: ['Kubernetes', 'Redis'],
      strengths: [
        'Kỹ năng lập trình backend cốt lõi với Python/FastAPI rất vững vàng.',
        'Kinh nghiệm thực chiến với database PostgreSQL và container Docker.',
      ],
      skill_gaps: [
        'Chưa có kinh nghiệm thực tế về orchestration với Kubernetes.',
        'Cần củng cố thêm về caching và message queue với Redis.',
      ],
      advice: 'Tập trung chuẩn bị kiến thức về kiến trúc Microservices và cách scale Kubernetes pods trước vòng phỏng vấn kỹ thuật.',
    };
  },

  // AG-13: Skill Gap Analysis
  analyzeSkillGap: async (jobId: string): Promise<SkillGapData> => {
    try {
      const res = await fetch(`${API_BASE}/analysis/skill-gap`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({ job_id: jobId }),
      });
      if (res.ok) {
        return await res.json();
      }
    } catch {
      // Fallback
    }

    const job = initialJobs.find(j => j.id === jobId) || initialJobs[0];
    return {
      job_id: job.id,
      job_title: job.title,
      company: job.company,
      overall_score: 80,
      readiness_timeline: '2 - 4 tuần ôn tập và hoàn thiện dự án thực chiến',
      critical_gaps: [
        {
          skill: 'Kubernetes (K8s)',
          importance: 'Critical',
          reason: 'Yêu cầu quản lý microservices containerized trên cụm production.',
          recommendation: 'Triển khai thử cụm Minikube cục bộ và viết manifest Deployment/Service/Ingress.',
        },
      ],
      important_gaps: [
        {
          skill: 'Redis Cache & Pub/Sub',
          importance: 'Important',
          reason: 'Hệ thống cần tối ưu tốc độ đọc dữ liệu và xử lý hàng đợi background job.',
          recommendation: 'Thực hành tích hợp Celery/Redis vào dự án FastAPI hiện tại.',
        },
      ],
      nice_to_have_gaps: [
        {
          skill: 'CI/CD Pipeline (GitHub Actions)',
          importance: 'Nice-to-have',
          reason: 'Tự động hóa build & test khi commit code.',
          recommendation: 'Viết workflow YAML tự động chạy pytest và build Docker image.',
        },
      ],
      action_plan: [
        'Bổ sung dự án thực hành tích hợp Redis caching và Celery worker.',
        'Xây dựng Dockerfile đa tầng và cấu hình Minikube deployment cho dự án.',
        'Cập nhật mục Project trong Candidate Profile để làm nổi bật các kỹ năng trên.',
        'Sử dụng lệnh /cv để sinh CV chuẩn ATS may đo cho vị trí này.',
      ],
    };
  },

  // AG-14: Job Comparison
  compareJobs: async (jobIds: string[]): Promise<ComparisonData> => {
    try {
      const res = await fetch(`${API_BASE}/analysis/compare`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({ job_ids: jobIds }),
      });
      if (res.ok) {
        return await res.json();
      }
    } catch {
      // Fallback
    }

    const jobs = initialJobs.filter(j => jobIds.includes(j.id));
    const selected = jobs.length >= 2 ? jobs : initialJobs.slice(0, 2);

    const ranking = selected.map((j, idx) => ({
      rank: idx + 1,
      job_id: j.id,
      job_title: j.title,
      company: j.company,
      location: j.location,
      employment_type: j.job_type,
      is_remote: j.workplace_type === 'REMOTE',
      score: 88 - idx * 7,
      fit_level: idx === 0 ? 'Rất phù hợp (Strong Match)' : 'Khá phù hợp (Good Match)',
      key_strengths: ['Khớp kỹ năng Python/FastAPI', 'Môi trường phát triển phù hợp'],
      key_gaps: ['Cần bổ sung kinh nghiệm scale lớn'],
    }));

    return {
      total_jobs: selected.length,
      best_choice: ranking[0],
      ranking,
      summary_advice: `Vị trí **${ranking[0].job_title}** tại **${ranking[0].company}** là lựa chọn sáng giá nhất hiện tại với độ tương thích ${ranking[0].score}%. Bạn nên ưu tiên nộp hồ sơ vào vị trí này trước!`,
    };
  },

  // AG-17: CV Draft Generation
  generateCVDraft: async (
    targetJobId?: string,
    naturalLanguageInput?: string,
    language: string = 'vi'
  ): Promise<CVDraftData> => {
    try {
      const res = await fetch(`${API_BASE}/analysis/generate-cv`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({
          target_job_id: targetJobId,
          natural_language_input: naturalLanguageInput,
          language,
        }),
      });
      if (res.ok) {
        return await res.json();
      }
    } catch {
      // Fallback
    }

    const job = targetJobId ? initialJobs.find(j => j.id === targetJobId) : undefined;
    const title = job ? `CV ${job.title} - ${job.company}` : 'CV Kỹ Sư Phần Mềm Chuẩn ATS';

    return {
      title,
      target_job_title: job?.title || 'Senior Backend Developer',
      target_company: job?.company || 'Công nghệ',
      highlights: [
        'Cấu trúc chuẩn ATS rõ ràng với các mục Contact, Summary, Experience, Skills, Education.',
        'Từ khóa chuyên môn nổi bật: Python, FastAPI, Docker, Microservices, PostgreSQL.',
        'Đã lượng hóa kết quả dự án với số liệu định lượng (tăng 40% performance, giảm latency).',
      ],
      markdown_content: `# NGUYỄN VĂN AN
**Senior Backend / AI Engineer**
- Email: nguyenvana@example.com | Điện thoại: 0912 345 678 | TP. Hồ Chí Minh
- LinkedIn: linkedin.com/in/nguyenvana | GitHub: github.com/nguyenvana

---

## 🎯 TÓM TẮT HỒ SƠ (PROFESSIONAL SUMMARY)
Kỹ sư phần mềm Backend với hơn 3 năm kinh nghiệm chuyên sâu về kiến trúc Microservices, Python (FastAPI, Django), tối ưu hóa cơ sở dữ liệu PostgreSQL và tích hợp ứng dụng AI/LLM. Có kinh nghiệm triển khai containerized workloads với Docker và Kubernetes.

---

## 🛠 KỸ NĂNG CHUYÊN MÔN (TECHNICAL SKILLS)
- **Ngôn ngữ:** Python, TypeScript, SQL, Bash
- **Frameworks:** FastAPI, Django, Flask, PyTorch, LangChain
- **Databases & Cache:** PostgreSQL, Redis, MongoDB, Elasticsearch
- **DevOps & Cloud:** Docker, Kubernetes (K8s), AWS, GitHub Actions CI/CD

---

## 💼 KINH NGHIỆM LÀM VIỆC (WORK EXPERIENCE)
### Backend Software Engineer | VNG Corporation *(06/2022 – Hiện tại)*
- Thiết kế và phát triển RESTful APIs chịu tải cao xử lý hơn 100k requests/ngày bằng FastAPI & PostgreSQL.
- Tối ưu hóa database query, thiết kế Redis cache đa tầng giúp giảm latency API trung bình từ 250ms xuống dưới 45ms.
- Phối hợp xây dựng CI/CD pipeline tự động hóa kiểm thử và deploy containerized services.

---

## 🎓 HỌC VẤN (EDUCATION)
**Cử nhân Khoa học Máy tính** | Đại học Bách Khoa TP.HCM *(2018 – 2022)*
- GPA: 3.6/4.0
`,
    };
  },

  // Notifications API (TASK-38.5, TASK-38.6)
  getNotifications: async (
    page: number = 1,
    pageSize: number = 20,
    unreadOnly: boolean = false
  ): Promise<NotificationListResponse> => {
    const token = getToken();
    if (!token) {
      return {
        items: [],
        total_items: 0,
        unread_count: 0,
        page: 1,
        page_size: pageSize,
        total_pages: 1,
      };
    }

    try {
      const url = `${API_BASE}/notifications?page=${page}&page_size=${pageSize}&unread_only=${unreadOnly}`;
      const res = await fetch(url, { headers: getAuthHeaders() });
      if (res.ok) {
        const data = await res.json();
        const response: NotificationListResponse = {
          items: (data.items || []).map((item: any) => ({
            id: String(item.id),
            user_id: String(item.user_id),
            title: item.title,
            content: item.content,
            type: item.type || 'SYSTEM',
            is_read: Boolean(item.is_read),
            link: item.link || null,
            metadata: item.metadata || {},
            created_at: item.created_at,
            read_at: item.read_at || null,
          })),
          total_items: data.total_items ?? 0,
          unread_count: data.unread_count ?? 0,
          page: data.page ?? 1,
          page_size: data.page_size ?? pageSize,
          total_pages: data.total_pages ?? 1,
        };
        setStored(STORAGE_KEYS.NOTIFICATIONS, response.items);
        return response;
      }
    } catch (err) {
      console.warn('Failed to fetch notifications from backend, fallback to local', err);
    }

    const cached = getStored<NotificationItem[]>(STORAGE_KEYS.NOTIFICATIONS, initialNotifications);
    const filtered = unreadOnly ? cached.filter(n => !n.is_read) : cached;
    const unreadCount = cached.filter(n => !n.is_read).length;
    return {
      items: filtered,
      total_items: filtered.length,
      unread_count: unreadCount,
      page: 1,
      page_size: pageSize,
      total_pages: 1,
    };
  },

  getUnreadNotificationCount: async (): Promise<number> => {
    const token = getToken();
    if (!token) return 0;

    try {
      const res = await fetch(`${API_BASE}/notifications/unread-count`, {
        headers: getAuthHeaders(),
      });
      if (res.ok) {
        const data = await res.json();
        return Number(data.unread_count ?? 0);
      }
    } catch {
      // ignore
    }

    const cached = getStored<NotificationItem[]>(STORAGE_KEYS.NOTIFICATIONS, initialNotifications);
    return cached.filter(n => !n.is_read).length;
  },

  markNotificationAsRead: async (notificationId: string): Promise<void> => {
    const token = getToken();
    if (token) {
      try {
        const res = await fetch(`${API_BASE}/notifications/${notificationId}/read`, {
          method: 'PATCH',
          headers: getAuthHeaders(),
        });
        if (res.ok) return;
      } catch {
        // ignore
      }
    }

    const cached = getStored<NotificationItem[]>(STORAGE_KEYS.NOTIFICATIONS, initialNotifications);
    const updated = cached.map(n =>
      n.id === notificationId ? { ...n, is_read: true, read_at: new Date().toISOString() } : n
    );
    setStored(STORAGE_KEYS.NOTIFICATIONS, updated);
  },

  markAllNotificationsAsRead: async (): Promise<number> => {
    const token = getToken();
    if (token) {
      try {
        const res = await fetch(`${API_BASE}/notifications/read-all`, {
          method: 'PATCH',
          headers: getAuthHeaders(),
        });
        if (res.ok) {
          const data = await res.json();
          return data.updated_count ?? 0;
        }
      } catch {
        // ignore
      }
    }

    const cached = getStored<NotificationItem[]>(STORAGE_KEYS.NOTIFICATIONS, initialNotifications);
    const unreadCount = cached.filter(n => !n.is_read).length;
    const updated = cached.map(n => ({ ...n, is_read: true, read_at: new Date().toISOString() }));
    setStored(STORAGE_KEYS.NOTIFICATIONS, updated);
    return unreadCount;
  },

  deleteNotification: async (notificationId: string): Promise<void> => {
    const token = getToken();
    if (token) {
      try {
        const res = await fetch(`${API_BASE}/notifications/${notificationId}`, {
          method: 'DELETE',
          headers: getAuthHeaders(),
        });
        if (res.ok) return;
      } catch {
        // ignore
      }
    }

    const cached = getStored<NotificationItem[]>(STORAGE_KEYS.NOTIFICATIONS, initialNotifications);
    const updated = cached.filter(n => n.id !== notificationId);
    setStored(STORAGE_KEYS.NOTIFICATIONS, updated);
  },
};

