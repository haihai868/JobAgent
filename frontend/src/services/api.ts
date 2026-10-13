import { CV, CandidateProfile, Job, SavedJob, JobFilter, User } from '../types';
import { initialProfile, initialCVs, initialJobs, initialSavedJobs, initialUser } from './mockData';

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

export const apiService = {
  // Authentication
  getUser: async (): Promise<User> => {
    return getStored<User>(STORAGE_KEYS.USER, initialUser);
  },

  login: async (email: string, password: string): Promise<{ user: User; token: string }> => {
    const user = { ...initialUser, email };
    const token = 'jwt_token_sample_' + Date.now();
    setStored(STORAGE_KEYS.USER, user);
    setStored(STORAGE_KEYS.TOKEN, token);
    return { user, token };
  },

  logout: async (): Promise<void> => {
    localStorage.removeItem(STORAGE_KEYS.TOKEN);
  },

  // Candidate Profile
  getProfile: async (): Promise<CandidateProfile> => {
    return getStored<CandidateProfile>(STORAGE_KEYS.PROFILE, initialProfile);
  },

  updateProfile: async (updated: Partial<CandidateProfile>): Promise<CandidateProfile> => {
    const current = getStored<CandidateProfile>(STORAGE_KEYS.PROFILE, initialProfile);
    const merged = { ...current, ...updated, updated_at: new Date().toISOString() };
    setStored(STORAGE_KEYS.PROFILE, merged);
    return merged;
  },

  // CV Management
  getCVs: async (): Promise<CV[]> => {
    return getStored<CV[]>(STORAGE_KEYS.CVS, initialCVs);
  },

  uploadCV: async (file: File, syncToProfile: boolean): Promise<{ cv: CV; profileUpdated: boolean }> => {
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
      // Extract keywords from file name to enrich profile
      const currentProfile = getStored<CandidateProfile>(STORAGE_KEYS.PROFILE, initialProfile);
      const enhancedSummary = `${currentProfile.summary} (Được đồng bộ mới nhất từ CV '${file.name}')`;
      setStored(STORAGE_KEYS.PROFILE, { ...currentProfile, summary: enhancedSummary, updated_at: new Date().toISOString() });
      profileUpdated = true;
    }

    return { cv: newCV, profileUpdated };
  },

  deleteCV: async (cvId: string): Promise<void> => {
    const currentCVs = getStored<CV[]>(STORAGE_KEYS.CVS, initialCVs);
    const filtered = currentCVs.filter(c => c.id !== cvId);
    setStored(STORAGE_KEYS.CVS, filtered);
    // Note: Deleting CV DOES NOT delete or modify candidate_profiles (data independence principle)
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
    const saved = getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, initialSavedJobs);
    const savedJobIds = new Set(saved.map(s => s.job_id));

    let results = initialJobs.map(j => ({
      ...j,
      is_saved: savedJobIds.has(j.id),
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
    return getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, initialSavedJobs);
  },

  saveJob: async (jobId: string, note: string = ''): Promise<SavedJob> => {
    const current = getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, initialSavedJobs);
    const job = initialJobs.find(j => j.id === jobId) || initialJobs[0];
    
    // Check if already saved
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
    const current = getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, initialSavedJobs);
    const updated = current.filter(s => s.job_id !== jobId);
    setStored(STORAGE_KEYS.SAVED_JOBS, updated);
  },

  updateSavedJobNote: async (savedJobId: string, note: string): Promise<void> => {
    const current = getStored<SavedJob[]>(STORAGE_KEYS.SAVED_JOBS, initialSavedJobs);
    const updated = current.map(s => (s.id === savedJobId ? { ...s, note } : s));
    setStored(STORAGE_KEYS.SAVED_JOBS, updated);
  },
};
