import { ChatMessage, PendingAction, ClarifyData, FitAnalysisData } from '../types';
import { apiService } from './api';
import { initialJobs } from './mockData';

const THREAD_KEY = 'jobagent_chat_thread_id';

export function getThreadId(): string {
  let threadId = localStorage.getItem(THREAD_KEY);
  if (!threadId) {
    threadId = 'th_' + Math.random().toString(36).substring(2, 11);
    localStorage.setItem(THREAD_KEY, threadId);
  }
  return threadId;
}

export const agentService = {
  getInitialWelcomeMessage: (): ChatMessage => {
    return {
      id: 'msg_welcome',
      sender: 'assistant',
      content: `Xin chào bạn! Tôi là **JobAgent AI** — Trợ lý nghề nghiệp và tìm việc làm thông minh.
Tôi có thể hỗ trợ bạn:
- 🔍 **Tìm kiếm việc làm** theo tiêu chí hoặc tự động đối chiếu với Candidate Profile.
- 📊 **Đánh giá độ phù hợp (Fit Score)** và **Phân tích lỗ hổng kỹ năng (Skill Gap)** với một JD cụ thể.
- 💾 **Lưu / Bỏ lưu công việc** hoặc **Cập nhật hồ sơ cá nhân** với cơ chế xác nhận an toàn (*Human-in-the-Loop*).

Bạn muốn bắt đầu với yêu cầu nào hôm nay?`,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };
  },

  sendMessage: async (
    userQuery: string,
    onProgress?: (partial: string) => void
  ): Promise<ChatMessage> => {
    const threadId = getThreadId();
    const queryLower = userQuery.toLowerCase().trim();

    // 1. Try real backend API if running
    try {
      const response = await fetch('http://localhost:8000/api/v1/agent/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: userQuery, thread_id: threadId }),
      });

      if (response.ok) {
        const data = await response.json();
        return {
          id: 'msg_' + Date.now(),
          sender: 'assistant',
          content: data.final_answer || data.message || 'Thao tác hoàn tất.',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          pending_action: data.pending_action,
        };
      }
    } catch {
      // Backend not running, proceed to intelligent built-in agent engine
    }

    // 2. Intelligent Simulation Engine covering all 16 MVP Use Cases
    await new Promise(r => setTimeout(r, 600));

    // Case A: Save / Unsave job with ordinal reference (e.g., "lưu job 1", "lưu job thứ 2", "save job #1")
    if (queryLower.includes('lưu job') || queryLower.includes('save job') || queryLower.includes('lưu công việc')) {
      let targetJob = initialJobs[0];
      if (queryLower.includes('2') || queryLower.includes('hai')) targetJob = initialJobs[1];
      if (queryLower.includes('3') || queryLower.includes('ba')) targetJob = initialJobs[2];
      if (queryLower.includes('4') || queryLower.includes('bốn')) targetJob = initialJobs[3];

      const pendingAction: PendingAction = {
        tool_name: 'save_job',
        description: `Lưu công việc **${targetJob.title}** tại **${targetJob.company}** vào danh sách việc làm quan tâm (Shortlist).`,
        args: { job_id: targetJob.id },
      };

      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `Tôi đã tiếp nhận yêu cầu của bạn. Vì đây là thao tác ghi dữ liệu vào tài khoản, hệ thống cần bạn xác nhận trước khi thực hiện:`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        pending_action: pendingAction,
      };
    }

    // Case B: Update Candidate Profile (AG-10) with Programmatic HITL
    if (queryLower.includes('cập nhật hồ sơ') || queryLower.includes('update profile') || queryLower.includes('thêm kỹ năng')) {
      const pendingAction: PendingAction = {
        tool_name: 'update_user_profile_by_id',
        description: `Bổ sung kỹ năng kỹ thuật **Docker, Kubernetes (K8s), Redis** vào danh sách kỹ năng chuyên môn trong Candidate Profile.`,
        args: {
          skills_to_add: ['Docker', 'Kubernetes', 'Redis'],
        },
      };

      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `Tôi đã lập bản thảo cập nhật hồ sơ cá nhân của bạn. Vui lòng kiểm tra và duyệt thay đổi bên dưới:`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        pending_action: pendingAction,
      };
    }

    // Case C: Fit evaluation & Skill Gap analysis (AG-08, AG-09)
    if (queryLower.includes('đánh giá') || queryLower.includes('phù hợp') || queryLower.includes('fit') || queryLower.includes('skill gap')) {
      let targetJob = initialJobs[0];
      if (queryLower.includes('2') || queryLower.includes('momo')) targetJob = initialJobs[1];
      if (queryLower.includes('3') || queryLower.includes('fpt')) targetJob = initialJobs[2];

      const fitData: FitAnalysisData = {
        job_id: targetJob.id,
        job_title: targetJob.title,
        score: 82,
        strengths: [
          'Python & FastAPI: Bạn có 2.5 năm kinh nghiệm thực chiến, khớp hoàn toàn với yêu cầu cốt lõi của JD.',
          'PostgreSQL & Microservices: Lịch sử dự án chứng minh khả năng tối ưu hóa database và thiết kế API chịu tải.',
          'Docker & Containerization: Đã áp dụng thực tế tại VNG.',
        ],
        skill_gaps: [
          'Kubernetes (K8s): JD yêu cầu triển khai cụm cluster, hồ sơ của bạn mới ở mức tìm hiểu cơ bản.',
          'Message Broker (Kafka/RabbitMQ): Cần bổ sung ví dụ thực tế về luồng xử lý streaming message.',
        ],
        advice: `Bạn có tỷ lệ phù hợp rất cao (**82%**). Khuyến nghị: Hãy bổ sung dự án thực hành nhỏ với cụm Minikube và nhấn mạnh kỹ năng Docker trong phần Project trước khi ứng tuyển vị trí này!`,
      };

      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `Dưới đây là kết quả phân tích mức độ phù hợp và lỗ hổng kỹ năng (Skill Gap) giữa hồ sơ của bạn và vị trí **${targetJob.title}** tại **${targetJob.company}**:`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        fit_analysis: fitData,
      };
    }

    // Case D: Ambiguous query requiring clarification (AG-02 Conversational HITL)
    if (queryLower === 'tìm việc' || queryLower === 'find job' || queryLower === 'tìm việc giúp tôi') {
      const clarify: ClarifyData = {
        message: 'Để tìm kiếm việc làm chính xác và tối ưu nhất cho bạn, vui lòng cho tôi biết thêm thông tin sau:',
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

    // Case E: Out-of-domain Guardrail (AG-10b)
    if (queryLower.includes('bài thơ') || queryLower.includes('thời tiết') || queryLower.includes('chơi game')) {
      return {
        id: 'msg_' + Date.now(),
        sender: 'assistant',
        content: `Tôi là trợ lý chuyên sâu về **Tìm kiếm việc làm & Phát triển nghề nghiệp**. 
Rất tiếc tôi không thể hỗ trợ các chủ đề ngoài phạm vi này. Bạn có muốn tôi giúp tìm các cơ hội việc làm Python/Backend phù hợp với hồ sơ của bạn không?`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
    }

    // Case F: Job Search (AG-01)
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

💡 *Gợi ý:* Bạn có thể gõ *"Đánh giá job #1"* để xem độ tương thích, hoặc *"Lưu job #2"* để thêm vào danh sách quan tâm!`,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      referenced_job_ids: matchingJobs.map(j => j.id),
    };
  },

  resumeAction: async (
    action: PendingAction,
    confirmed: boolean
  ): Promise<ChatMessage> => {
    const threadId = getThreadId();

    try {
      const response = await fetch('http://localhost:8000/api/v1/agent/resume', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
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
      // Offline fallback: execute tool locally
    }

    if (confirmed) {
      if (action.tool_name === 'save_job') {
        await apiService.saveJob(action.args.job_id);
        return {
          id: 'msg_' + Date.now(),
          sender: 'assistant',
          content: `✅ **Thành công!** Đã lưu công việc vào danh sách việc làm đã lưu (Shortlist) của bạn. Bạn có thể kiểm tra tại mục *Việc làm đã lưu*.`,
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
};
