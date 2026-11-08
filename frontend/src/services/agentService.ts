import {
  ChatMessage,
  PendingAction,
  ClarifyData,
  FitAnalysisData,
  SkillGapData,
  ComparisonData,
  CVDraftData,
  ChatSession,
  AgentMemoryState,
  LongTermPreferences,
} from '../types';
import { apiService, getToken } from './api';
import { initialJobs } from './mockData';

const API_BASE = (import.meta.env?.VITE_API_URL as string) || 'http://localhost:8000/api/v1';
const THREAD_KEY = 'jobagent_chat_thread_id';
const SESSIONS_STORAGE_KEY = 'jobagent_chat_sessions_v1';
const MEMORY_STORAGE_KEY = 'jobagent_local_memory_prefs';

export function getThreadId(): string {
  let threadId = localStorage.getItem(THREAD_KEY);
  if (!threadId) {
    threadId = 'th_' + Math.random().toString(36).substring(2, 11);
    localStorage.setItem(THREAD_KEY, threadId);
  }
  return threadId;
}

export function setThreadId(id: string): void {
  localStorage.setItem(THREAD_KEY, id);
}

export function resetThreadId(): string {
  const newId = 'th_' + Math.random().toString(36).substring(2, 11);
  localStorage.setItem(THREAD_KEY, newId);
  return newId;
}

export const agentService = {
  getInitialWelcomeMessage: (): ChatMessage => {
    return {
      id: 'msg_welcome',
      sender: 'assistant',
      content: `Xin chào! Tôi là **JobAgent AI** — Trợ lý định hướng nghề nghiệp và tìm việc làm thông minh.
Tôi có thể hỗ trợ bạn:
- **Tìm kiếm việc làm** theo kỹ năng, vị trí hoặc tự động đối chiếu từ hồ sơ cá nhân.
- **Đánh giá mức độ phù hợp** (\`/match\`) và **Phân tích lỗ hổng kỹ năng chi tiết** (\`/gap\`).
- **So sánh đối chiếu đa chiều 2–5 công việc** (\`/compare\`).
- **Tự động may đo bản thảo CV chuẩn ATS** (\`/cv\`).
- **Lưu việc làm** hoặc **Cập nhật hồ sơ** với xác nhận rõ ràng trước khi thực thi.

Gõ lệnh nhanh \`/help\` hoặc nhấn các gợi ý bên dưới để bắt đầu!`,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };
  },

  sendMessage: async (
    userQuery: string,
    onProgress?: (partial: string) => void,
    explicitThreadId?: string
  ): Promise<ChatMessage> => {
    const threadId = explicitThreadId || getThreadId();
    const queryLower = userQuery.toLowerCase().trim();
    const token = getToken();

    // 1. Try real backend agent API
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers['Authorization'] = `Bearer ${token}`;

      const response = await fetch(`${API_BASE}/agent/chat`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ query: userQuery, thread_id: threadId }),
      });

      if (response.ok) {
        const data = await response.json();
        return {
          id: 'msg_' + Date.now(),
          sender: 'assistant',
          content: data.final_answer || 'Đã xử lý yêu cầu thành công.',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          pending_action: data.pending_action,
          clarify_data: data.clarify_data,
          fit_analysis: data.fit_analysis,
          skill_gap_analysis: data.skill_gap_analysis,
          job_comparison: data.job_comparison,
          cv_draft: data.cv_draft,
          referenced_job_ids: data.referenced_job_ids,
        };
      }
    } catch {
      // Backend not running, smoothly transition to simulation
    }

    // 2. Intelligent Simulation Engine (AG-12, AG-13, AG-14, AG-17, AG-18), run if backend is not running
    await new Promise(r => setTimeout(r, 450));

    // Slash Command /help or /?
    if (queryLower === '/help' || queryLower === '/?') {
      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `### Danh sách lệnh nhanh
- \`/search [từ khóa]\`: Tìm việc làm phù hợp theo tiêu chí hoặc kỹ năng.
- \`/match [tên job hoặc số #]\`: Đánh giá mức độ phù hợp và độ tương thích với JD.
- \`/gap [tên job hoặc số #]\`: Phân tích sâu lỗ hổng kỹ năng & lộ trình bổ sung 4 bước.
- \`/compare [job 1, job 2]\`: So sánh đối chiếu 2-5 cơ hội việc làm để chọn vị trí tốt nhất.
- \`/cv [vị trí / yêu cầu]\`: May đo và sinh bản thảo CV chuẩn ATS kèm nút tải file Markdown.
- \`/profile\`: Xem nhanh tóm tắt hồ sơ năng lực hiện tại của bạn.
- \`/saved\`: Xem danh sách các công việc bạn đã lưu.
- \`/clear\`: Làm mới hội thoại.`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
    }

    // Slash Command /clear or /reset
    if (queryLower === '/clear' || queryLower === '/reset') {
      resetThreadId();
      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: '✅ Đã làm mới ngữ cảnh hội thoại và bộ nhớ làm việc. Bạn muốn tìm kiếm hoặc phân tích vị trí nào tiếp theo?',
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
    }

    // Slash Command /profile
    if (queryLower === '/profile' || queryLower === '/me' || queryLower === 'hồ sơ của tôi') {
      const prof = await apiService.getProfile();
      if (!prof) {
        return {
          id: 'msg_' + Date.now(),
          sender: 'assistant',
          content: '⚠️ Bạn chưa đăng nhập. Vui lòng đăng nhập tài khoản để xem thông tin Hồ sơ ứng viên cá nhân của bạn.',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        };
      }
      const skillsStr = prof.skills?.map(s => s.name).join(', ') || 'Chưa cập nhật';
      const rolesStr = prof.target_roles?.join(', ') || 'Chưa có';
      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `### 👤 Hồ sơ ứng viên cá nhân
- **Vị trí mong muốn:** ${rolesStr}
- **Tóm tắt năng lực:** ${prof.summary || 'Chưa cập nhật'}
- **Kỹ năng chuyên môn:** ${skillsStr}
- **Số dự án đã tham gia:** ${prof.projects?.length || 0} dự án
- **Kinh nghiệm làm việc:** ${prof.experiences?.length || 0} mốc kinh nghiệm

💡 *Bạn có thể gõ \`/cv\` để sinh bản thảo CV cá nhân hoàn chỉnh dựa trên hồ sơ này.*`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
    }

    // Slash Command /saved
    if (queryLower === '/saved' || queryLower.includes('danh sách lưu')) {
      const token = getToken();
      if (!token) {
        return {
          id: 'msg_' + Date.now(),
          sender: 'assistant',
          content: '⚠️ Bạn chưa đăng nhập. Vui lòng đăng nhập tài khoản để xem danh sách việc làm đã lưu của bạn.',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        };
      }
      const savedJobs = await apiService.getSavedJobs();
      if (savedJobs.length === 0) {
        return {
          id: 'msg_' + Date.now(),
          sender: 'assistant',
          content: 'Bạn chưa lưu công việc nào. Bạn có thể gõ `Tìm việc làm Backend` để khám phá các cơ hội tốt và lưu lại!',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        };
      }
      const listStr = savedJobs.map((s, idx) => `${idx + 1}. **${s.job.title}** — ${s.job.company} (${s.job.location})`).join('\n');
      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `### 💾 Danh sách việc làm đã lưu:\n${listStr}\n\n💡 *Gõ \`/compare\` để so sánh nhanh các công việc này.*`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
    }

    // AG-17: CV Draft Generation (/cv or request to generate CV)
    if (queryLower.startsWith('/cv') || queryLower.includes('sinh cv') || queryLower.includes('viết cv') || queryLower.includes('tạo cv')) {
      let targetJob = initialJobs[0];
      if (queryLower.includes('2') || queryLower.includes('momo')) targetJob = initialJobs[1];
      if (queryLower.includes('3') || queryLower.includes('fpt')) targetJob = initialJobs[2];

      const inputDescription = queryLower.startsWith('/cv') ? userQuery.substring(3).trim() : userQuery;
      const cvDraft = await apiService.generateCVDraft(targetJob.id, inputDescription);

      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `📄 **Đã tạo thành công bản thảo CV chuẩn ATS:** \`${cvDraft.title}\`\n\nNội dung đã được căn chỉnh tối ưu theo từ khóa cốt lõi của công việc. Bạn có thể xem trước, sao chép định dạng Markdown hoặc tải file về máy bên dưới:`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        cv_draft: cvDraft,
      };
    }

    // AG-13: Deep Skill Gap Analysis (/gap or analyze gap)
    if (queryLower.startsWith('/gap') || queryLower.includes('lỗ hổng') || queryLower.includes('skill gap') || queryLower.includes('thiếu kỹ năng')) {
      let targetJob = initialJobs[0];
      if (queryLower.includes('2') || queryLower.includes('momo')) targetJob = initialJobs[1];
      if (queryLower.includes('3') || queryLower.includes('fpt')) targetJob = initialJobs[2];

      const gapData = await apiService.analyzeSkillGap(targetJob.id);
      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `Dưới đây là bảng phân tích lỗ hổng kỹ năng chuyên sâu cho vị trí **${targetJob.title}** tại **${targetJob.company}**:`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        skill_gap_analysis: gapData,
      };
    }

    // AG-14: Multi-Job Comparison (/compare or compare jobs)
    if (queryLower.startsWith('/compare') || queryLower.includes('so sánh') || queryLower.includes('compare')) {
      const jobIds = [initialJobs[0].id, initialJobs[1].id];
      const comparisonData = await apiService.compareJobs(jobIds);
      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `Dưới đây là bảng so sánh đối chiếu đa chiều giữa các cơ hội việc làm:`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        job_comparison: comparisonData,
      };
    }

    // AG-12: Match Analysis (/match or evaluate job)
    if (queryLower.startsWith('/match') || queryLower.includes('đánh giá') || queryLower.includes('phù hợp') || queryLower.includes('fit score')) {
      let targetJob = initialJobs[0];
      if (queryLower.includes('2') || queryLower.includes('momo')) targetJob = initialJobs[1];
      if (queryLower.includes('3') || queryLower.includes('fpt')) targetJob = initialJobs[2];

      const fitData = await apiService.analyzeMatch(targetJob.id);
      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `Kết quả đánh giá độ phù hợp với vị trí **${targetJob.title}** tại **${targetJob.company}**:`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        fit_analysis: fitData,
      };
    }

    // Save job with confirmation
    if (queryLower.includes('lưu job') || queryLower.includes('save job') || queryLower.includes('lưu công việc')) {
      let targetJob = initialJobs[0];
      if (queryLower.includes('2') || queryLower.includes('hai')) targetJob = initialJobs[1];
      if (queryLower.includes('3') || queryLower.includes('ba')) targetJob = initialJobs[2];

      const pendingAction: PendingAction = {
        tool_name: 'save_job',
        description: `Lưu công việc **${targetJob.title}** tại **${targetJob.company}** vào danh sách việc làm quan tâm.`,
        args: { job_id: targetJob.id },
      };

      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `Tôi đã tiếp nhận yêu cầu. Vì đây là thao tác cập nhật dữ liệu tài khoản, vui lòng xác nhận trước khi thực hiện:`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        pending_action: pendingAction,
      };
    }

    // Update Profile with confirmation
    if (queryLower.includes('cập nhật hồ sơ') || queryLower.includes('update profile') || queryLower.includes('thêm kỹ năng')) {
      const pendingAction: PendingAction = {
        tool_name: 'update_user_profile_by_id',
        description: `Bổ sung kỹ năng **Docker, Kubernetes (K8s), Redis** vào danh sách kỹ năng chuyên môn trong hồ sơ ứng viên.`,
        args: {
          skills_to_add: ['Docker', 'Kubernetes', 'Redis'],
        },
      };

      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `Tôi đã soạn nội dung cập nhật hồ sơ cá nhân. Vui lòng kiểm tra và duyệt thay đổi bên dưới:`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        pending_action: pendingAction,
      };
    }

    // Ambiguous query requiring clarification
    if (queryLower === 'tìm việc' || queryLower === 'find job' || queryLower === 'tìm việc giúp tôi') {
      const clarify: ClarifyData = {
        message: 'Để tìm việc làm chính xác và tối ưu nhất cho bạn, vui lòng cho tôi biết thêm thông tin sau:',
        missing_fields: ['Địa điểm mong muốn (Hà Nội, TP.HCM, Remote)', 'Cấp độ kinh nghiệm (Intern, Fresher, Junior, Mid)'],
      };

      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: 'Yêu cầu của bạn cần thêm một số thông tin chi tiết để lọc kết quả phù hợp:',
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        clarify_data: clarify,
      };
    }

    // Out-of-domain Guardrail
    if (queryLower.includes('bài thơ') || queryLower.includes('thời tiết') || queryLower.includes('chơi game')) {
      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `Tôi là trợ lý chuyên sâu về **Tìm kiếm việc làm & Phát triển sự nghiệp**. Rất tiếc tôi không thể hỗ trợ các chủ đề ngoài phạm vi này. Bạn có muốn tôi hỗ trợ tìm kiếm việc làm hay phân tích CV không?`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
    }

    // Default: Job Search (AG-01)
    const matchingJobs = initialJobs.slice(0, 3);
    return {
      id: 'msg_' + Date.now(),
      sender: 'assistant',
      content: `Dựa trên yêu cầu của bạn, tôi tìm thấy **3 vị trí công việc nổi bật** phù hợp:

1. **#1: ${matchingJobs[0].title}** — ${matchingJobs[0].company} (${matchingJobs[0].location})
   - Mức lương: 25M - 42M VND
   - Kỹ năng chính: ${matchingJobs[0].required_skills.join(', ')}

2. **#2: ${matchingJobs[1].title}** — ${matchingJobs[1].company} (${matchingJobs[1].location})
   - Mức lương: 20M - 32M VND (Làm việc Remote)
   - Kỹ năng chính: ${matchingJobs[1].required_skills.join(', ')}

3. **#3: ${matchingJobs[2].title}** — ${matchingJobs[2].company} (${matchingJobs[2].location})
   - Mức lương: 16M - 24M VND
   - Kỹ năng chính: ${matchingJobs[2].required_skills.join(', ')}

 *Gợi ý lệnh nhanh:*
- Gõ \`/match #1\` để đánh giá độ phù hợp.
- Gõ \`/gap #1\` để xem phân tích lỗ hổng kỹ năng và kế hoạch học tập.
- Gõ \`/compare 1, 2\` để so sánh 2 vị trí này.
- Gõ \`/cv\` để sinh bản thảo CV cho vị trí #1.`,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      referenced_job_ids: matchingJobs.map(j => j.id),
    };
  },

  resumeAction: async (
    action: PendingAction,
    confirmed: boolean
  ): Promise<ChatMessage> => {
    const threadId = getThreadId();
    const token = getToken();

    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers['Authorization'] = `Bearer ${token}`;

      const response = await fetch(`${API_BASE}/agent/resume`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ thread_id: threadId, resume_value: confirmed }),
      });
      if (response.ok) {
        const data = await response.json();
        return {
          id: 'msg_' + Date.now(),
          sender: 'assistant',
          content: data.final_answer || (confirmed ? 'Thao tác đã được thực thi thành công!' : 'Đã hủy bỏ thao tác.'),
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        };
      }
    } catch {
      // Offline fallback
    }

    if (confirmed) {
      if (action.tool_name === 'save_job') {
        await apiService.saveJob(action.args.job_id);
        return {
          id: 'msg_' + Date.now(),
          sender: 'assistant',
          content: `✅ **Thành công!** Đã lưu công việc vào danh sách việc làm đã lưu. Bạn có thể kiểm tra tại mục *Việc làm đã lưu*.`,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        };
      }

      if (action.tool_name === 'update_user_profile_by_id') {
        await apiService.updateProfile({
          skills: [
            ...initialJobs[0].required_skills.map(s => ({ name: s, level: 'INTERMEDIATE' as const, years: 1 })),
          ],
        });
        return {
          id: 'msg_' + Date.now(),
          sender: 'assistant',
          content: `✅ **Thành công!** Đã cập nhật các kỹ năng mới vào Candidate Profile của bạn.`,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        };
      }

      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `✅ Đã hoàn tất thực thi tác vụ: \`${action.description}\`.`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
    } else {
      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `❌ **Đã hủy bỏ:** Thao tác đã được hủy bỏ theo yêu cầu của bạn. Không có bất kỳ thay đổi nào trong cơ sở dữ liệu.`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
    }
  },

  // =========================================================================
  // CHAT SESSIONS MANAGEMENT (Multi-thread Support)
  // =========================================================================
  getSessions: (): ChatSession[] => {
    try {
      const raw = localStorage.getItem(SESSIONS_STORAGE_KEY);
      if (raw) {
        const parsed: ChatSession[] = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed.length > 0) {
          return parsed;
        }
      }
    } catch {
      // Fallback
    }

    // Default initial session
    const currentId = getThreadId();
    const initialSession: ChatSession = {
      id: currentId,
      title: 'Hội thoại chính',
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
      messages: [agentService.getInitialWelcomeMessage()],
    };
    localStorage.setItem(SESSIONS_STORAGE_KEY, JSON.stringify([initialSession]));
    return [initialSession];
  },

  saveSessions: (sessions: ChatSession[]): void => {
    try {
      localStorage.setItem(SESSIONS_STORAGE_KEY, JSON.stringify(sessions));
    } catch {
      // Ignore quota errors
    }
  },

  createNewSession: (title?: string): ChatSession => {
    const newId = resetThreadId();
    const sessions = agentService.getSessions();
    const sessionCount = sessions.length + 1;
    const newSession: ChatSession = {
      id: newId,
      title: title || `Phiên tìm việc #${sessionCount}`,
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
      messages: [agentService.getInitialWelcomeMessage()],
    };
    const updated = [newSession, ...sessions];
    agentService.saveSessions(updated);
    setThreadId(newId);
    return newSession;
  },

  deleteSession: (sessionId: string): ChatSession[] => {
    const sessions = agentService.getSessions().filter(s => s.id !== sessionId);
    if (sessions.length === 0) {
      const fresh = agentService.createNewSession();
      return [fresh];
    }
    agentService.saveSessions(sessions);
    if (getThreadId() === sessionId) {
      setThreadId(sessions[0].id);
    }
    return sessions;
  },

  // =========================================================================
  // MULTI-TIER MEMORY MANAGEMENT (Short-term & Long-term)
  // =========================================================================
  getMemory: async (threadId?: string): Promise<AgentMemoryState> => {
    const activeThread = threadId || getThreadId();
    const token = getToken();

    try {
      const headers: Record<string, string> = {};
      if (token) headers['Authorization'] = `Bearer ${token}`;

      const res = await fetch(`${API_BASE}/agent/memory?thread_id=${activeThread}`, { headers });
      if (res.ok) {
        return await res.json();
      }
    } catch {
      // Fallback to client simulated memory
    }

    // Client-side fallback state
    let localPrefs: LongTermPreferences = {
      target_roles: ['Backend Developer', 'AI Engineer'],
      preferred_skills: ['Python', 'FastAPI', 'React', 'Docker'],
      preferred_locations: ['Hà Nội', 'Remote'],
      workplace_type: 'Remote',
      min_salary: 25000000,
      career_notes: ['Ưu tiên công ty Product', 'Thích làm việc linh hoạt'],
    };

    try {
      const saved = localStorage.getItem(MEMORY_STORAGE_KEY);
      if (saved) localPrefs = JSON.parse(saved);
    } catch {
      // Keep defaults
    }

    return {
      user_id: '550e8400-e29b-41d4-a716-446655440000',
      short_term: {
        thread_id: activeThread,
        window_size: 6,
        max_token_budget: 3000,
        active_turns_count: 4,
        estimated_tokens: 420,
        session_summary: 'Người dùng đang tìm kiếm cơ hội Senior Backend / AI Engineer tại Hà Nội hoặc Remote.',
      },
      long_term: {
        preferences: localPrefs,
        episodic_events: [
          {
            type: 'fit_analysis',
            summary: 'Đã phân tích độ phù hợp với vị trí Senior Backend Engineer',
            timestamp: new Date().toISOString(),
          },
          {
            type: 'saved_job',
            summary: 'Đã lưu việc làm Python Developer tại FPT Software',
            timestamp: new Date().toISOString(),
          },
        ],
        memory_block: `- Vị trí mục tiêu: ${localPrefs.target_roles?.join(', ')}\n- Kỹ năng cốt lõi: ${localPrefs.preferred_skills?.join(', ')}\n- Địa điểm: ${localPrefs.preferred_locations?.join(', ')} | Hình thức: ${localPrefs.workplace_type}\n- Mức lương kỳ vọng: >= ${(localPrefs.min_salary || 0) / 1000000} triệu VND`,
      },
    };
  },

  updatePreferences: async (prefs: Partial<LongTermPreferences>): Promise<LongTermPreferences> => {
    const token = getToken();

    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers['Authorization'] = `Bearer ${token}`;

      const res = await fetch(`${API_BASE}/agent/memory/preferences`, {
        method: 'POST',
        headers,
        body: JSON.stringify(prefs),
      });
      if (res.ok) {
        const data = await res.json();
        return data.preferences;
      }
    } catch {
      // Fallback
    }

    // Save locally
    try {
      const current = localStorage.getItem(MEMORY_STORAGE_KEY);
      const obj = current ? JSON.parse(current) : {};
      const merged = { ...obj, ...prefs };
      localStorage.setItem(MEMORY_STORAGE_KEY, JSON.stringify(merged));
      return merged;
    } catch {
      return prefs as LongTermPreferences;
    }
  },

  clearMemory: async (scope: 'all' | 'short_term' | 'long_term' = 'long_term', threadId?: string): Promise<void> => {
    const activeThread = threadId || getThreadId();
    const token = getToken();

    try {
      const headers: Record<string, string> = {};
      if (token) headers['Authorization'] = `Bearer ${token}`;

      await fetch(`${API_BASE}/agent/memory?scope=${scope}&thread_id=${activeThread}`, {
        method: 'DELETE',
        headers,
      });
    } catch {
      // Fallback
    }

    if (scope === 'all' || scope === 'long_term') {
      localStorage.removeItem(MEMORY_STORAGE_KEY);
    }
  },
};
