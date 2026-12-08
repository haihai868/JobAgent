export interface UserResponse {
  id: string;
  email: string;
  full_name?: string | null;
  role?: 'USER' | 'ADMIN';
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface CVResponse {
  id: string;
  file_name: string;
  file_type: string;
  file_size: number;
  status: string;
  created_at: string;
}

export interface CVUploadResponse {
  id: string;
  file_name: string;
  status: string;
  update_profile_requested: boolean;
  created_at: string;
  message: string;
}

export interface SkillItem {
  name: string;
  canonical_name?: string | null;
  taxonomy_id?: string | null;
  category_id?: string | null;
  category_title?: string | null;
  is_hot_tech?: boolean;
  category?: string | null;
  level?: string | null;
  years?: number | string | null;
  source?: string | null;
}

export interface EducationItem {
  school: string;
  degree?: string | null;
  field_of_study?: string | null;
  start_year?: number | null;
  end_year?: number | null;
  gpa?: number | null;
}

export interface ExperienceItem {
  company: string;
  role?: string | null;
  position?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  description?: string | null;
  technologies?: string[];
}

export interface ProjectItem {
  name: string;
  role?: string | null;
  description?: string | null;
  technologies?: string[];
  url?: string | null;
}

export interface CertificationItem {
  name: string;
  issuer?: string | null;
  issue_date?: string | null;
}

export interface LanguageItem {
  language: string;
  proficiency?: string | null;
}

export interface CandidateProfileResponse {
  id: string;
  user_id: string;
  summary?: string | null;
  target_roles: string[];
  educations: EducationItem[];
  skills: SkillItem[];
  experiences: ExperienceItem[];
  projects: ProjectItem[];
  certifications: CertificationItem[];
  languages: LanguageItem[];
  updated_at?: string | null;
}

export interface CandidateProfileUpdate {
  summary?: string | null;
  target_roles?: string[];
  educations?: EducationItem[];
  skills?: SkillItem[];
  experiences?: ExperienceItem[];
  projects?: ProjectItem[];
  certifications?: CertificationItem[];
  languages?: LanguageItem[];
}

export interface JobSearchRequest {
  query?: string | null;
  target_role?: string | null;
  location?: string | null;
  experience_level?: string | null;
  employment_type?: string | null;
  skills?: string[];
  remote?: boolean | null;
  min_salary?: number | null;
  max_salary?: number | null;
  salary_currency?: 'VND' | 'USD' | null;
  use_candidate_profile?: boolean;
  search_mode?: 'db' | 'web' | 'hybrid';
  page?: number;
  page_size?: number;
}

export interface JobItemResponse {
  id: string;
  title: string;
  company: string;
  location?: string | null;
  employment_type?: string | null;
  is_remote: boolean;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: string | null;
  salary_range?: string | null;
  description_snippet?: string | null;
  required_skills: string[];
  preferred_skills: string[];
  source: string;
  url?: string | null;
  published_at?: string | null;
  expires_at?: string | null;
  is_saved: boolean;
}

export interface JobSearchResponse {
  items: JobItemResponse[];
  total_items: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface JobDetailResponse {
  id: string;
  title: string;
  company: string;
  location?: string | null;
  employment_type?: string | null;
  is_remote: boolean;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: string | null;
  salary_range?: string | null;
  description?: string | null;
  required_skills: string[];
  preferred_skills: string[];
  experience_requirements: Record<string, unknown>;
  source: string;
  url?: string | null;
  published_at?: string | null;
  expires_at?: string | null;
  is_saved: boolean;
}

export interface SavedJobResponse {
  saved_id: string;
  saved_at: string;
  job: JobItemResponse;
}

export interface SavedJobListResponse {
  items: SavedJobResponse[];
  total_items: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface NotificationResponse {
  id: string;
  user_id: string;
  title: string;
  content: string;
  type: string;
  is_read: boolean;
  link?: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
  read_at?: string | null;
}

export interface NotificationListResponse {
  items: NotificationResponse[];
  total_items: number;
  unread_count: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ProjectEvidenceItem {
  source_type: string;
  source_name: string;
  matched_skills: string[];
  jd_requirement: string;
  alignment_explanation: string;
}

export interface MatchAnalysisResponse {
  job_id: string;
  job_title: string;
  company: string;
  location?: string | null;
  score: number;
  fit_level: string;
  matched_skills: string[];
  missing_skills: string[];
  strengths: string[];
  skill_gaps: string[];
  advice: string;
  evidence_mappings?: ProjectEvidenceItem[];
  interview_talking_points?: string[];
  analysis_tier?: string;
}

export interface SkillGapItem {
  skill: string;
  importance: string;
  reason: string;
  recommendation: string;
  existing_foundation?: string[];
  bridge_strategy?: string | null;
  project_upgrade_suggestion?: string | null;
}

export interface SkillGapAnalysisResponse {
  job_id: string;
  job_title: string;
  company: string;
  overall_score: number;
  readiness_timeline: string;
  critical_gaps: SkillGapItem[];
  important_gaps: SkillGapItem[];
  nice_to_have_gaps: SkillGapItem[];
  action_plan: string[];
  capstone_project_idea?: string | null;
  analysis_tier?: string;
}

export interface CareerTradeoffInsight {
  best_immediate_fit_job_id: string;
  best_immediate_fit_title: string;
  best_immediate_fit_reason: string;
  best_long_term_growth_job_id: string;
  best_long_term_growth_title: string;
  best_long_term_growth_reason: string;
  application_strategy: string[];
}

export interface JobComparisonItem {
  rank: number;
  job_id: string;
  job_title: string;
  company: string;
  location?: string | null;
  employment_type?: string | null;
  is_remote: boolean;
  score: number;
  fit_level: string;
  key_strengths: string[];
  key_gaps: string[];
  growth_skills?: string[];
  immediate_win_probability?: string;
  career_leverage_note?: string | null;
}

export interface JobComparisonResponse {
  total_jobs: number;
  best_choice: JobComparisonItem;
  ranking: JobComparisonItem[];
  summary_advice: string;
  tradeoff_analysis?: CareerTradeoffInsight | null;
  analysis_tier?: string;
}

export interface ATSComplianceBreakdown {
  structure_score: number;
  keyword_coverage_score: number;
  star_action_score: number;
  zero_hallucination_score: number;
}

export interface ATSComplianceReport {
  overall_ats_score: number;
  keyword_coverage_pct: number;
  matched_keywords_count: number;
  total_jd_keywords_count: number;
  format_safety_passed: boolean;
  zero_hallucination_passed: boolean;
  emoji_count_in_headers: number;
  table_detected: boolean;
  violations: string[];
  breakdown: ATSComplianceBreakdown;
}

export interface CVDraftResponse {
  title: string;
  markdown_content: string;
  target_job_title?: string | null;
  target_company?: string | null;
  highlights: string[];
  structured_data?: Record<string, unknown> | null;
  ats_compliance_report?: ATSComplianceReport | null;
  missing_keywords_warnings?: string[];
  transferable_skills?: string[];
  analysis_tier?: string;
}

export interface PendingActionPayload {
  tool_name: string;
  description: string;
  args: Record<string, unknown>;
}

export interface ClarifyPayload {
  message: string;
  missing_fields: string[];
}

export interface JobPickerOption {
  ordinal: number;
  id: string;
  title: string;
  company: string;
  location?: string | null;
  is_remote: boolean;
  employment_type?: string | null;
  salary_range?: string | null;
  required_skills: string[];
  is_saved: boolean;
}

export interface JobPickerPayload {
  command: '/match' | '/gap' | '/compare';
  picker_source: 'search_ctx' | 'saved' | 'random';
  message: string;
  multi_select: boolean;
  min_select: number;
  max_select: number;
  items: JobPickerOption[];
}

export interface ChatResponse {
  final_answer: string;
  pending_action?: PendingActionPayload | null;
  clarify_data?: ClarifyPayload | null;
  fit_analysis?: MatchAnalysisResponse | null;
  skill_gap_analysis?: SkillGapAnalysisResponse | null;
  job_comparison?: JobComparisonResponse | null;
  cv_draft?: CVDraftResponse | null;
  job_picker?: JobPickerPayload | null;
  referenced_job_ids?: string[] | null;
  search_context_jobs?: JobPickerOption[] | null;
  search_context_source?: 'user' | 'cv' | 'saved' | 'random' | null;
  hitl_state?: 'confirmed' | 'cancelled' | null;
  log_id?: string | null;
}

export interface AgentFeedbackResponse {
  log_id: string;
  rating: 'UP' | 'DOWN';
  comment?: string | null;
  feedback_at: string;
  message: string;
}

export interface ChatThreadSummary {
  thread_id: string;
  title: string;
  message_count: number;
  context_job_count: number;
  last_message_preview: string;
  updated_at: string;
  created_at: string;
}

export interface ChatHistoryMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  payload?: ChatResponse | null;
  created_at: string;
}

export interface ChatThreadDetail {
  thread_id: string;
  title: string;
  messages: ChatHistoryMessage[];
  search_context_jobs: JobPickerOption[];
  search_context_source?: 'user' | 'cv' | 'saved' | 'random' | null;
  updated_at: string;
}

export interface AgentMemoryResponse {
  user_id: string | null;
  short_term: {
    thread_id: string;
    active_turns_count: number;
    session_summary: string;
  };
  long_term: {
    preferences: {
      target_roles?: string[];
      preferred_skills?: string[];
      preferred_locations?: string[];
      workplace_type?: string;
      min_salary?: number;
      career_notes?: string[];
    };
    episodic_events: Array<Record<string, unknown>>;
    memory_block: string;
  };
}

// ==============================================================================
// Admin Portal Types (IMP-36)
// ==============================================================================

export interface AdminUsersKPI {
  total_users: number;
  new_users_in_window: number;
  active_users: number;
  locked_users: number;
  admin_users: number;
}

export interface AdminCVsKPI {
  total_cvs: number;
  completed_cvs: number;
  failed_cvs: number;
  processing_cvs: number;
  completed_rate_pct: number;
}

export interface AdminJobsKPI {
  total_jobs: number;
  active_jobs: number;
  hidden_jobs: number;
  expired_jobs: number;
  salaried_jobs: number;
  negotiable_jobs: number;
  remote_jobs: number;
}

export interface AdminAITelemetrySummary {
  enabled: boolean;
  total_tokens?: number | null;
  avg_latency_ms?: number | null;
  p95_latency_ms?: number | null;
  error_rate_pct?: number | null;
}

export interface AdminAIActivityKPI {
  total_threads: number;
  messages_in_window: number;
  active_chat_users_in_window: number;
  telemetry: AdminAITelemetrySummary;
}

export interface AdminTrendPoint {
  date: string;
  new_users: number;
  cv_uploads: number;
  cv_failed: number;
  chat_messages: number;
}

export interface AdminSystemErrorPreview {
  id: string;
  level: string;
  service: string;
  message: string;
  request_id?: string | null;
  created_at: string;
}

export interface AdminFailedCVPreview {
  id: string;
  user_id: string;
  user_email?: string | null;
  file_name: string;
  file_type: string;
  file_size: number;
  status: string;
  error_code?: string | null;
  error_message?: string | null;
  retry_count?: number;
  created_at: string;
}

export interface AdminDashboardOverviewResponse {
  window_days: number;
  generated_at: string;
  kpis: {
    users: AdminUsersKPI;
    cvs: AdminCVsKPI;
    jobs: AdminJobsKPI;
    ai_activity: AdminAIActivityKPI;
  };
  trends: AdminTrendPoint[];
  alerts: {
    pending_ai_skills_count: number;
    recent_system_errors: AdminSystemErrorPreview[];
    recent_failed_cvs: AdminFailedCVPreview[];
  };
}

export interface AdminUserListItem {
  id: string;
  email: string;
  full_name?: string | null;
  role: 'USER' | 'ADMIN' | string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  cv_count: number;
  saved_jobs_count: number;
  chat_threads_count: number;
}

export interface AdminUserListResponse {
  items: AdminUserListItem[];
  total_items: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AdminUserMetrics {
  cv_count: number;
  failed_cv_count: number;
  saved_jobs_count: number;
  chat_threads_count: number;
  chat_messages_30d: number;
  has_profile_skills: boolean;
  active_sessions_count: number;
}

export interface AdminAuditLogSummary {
  id: string;
  admin_user_id?: string | null;
  admin_email?: string | null;
  action: string;
  before_state?: Record<string, unknown> | null;
  after_state?: Record<string, unknown> | null;
  ip_address?: string | null;
  request_id?: string | null;
  created_at: string;
}

export interface AdminUserDetailResponse {
  id: string;
  email: string;
  full_name?: string | null;
  role: 'USER' | 'ADMIN' | string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  metrics: AdminUserMetrics;
  recent_audit_logs: AdminAuditLogSummary[];
}

export interface AdminUserMutationResponse {
  user: AdminUserListItem;
  message: string;
  revoked_sessions_count: number;
}

// ==============================================================================
// Admin Jobs Management Types (IMP-37)
// ==============================================================================

export type AdminJobStatus = 'ACTIVE' | 'HIDDEN' | 'EXPIRED' | 'DUPLICATE';
export type AdminMutableJobStatus = 'ACTIVE' | 'HIDDEN' | 'EXPIRED';

export interface AdminJobItem {
  id: string;
  source: string;
  external_id?: string | null;
  title: string;
  company: string;
  location?: string | null;
  employment_type?: string | null;
  is_remote: boolean;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: 'VND' | 'USD' | string | null;
  salary_range?: string | null;
  description?: string | null;
  required_skills: string[];
  preferred_skills: string[];
  experience_requirements: Record<string, unknown>;
  role_id?: string | null;
  canonical_skills: string[];
  status: AdminJobStatus;
  expires_at?: string | null;
  canonical_hash?: string | null;
  duplicate_of_id?: string | null;
  url?: string | null;
  saved_count: number;
  published_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AdminJobListResponse {
  items: AdminJobItem[];
  total_items: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AdminJobUpsertPayload {
  title: string;
  company: string;
  location?: string | null;
  employment_type?: string | null;
  is_remote: boolean;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: 'VND' | 'USD';
  description?: string | null;
  required_skills: string[];
  preferred_skills: string[];
  experience_requirements?: Record<string, unknown>;
  url?: string | null;
  source: string;
  external_id?: string | null;
  status: AdminMutableJobStatus;
  expires_at?: string | null;
}

export interface AdminJobDeleteResponse {
  message: string;
  deleted_job_id: string;
  affected_saved_jobs: number;
}

export interface AdminJobExpireOverdueResponse {
  expired_count: number;
  expired_job_ids: string[];
}

export interface AdminJobBulkImportRowError {
  row_index: number;
  title?: string | null;
  error: string;
}

export interface AdminJobBulkImportResponse {
  total_rows: number;
  created_count: number;
  updated_count: number;
  skipped_count: number;
  errors: AdminJobBulkImportRowError[];
}

export interface AdminJobDuplicateMember {
  id: string;
  title: string;
  company: string;
  location?: string | null;
  source: string;
  external_id?: string | null;
  status: string;
  salary_range?: string | null;
  has_salary: boolean;
  skills_count: number;
  description_length: number;
  saved_count: number;
  created_at: string;
}

export interface AdminJobDuplicateGroup {
  match_type: 'canonical_hash' | 'external_id';
  match_key: string;
  jobs: AdminJobDuplicateMember[];
}

export interface AdminJobDuplicateGroupsResponse {
  total_groups: number;
  groups: AdminJobDuplicateGroup[];
}

export interface AdminJobMergeResponse {
  primary_job_id: string;
  merged_count: number;
  migrated_saved_jobs: number;
  deduplicated_saved_jobs: number;
  message: string;
}

// ==============================================================================
// Admin CV Processing & Retry Types (IMP-38)
// ==============================================================================

export type AdminCVStatus = 'UPLOADED' | 'PROCESSING' | 'COMPLETED' | 'FAILED';

export interface AdminCVSummary {
  total: number;
  completed: number;
  failed: number;
  processing: number;
  completed_rate_pct: number;
  avg_duration_ms?: number | null;
}

export interface AdminCVItem {
  id: string;
  user_id: string;
  user_email?: string | null;
  file_name: string;
  file_type: string;
  file_size: number;
  status: AdminCVStatus | string;
  error_code?: string | null;
  error_message?: string | null;
  retry_count: number;
  processing_duration_ms?: number | null;
  created_at: string;
  updated_at: string;
}

export interface AdminCVListResponse {
  summary: AdminCVSummary;
  items: AdminCVItem[];
  total_items: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AdminCVRetryResponse {
  cv: AdminCVItem;
  succeeded: boolean;
  message: string;
}

export interface AdminCVBatchRetryItemResult {
  cv_id: string;
  file_name: string;
  succeeded: boolean;
  status: string;
  error_code?: string | null;
}

export interface AdminCVBatchRetryResponse {
  attempted_count: number;
  succeeded_count: number;
  still_failed_count: number;
  results: AdminCVBatchRetryItemResult[];
  message: string;
}

// ==============================================================================
// Admin AI Telemetry, HITL Analytics & User Feedback Types (IMP-39)
// ==============================================================================

export interface AgentFeedbackResponse {
  log_id: string;
  rating: 'UP' | 'DOWN';
  comment?: string | null;
  feedback_at: string;
  message: string;
}

export interface AIToolCallMetric {
  name: string;
  status: 'ok' | 'error';
  duration_ms: number;
}

export interface AdminAIMetricsSummary {
  total_calls: number;
  success_calls: number;
  interrupted_calls: number;
  error_calls: number;
  error_rate_pct: number;
  total_input_tokens: number;
  total_output_tokens: number;
  total_tokens: number;
  avg_latency_ms: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
}

export interface AdminAIProviderStat {
  provider: string;
  calls: number;
  error_calls: number;
  total_tokens: number;
  avg_latency_ms: number;
}

export interface AdminAIRouteStat {
  route_type: string;
  calls: number;
  avg_latency_ms: number;
}

export interface AdminAIErrorBreakdownItem {
  error_type: string;
  count: number;
}

export interface AdminAIHITLToolStat {
  tool_name: string;
  approved: number;
  cancelled: number;
}

export interface AdminAIHITLAnalytics {
  total_decisions: number;
  approved_count: number;
  cancelled_count: number;
  approval_rate_pct: number;
  by_tool: AdminAIHITLToolStat[];
}

export interface AdminAIFeedbackAnalytics {
  total_feedback: number;
  up_count: number;
  down_count: number;
  satisfaction_rate_pct: number;
}

export interface AdminAIDailyTrendPoint {
  date: string;
  calls: number;
  errors: number;
  total_tokens: number;
  avg_latency_ms: number;
}

export interface AdminAIMetricsResponse {
  window_days: number;
  provider_filter?: string | null;
  generated_at: string;
  summary: AdminAIMetricsSummary;
  by_provider: AdminAIProviderStat[];
  by_route: AdminAIRouteStat[];
  error_breakdown: AdminAIErrorBreakdownItem[];
  hitl_analytics: AdminAIHITLAnalytics;
  feedback_analytics: AdminAIFeedbackAnalytics;
  daily_trends: AdminAIDailyTrendPoint[];
}

export interface AdminAILogItem {
  id: string;
  request_id?: string | null;
  thread_id?: string | null;
  user_id?: string | null;
  user_email?: string | null;
  route_type: string;
  command_or_intent?: string | null;
  llm_provider?: string | null;
  llm_model?: string | null;
  tool_calls: AIToolCallMetric[];
  input_tokens?: number | null;
  output_tokens?: number | null;
  total_tokens?: number | null;
  latency_ms: number;
  status: string;
  error_type?: string | null;
  error_message?: string | null;
  hitl_tool_name?: string | null;
  hitl_decision?: string | null;
  feedback_rating?: 'UP' | 'DOWN' | string | null;
  feedback_comment?: string | null;
  feedback_at?: string | null;
  langsmith_run_url?: string | null;
  created_at: string;
}

export interface AdminAILogListResponse {
  items: AdminAILogItem[];
  total_items: number;
  page: number;
  page_size: number;
  total_pages: number;
}

// ==============================================================================
// Admin AI Monitoring & Telemetry Types (IMP-39)
// ==============================================================================

export interface AIToolCallMetric {
  name: string;
  status: 'ok' | 'error';
  duration_ms: number;
}

export interface AdminAIMetricsSummary {
  total_calls: number;
  success_calls: number;
  interrupted_calls: number;
  error_calls: number;
  error_rate_pct: number;
  total_input_tokens: number;
  total_output_tokens: number;
  total_tokens: number;
  avg_latency_ms: number;
  p50_latency_ms: number;
  p95_latency_ms: number;
}

export interface AdminAIProviderStat {
  provider: string;
  calls: number;
  error_calls: number;
  total_tokens: number;
  avg_latency_ms: number;
}

export interface AdminAIRouteStat {
  route_type: string;
  calls: number;
  avg_latency_ms: number;
}

export interface AdminAIErrorBreakdownItem {
  error_type: string;
  count: number;
}

export interface AdminAIHITLToolStat {
  tool_name: string;
  approved: number;
  cancelled: number;
}

export interface AdminAIHITLAnalytics {
  total_decisions: number;
  approved_count: number;
  cancelled_count: number;
  approval_rate_pct: number;
  by_tool: AdminAIHITLToolStat[];
}

export interface AdminAIFeedbackAnalytics {
  total_feedback: number;
  up_count: number;
  down_count: number;
  satisfaction_rate_pct: number;
}

export interface AdminAIDailyTrendPoint {
  date: string;
  calls: number;
  errors: number;
  total_tokens: number;
  avg_latency_ms: number;
}

export interface AdminAIMetricsResponse {
  window_days: number;
  provider_filter?: string | null;
  generated_at: string;
  summary: AdminAIMetricsSummary;
  by_provider: AdminAIProviderStat[];
  by_route: AdminAIRouteStat[];
  error_breakdown: AdminAIErrorBreakdownItem[];
  hitl_analytics: AdminAIHITLAnalytics;
  feedback_analytics: AdminAIFeedbackAnalytics;
  daily_trends: AdminAIDailyTrendPoint[];
}

export interface AdminAILogItem {
  id: string;
  request_id?: string | null;
  thread_id?: string | null;
  user_id?: string | null;
  user_email?: string | null;
  route_type: string;
  command_or_intent?: string | null;
  llm_provider?: string | null;
  llm_model?: string | null;
  tool_calls: AIToolCallMetric[];
  input_tokens?: number | null;
  output_tokens?: number | null;
  total_tokens?: number | null;
  latency_ms: number;
  status: string;
  error_type?: string | null;
  error_message?: string | null;
  hitl_tool_name?: string | null;
  hitl_decision?: string | null;
  feedback_rating?: 'UP' | 'DOWN' | string | null;
  feedback_comment?: string | null;
  feedback_at?: string | null;
  langsmith_run_url?: string | null;
  created_at: string;
}

export interface AdminAILogListResponse {
  items: AdminAILogItem[];
  total_items: number;
  page: number;
  page_size: number;
  total_pages: number;
}
