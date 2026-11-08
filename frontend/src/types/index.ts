export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at?: string;
}

export interface AuthState {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
}

export interface CV {
  id: string;
  user_id: string;
  file_name: string;
  file_path: string;
  file_type: 'pdf' | 'docx';
  file_size: number;
  status: 'UPLOADED' | 'PROCESSING' | 'COMPLETED' | 'FAILED';
  created_at: string;
  updated_at: string;
}

export interface SkillItem {
  name: string;
  level: 'BASIC' | 'INTERMEDIATE' | 'ADVANCED';
  years?: number;
}

export interface EducationItem {
  school: string;
  degree: string;
  field_of_study: string;
  start_year: number;
  end_year?: number;
  gpa?: number;
}

export interface ExperienceItem {
  company: string;
  position: string;
  start_date: string;
  end_date?: string;
  description: string;
}

export interface ProjectItem {
  name: string;
  role: string;
  technologies: string[];
  description: string;
}

export interface CertificationItem {
  name: string;
  year?: number;
  issuer?: string;
}

export interface LanguageItem {
  language: string;
  proficiency: string;
}

export interface CandidateProfile {
  id?: string;
  user_id: string;
  summary: string;
  target_roles: string[];
  skills: SkillItem[];
  educations: EducationItem[];
  experiences: ExperienceItem[];
  projects: ProjectItem[];
  certifications: CertificationItem[];
  languages: LanguageItem[];
  updated_at?: string;
}

export interface Job {
  id: string;
  title: string;
  company: string;
  location: string;
  job_type: 'FULL_TIME' | 'PART_TIME' | 'INTERNSHIP' | 'CONTRACT';
  workplace_type: 'REMOTE' | 'ONSITE' | 'HYBRID';
  experience_level: 'INTERN' | 'FRESHER' | 'JUNIOR' | 'MID' | 'SENIOR';
  min_salary?: number;
  max_salary?: number;
  salary_currency: string;
  required_skills: string[];
  preferred_skills: string[];
  description: string;
  source_url?: string;
  is_active: boolean;
  posted_at?: string;
  is_saved?: boolean;
}

export interface SavedJob {
  id: string;
  user_id: string;
  job_id: string;
  note?: string;
  created_at: string;
  job: Job;
}

export interface JobFilter {
  query?: string;
  location?: string;
  workplace_type?: string;
  job_type?: string;
  experience_level?: string;
  skills?: string[];
  min_salary?: number;
  page: number;
  size: number;
}

export interface PendingAction {
  tool_name: 'save_job' | 'unsave_job' | 'update_user_profile_by_id' | string;
  description: string;
  args: Record<string, any>;
}

export interface ClarifyData {
  message: string;
  missing_fields: string[];
}

export interface FitAnalysisData {
  job_id: string;
  job_title: string;
  company?: string;
  location?: string;
  score: number;
  fit_level?: string;
  matched_skills?: string[];
  missing_skills?: string[];
  strengths: string[];
  skill_gaps: string[];
  advice: string;
}

export interface SkillGapItem {
  skill: string;
  importance: 'Critical' | 'Important' | 'Nice-to-have' | string;
  reason: string;
  recommendation: string;
}

export interface SkillGapData {
  job_id: string;
  job_title: string;
  company: string;
  overall_score: number;
  readiness_timeline: string;
  critical_gaps: SkillGapItem[];
  important_gaps: SkillGapItem[];
  nice_to_have_gaps: SkillGapItem[];
  action_plan: string[];
}

export interface ComparisonItem {
  rank: number;
  job_id: string;
  job_title: string;
  company: string;
  location?: string;
  employment_type?: string;
  is_remote: boolean;
  score: number;
  fit_level: string;
  key_strengths: string[];
  key_gaps: string[];
}

export interface ComparisonData {
  total_jobs: number;
  best_choice: ComparisonItem;
  ranking: ComparisonItem[];
  summary_advice: string;
}

export interface CVDraftData {
  title: string;
  markdown_content: string;
  target_job_title?: string;
  target_company?: string;
  highlights: string[];
  structured_data?: Record<string, any>;
}

export interface ChatMessage {
  id: string;
  sender: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: string;
  pending_action?: PendingAction;
  clarify_data?: ClarifyData;
  fit_analysis?: FitAnalysisData;
  skill_gap_analysis?: SkillGapData;
  job_comparison?: ComparisonData;
  cv_draft?: CVDraftData;
  referenced_job_ids?: string[];
}

export interface NotificationItem {
  id: string;
  user_id: string;
  title: string;
  content: string;
  type: 'SYSTEM' | 'JOB_ALERT' | 'CV_PARSED' | 'MATCH_READY' | string;
  is_read: boolean;
  link?: string | null;
  metadata?: Record<string, any>;
  created_at: string;
  read_at?: string | null;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  total_items: number;
  unread_count: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ChatSession {
  id: string; // thread_id
  title: string;
  createdAt: string;
  updatedAt: string;
  messages: ChatMessage[];
}

export interface ShortTermMemoryState {
  thread_id: string;
  window_size: number;
  max_token_budget: number;
  active_turns_count: number;
  estimated_tokens: number;
  session_summary: string;
}

export interface LongTermPreferences {
  target_roles?: string[];
  preferred_skills?: string[];
  preferred_locations?: string[];
  workplace_type?: string;
  min_salary?: number;
  career_notes?: string[];
}

export interface EpisodicEvent {
  type: string;
  summary: string;
  timestamp: string;
  metadata?: Record<string, any>;
}

export interface AgentMemoryState {
  user_id: string;
  short_term: ShortTermMemoryState;
  long_term: {
    preferences: LongTermPreferences;
    episodic_events: EpisodicEvent[];
    memory_block: string;
  };
}


