import React from 'react';
import { useApp, NavTab } from '../../context/AppContext';
import {
  LayoutDashboard,
  FileText,
  UserCheck,
  Briefcase,
  Bookmark,
  Sparkles,
  Bot,
  FileCode,
  DollarSign,
  Layers,
} from 'lucide-react';

export const Sidebar: React.FC = () => {
  const { activeTab, setActiveTab, cvs, savedJobs, setIsAIDrawerOpen } = useApp();

  const handleNavClick = (tab: NavTab) => {
    setActiveTab(tab);
    if (tab === 'assistant') {
      setIsAIDrawerOpen(true);
    }
  };

  return (
    <aside className="sidebar">
      {/* Brand Header */}
      <div className="sidebar-header">
        <div className="brand-badge">
          <Bot size={22} />
        </div>
        <div>
          <div className="brand-title">JobAgent AI</div>
          <div style={{ fontSize: '0.72rem', color: 'var(--text-dim)', fontWeight: 500 }}>
            Career & Job Search Assistant
          </div>
        </div>
      </div>

      {/* Navigation List */}
      <nav className="sidebar-nav">
        <div className="nav-section-title">Chức năng chính</div>

        <button
          className={`nav-item ${activeTab === 'dashboard' ? 'active' : ''}`}
          onClick={() => handleNavClick('dashboard')}
        >
          <LayoutDashboard size={18} />
          <span>Tổng quan</span>
        </button>

        <button
          className={`nav-item ${activeTab === 'cvs' ? 'active' : ''}`}
          onClick={() => handleNavClick('cvs')}
        >
          <FileText size={18} />
          <span>Quản lý CV</span>
          {cvs.length > 0 && <span className="badge badge-info">{cvs.length}</span>}
        </button>

        <button
          className={`nav-item ${activeTab === 'profile' ? 'active' : ''}`}
          onClick={() => handleNavClick('profile')}
        >
          <UserCheck size={18} />
          <span>Hồ sơ ứng viên</span>
        </button>

        <button
          className={`nav-item ${activeTab === 'jobs' ? 'active' : ''}`}
          onClick={() => handleNavClick('jobs')}
        >
          <Briefcase size={18} />
          <span>Tìm việc làm</span>
        </button>

        <button
          className={`nav-item ${activeTab === 'saved_jobs' ? 'active' : ''}`}
          onClick={() => handleNavClick('saved_jobs')}
        >
          <Bookmark size={18} />
          <span>Việc làm đã lưu</span>
          {savedJobs.length > 0 && <span className="badge badge-primary">{savedJobs.length}</span>}
        </button>

        <button
          className={`nav-item ${activeTab === 'assistant' ? 'active' : ''}`}
          onClick={() => handleNavClick('assistant')}
        >
          <Sparkles size={18} color="var(--hitl-border)" />
          <span style={{ color: 'var(--hitl-border)', fontWeight: 600 }}>Trợ lý AI</span>
        </button>

        {/* Upcoming Features Section */}
        <div className="nav-section-title" style={{ marginTop: 16 }}>
          Tính năng sắp ra mắt
        </div>

        <div
          className="nav-item"
          style={{ opacity: 0.65, cursor: 'help' }}
          title="Giả lập phỏng vấn kỹ thuật và văn hóa với AI"
        >
          <Bot size={18} />
          <span>Phỏng vấn thử AI</span>
          <span className="badge" style={{ background: 'rgba(255,255,255,0.06)', color: 'var(--text-dim)', fontSize: '0.65rem' }}>
            Sắp ra mắt
          </span>
        </div>

        <div
          className="nav-item"
          style={{ opacity: 0.65, cursor: 'help' }}
          title="Tự động tạo thư ứng tuyển và tối ưu CV theo từng công việc"
        >
          <FileCode size={18} />
          <span>Tự động nộp đơn</span>
          <span className="badge" style={{ background: 'rgba(255,255,255,0.06)', color: 'var(--text-dim)', fontSize: '0.65rem' }}>
            Sắp ra mắt
          </span>
        </div>

        <div
          className="nav-item"
          style={{ opacity: 0.65, cursor: 'help' }}
          title="Hướng dẫn đàm phán mức lương dựa trên dữ liệu thị trường"
        >
          <DollarSign size={18} />
          <span>Cố vấn lương</span>
          <span className="badge" style={{ background: 'rgba(255,255,255,0.06)', color: 'var(--text-dim)', fontSize: '0.65rem' }}>
            Sắp ra mắt
          </span>
        </div>
      </nav>

      {/* Bottom Status Card */}
      <div style={{ padding: 16, borderTop: '1px solid var(--border-color)', background: 'var(--bg-surface)' }}>
        <div
          style={{
            padding: 12,
            background: 'var(--bg-surface-elevated)',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--border-color)',
            display: 'flex',
            alignItems: 'center',
            gap: 10,
          }}
        >
          <div
            style={{
              width: 8,
              height: 8,
              borderRadius: '50%',
              background: 'var(--success)',
              boxShadow: '0 0 8px var(--success)',
            }}
          />
          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
            Hệ thống: <strong style={{ color: 'var(--text-main)' }}>Trực tuyến</strong>
          </div>
        </div>
      </div>
    </aside>
  );
};
