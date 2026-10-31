import React, { createContext, useContext, useState, useEffect } from 'react';
import { CV, CandidateProfile, Job, SavedJob, JobFilter, NotificationItem } from '../types';
import { apiService } from '../services/api';
import { useAuth } from './AuthContext';

export type NavTab = 'dashboard' | 'cvs' | 'profile' | 'jobs' | 'saved_jobs' | 'assistant';

export interface ToastItem {
  id: string;
  type: 'success' | 'error' | 'info';
  message: string;
}

interface AppContextType {
  activeTab: NavTab;
  setActiveTab: (tab: NavTab) => void;
  theme: 'dark' | 'light';
  toggleTheme: () => void;
  
  profile: CandidateProfile | null;
  refreshProfile: () => Promise<void>;
  updateProfile: (data: Partial<CandidateProfile>) => Promise<void>;

  cvs: CV[];
  refreshCVs: () => Promise<void>;
  uploadCV: (file: File, syncToProfile: boolean) => Promise<void>;
  deleteCV: (id: string) => Promise<void>;
  extractCVToProfile: (id: string) => Promise<void>;

  jobs: Job[];
  totalJobs: number;
  jobFilter: JobFilter;
  setJobFilter: React.Dispatch<React.SetStateAction<JobFilter>>;
  searchJobs: (filter?: JobFilter) => Promise<void>;
  fillFilterFromProfile: () => void;

  savedJobs: SavedJob[];
  refreshSavedJobs: () => Promise<void>;
  toggleSaveJob: (jobId: string) => Promise<boolean>;
  updateJobNote: (savedJobId: string, note: string) => Promise<void>;

  notifications: NotificationItem[];
  unreadNotificationCount: number;
  isNotificationOpen: boolean;
  setIsNotificationOpen: (open: boolean) => void;
  refreshNotifications: (unreadOnly?: boolean) => Promise<void>;
  refreshUnreadNotificationCount: () => Promise<void>;
  markNotificationRead: (id: string) => Promise<void>;
  markAllNotificationsRead: () => Promise<void>;
  deleteNotification: (id: string) => Promise<void>;

  isAIDrawerOpen: boolean;
  setIsAIDrawerOpen: (open: boolean) => void;
  openAIDrawerWithPrompt: (prompt: string) => void;
  initialAIPrompt: string | null;
  setInitialAIPrompt: (prompt: string | null) => void;

  toasts: ToastItem[];
  addToast: (message: string, type?: 'success' | 'error' | 'info') => void;
  removeToast: (id: string) => void;
}


const AppContext = createContext<AppContextType | undefined>(undefined);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated } = useAuth();
  const [activeTab, setActiveTab] = useState<NavTab>('dashboard');
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');

  const [profile, setProfile] = useState<CandidateProfile | null>(null);
  const [cvs, setCvs] = useState<CV[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [totalJobs, setTotalJobs] = useState<number>(0);
  const [savedJobs, setSavedJobs] = useState<SavedJob[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadNotificationCount, setUnreadNotificationCount] = useState<number>(0);
  const [isNotificationOpen, setIsNotificationOpen] = useState<boolean>(false);
  
  const [jobFilter, setJobFilter] = useState<JobFilter>({
    query: '',
    location: '',
    workplace_type: '',
    experience_level: '',
    page: 1,
    size: 10,
  });

  const [isAIDrawerOpen, setIsAIDrawerOpen] = useState<boolean>(false);
  const [initialAIPrompt, setInitialAIPrompt] = useState<string | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  // Apply theme to DOM
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme(prev => (prev === 'dark' ? 'light' : 'dark'));
  };

  const addToast = (message: string, type: 'success' | 'error' | 'info' = 'info') => {
    const id = 'toast_' + Date.now();
    setToasts(prev => [...prev, { id, type, message }]);
    setTimeout(() => {
      setToasts(prev => prev.filter(t => t.id !== id));
    }, 4000);
  };

  const removeToast = (id: string) => {
    setToasts(prev => prev.filter(t => t.id !== id));
  };

  // Sync state with authentication status
  useEffect(() => {
    if (isAuthenticated) {
      refreshProfile();
      refreshCVs();
      refreshSavedJobs();
      refreshNotifications();
      refreshUnreadNotificationCount();
    } else {
      setProfile(null);
      setCvs([]);
      setSavedJobs([]);
      setNotifications([]);
      setUnreadNotificationCount(0);
      setIsNotificationOpen(false);
    }
    searchJobs();
  }, [isAuthenticated]);

  // Periodic polling for unread notifications count
  useEffect(() => {
    if (!isAuthenticated) return;
    const interval = setInterval(() => {
      refreshUnreadNotificationCount();
    }, 45000);
    return () => clearInterval(interval);
  }, [isAuthenticated]);

  const refreshNotifications = async (unreadOnly: boolean = false) => {
    if (!isAuthenticated) return;
    try {
      const res = await apiService.getNotifications(1, 30, unreadOnly);
      setNotifications(res.items);
      setUnreadNotificationCount(res.unread_count);
    } catch (err) {
      console.warn('Failed to refresh notifications', err);
    }
  };

  const refreshUnreadNotificationCount = async () => {
    if (!isAuthenticated) {
      setUnreadNotificationCount(0);
      return;
    }
    try {
      const count = await apiService.getUnreadNotificationCount();
      setUnreadNotificationCount(count);
    } catch {
      // ignore
    }
  };

  const markNotificationRead = async (id: string) => {
    try {
      await apiService.markNotificationAsRead(id);
      setNotifications(prev =>
        prev.map(n => (n.id === id ? { ...n, is_read: true, read_at: new Date().toISOString() } : n))
      );
      setUnreadNotificationCount(prev => Math.max(0, prev - 1));
    } catch (err) {
      console.error('Failed to mark notification read', err);
    }
  };

  const markAllNotificationsRead = async () => {
    try {
      await apiService.markAllNotificationsAsRead();
      setNotifications(prev =>
        prev.map(n => ({ ...n, is_read: true, read_at: new Date().toISOString() }))
      );
      setUnreadNotificationCount(0);
      addToast('Đã đánh dấu tất cả thông báo là đã đọc.', 'info');
    } catch (err) {
      console.error('Failed to mark all notifications read', err);
    }
  };

  const deleteNotification = async (id: string) => {
    try {
      const target = notifications.find(n => n.id === id);
      await apiService.deleteNotification(id);
      setNotifications(prev => prev.filter(n => n.id !== id));
      if (target && !target.is_read) {
        setUnreadNotificationCount(prev => Math.max(0, prev - 1));
      }
      addToast('Đã xóa thông báo.', 'info');
    } catch (err) {
      console.error('Failed to delete notification', err);
    }
  };


  const refreshProfile = async () => {
    const p = await apiService.getProfile();
    setProfile(p);
  };

  const updateProfile = async (data: Partial<CandidateProfile>) => {
    const updated = await apiService.updateProfile(data);
    setProfile(updated);
    addToast('Hồ sơ ứng viên đã được cập nhật thành công!', 'success');
  };

  const refreshCVs = async () => {
    const list = await apiService.getCVs();
    setCvs(list);
  };

  const uploadCV = async (file: File, syncToProfile: boolean) => {
    const res = await apiService.uploadCV(file, syncToProfile);
    await refreshCVs();
    if (res.profileUpdated) {
      await refreshProfile();
      addToast(`Đã tải lên CV và tự động đồng bộ vào Candidate Profile!`, 'success');
    } else {
      addToast(`Đã tải lên '${file.name}' thành công!`, 'success');
    }
  };

  const deleteCV = async (id: string) => {
    await apiService.deleteCV(id);
    await refreshCVs();
    addToast('Đã xóa tệp CV thành công (Hồ sơ cá nhân được bảo toàn nguyên vẹn).', 'info');
  };

  const extractCVToProfile = async (id: string) => {
    await apiService.extractCVToProfile(id);
    await refreshProfile();
    addToast('Đã trích xuất và áp dụng cấu trúc CV vào Profile cá nhân!', 'success');
  };

  const refreshSavedJobs = async () => {
    const list = await apiService.getSavedJobs();
    setSavedJobs(list);
  };

  const searchJobs = async (filterToUse?: JobFilter) => {
    const activeFilter = filterToUse || jobFilter;
    const res = await apiService.searchJobs(activeFilter);
    setJobs(res.items);
    setTotalJobs(res.total);
  };

  const fillFilterFromProfile = () => {
    if (!profile) return;
    const topRole = profile.target_roles[0] || '';
    const topSkill = profile.skills[0]?.name || '';
    const updated: JobFilter = {
      ...jobFilter,
      query: topRole || topSkill,
    };
    setJobFilter(updated);
    searchJobs(updated);
    addToast(`Đã điền tự động từ Profile: "${topRole || topSkill}"`, 'info');
  };

  const toggleSaveJob = async (jobId: string): Promise<boolean> => {
    const isAlreadySaved = savedJobs.some(s => s.job_id === jobId);
    if (isAlreadySaved) {
      await apiService.unsaveJob(jobId);
      await refreshSavedJobs();
      setJobs(prev => prev.map(j => (j.id === jobId ? { ...j, is_saved: false } : j)));
      addToast('Đã bỏ lưu việc làm khỏi Shortlist.', 'info');
      return false;
    } else {
      await apiService.saveJob(jobId);
      await refreshSavedJobs();
      setJobs(prev => prev.map(j => (j.id === jobId ? { ...j, is_saved: true } : j)));
      addToast('Đã lưu việc làm vào danh sách quan tâm!', 'success');
      return true;
    }
  };

  const updateJobNote = async (savedJobId: string, note: string) => {
    await apiService.updateSavedJobNote(savedJobId, note);
    await refreshSavedJobs();
    addToast('Đã lưu ghi chú công việc.', 'success');
  };

  const openAIDrawerWithPrompt = (prompt: string) => {
    setInitialAIPrompt(prompt);
    setIsAIDrawerOpen(true);
  };

  return (
    <AppContext.Provider
      value={{
        activeTab,
        setActiveTab,
        theme,
        toggleTheme,
        profile,
        refreshProfile,
        updateProfile,
        cvs,
        refreshCVs,
        uploadCV,
        deleteCV,
        extractCVToProfile,
        jobs,
        totalJobs,
        jobFilter,
        setJobFilter,
        searchJobs,
        fillFilterFromProfile,
        savedJobs,
        refreshSavedJobs,
        toggleSaveJob,
        updateJobNote,
        notifications,
        unreadNotificationCount,
        isNotificationOpen,
        setIsNotificationOpen,
        refreshNotifications,
        refreshUnreadNotificationCount,
        markNotificationRead,
        markAllNotificationsRead,
        deleteNotification,
        isAIDrawerOpen,
        setIsAIDrawerOpen,
        openAIDrawerWithPrompt,
        initialAIPrompt,
        setInitialAIPrompt,
        toasts,
        addToast,
        removeToast,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export const useApp = () => {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error('useApp must be used within an AppProvider');
  }
  return context;
};
