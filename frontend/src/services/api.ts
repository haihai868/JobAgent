import { CV, CandidateProfile, Job, SavedJob, JobFilter, User, FitAnalysisData, SkillGapData, ComparisonData, CVDraftData } from '../types';
import { initialProfile, initialCVs, initialJobs, initialSavedJobs, initialUser } from './mockData';

const API_BASE = (import.meta.env?.VITE_API_URL as string) || 'http://localhost:8000/api/v1';

const STORAGE_KEYS = {
  USER: 'jobagent_user',
  TOKEN: 'jobagent_token',
  PROFILE: 'jobagent_profile',
  CVS: 'jobagent_cvs',
  SAVED_JOBS: 'jobagent_saved_jobs',
};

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
    const token = localStorage.getItem(STORAGE_KEYS.TOKEN);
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
      }
    } catch {
      // Fallback
    }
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
        setStored(STORAGE_KEYS.CVS, data);
        return data;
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
        const currentCVs = getStored<CV[]>(STORAGE_KEYS.CVS, initialCVs);
        const newCV: CV = {
          id: data.id || 'cv_' + Date.now(),
          user_id: initialUser.id,
          file_name: data.file_name || file.name,
          file_path: '/storage/cvs/' + file.name,
          file_type: file.name.endsWith('.docx') ? 'docx' : 'pdf',
          file_size: file.size,
          status: 'COMPLETED',
          created_at: data.created_at || new Date().toISOString(),
          updated_at: new Date().toISOString(),
        };
        setStored(STORAGE_KEYS.CVS, [newCV, ...currentCVs]);
        return { cv: newCV, profileUpdated: data.update_profile_requested };
      }
    } catch {
      // Fallback
    }

    const currentCVs = getStored<CV[]>(STORAGE_KEYS.CVS, initialCVs);
    const newCV: CV = {
      id: 'cv_' + Date.now(),
      user_id: initialUser.id,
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
      const currentProfile = getStored<CandidateProfile>(STORAGE_KEYS.PROFILE, initialProfile);
      const enhancedSummary = `${currentProfile.summary} (Được đồng bộ mới nhất từ CV '${file.name}')`;
      setStored(STORAGE_KEYS.PROFILE, { ...currentProfile, summary: enhancedSummary, updated_at: new Date().toISOString() });
      profileUpdated = true;
    }

    return { cv: newCV, profileUpdated };
  },

  deleteCV: async (cvId: string): Promise<void> => {
    try {
      await fetch(`${API_BASE}/cvs/${cvId}`, {
        method: 'DELETE',
        headers: getAuthHeaders(),
      });
    } catch {
      // Fallback
    }
    const currentCVs = getStored<CV[]>(STORAGE_KEYS.CVS, initialCVs);
    const filtered = currentCVs.filter(c => c.id !== cvId);
    setStored(STORAGE_KEYS.CVS, filtered);
  },

  extractCVToProfile: async (cvId: string): Promise<CandidateProfile> => {
    const currentCVs = getStored<CV[]>(STORAGE_KEYS.CVS, initialCVs);
    const target = currentCVs.find(c => c.id === cvId);
    const currentProfile = getStored<CandidateProfile>(STORAGE_KEYS.PROFILE, initialProfile);

    const refreshedProfile: CandidateProfile = {
      ...currentProfile,
      summary: `Hồ sơ năng lực được cấu trúc hóa toàn diện từ file '${target?.file_name || 'CV'}'. Tối ưu cho các vị trí kỹ thuật và AI.`,
      updated_at: new Date().toISOString(),
    };
    setStored(STORAGE_KEYS.PROFILE, refreshedProfile);
    return refreshedProfile;
  },

  // Jobs
  searchJobs: async (filter: JobFilter): Promise<{ items: Job[]; total: number }> => {
    try {
      const res = await fetch(`${API_BASE}/jobs/search`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({
          query: filter.query,
          location: filter.location,
          workplace_type: filter.workplace_type,
          job_type: filter.job_type,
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
            id: j.id,
            title: j.title,
            company: j.company,
            location: j.location,
            job_type: j.job_type,
            workplace_type: j.workplace_type,
            experience_level: j.experience_level,
            min_salary: j.min_salary,
            max_salary: j.max_salary,
            salary_currency: j.salary_currency || 'VND',
            required_skills: j.required_skills || [],
            preferred_skills: j.preferred_skills || [],
            description: j.description || '',
            is_active: j.is_active ?? true,
            posted_at: j.posted_at,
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
        setStored(STORAGE_KEYS.SAVED_JOBS, data.items);
        return data.items;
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
        const data = await res.json();
        const current = getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, initialSavedJobs);
        const updated = [data.saved_job, ...current.filter(s => s.job_id !== jobId)];
        setStored(STORAGE_KEYS.SAVED_JOBS, updated);
        return data.saved_job;
      }
    } catch {
      // Fallback
    }

    const current = getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, initialSavedJobs);
    const job = initialJobs.find(j => j.id === jobId) || initialJobs[0];

    const existing = current.find(s => s.job_id === jobId);
    if (existing) {
      return existing;
    }

    const newSaved: SavedJob = {
      id: 'saved_' + Date.now(),
      user_id: initialUser.id,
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
      await fetch(`${API_BASE}/saved-jobs/${jobId}`, {
        method: 'DELETE',
        headers: getAuthHeaders(),
      });
    } catch {
      // Fallback
    }
    const current = getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, initialSavedJobs);
    const updated = current.filter(s => s.job_id !== jobId);
    setStored(STORAGE_KEYS.SAVED_JOBS, updated);
  },

  updateSavedJobNote: async (savedJobId: string, note: string): Promise<void> => {
    const current = getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, initialSavedJobs);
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
};
