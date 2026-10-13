import React from 'react';
import { useApp } from '../../context/AppContext';
import { useAuth } from '../../context/AuthContext';
import { Search, Sun, Moon, Sparkles, Bell } from 'lucide-react';

export const Header: React.FC = () => {
  const { theme, toggleTheme, setIsAIDrawerOpen, isAIDrawerOpen, jobFilter, setJobFilter, searchJobs, setActiveTab } = useApp();
  const { user } = useAuth();

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setActiveTab('jobs');
    searchJobs();
  };

  return (
    <header className="top-header">
      <form onSubmit={handleSearchSubmit} className="header-search">
        <Search size={18} className="header-search-icon" />
        <input
          type="text"
          placeholder="Tìm vị trí, kỹ năng (Python, DevOps, Fresher...)"
          value={jobFilter.query || ''}
          onChange={e => setJobFilter(prev => ({ ...prev, query: e.target.value }))}
        />
      </form>

      <div className="header-actions">
        {/* Quick AI Trigger Button */}
        <button
          className="btn btn-hitl btn-sm"
          onClick={() => setIsAIDrawerOpen(!isAIDrawerOpen)}
          title="Mở Trợ lý Nghề nghiệp AI"
        >
          <Sparkles size={16} />
          <span>Hỏi AI</span>
        </button>

        {/* Theme Toggle Button */}
        <button
          className="btn btn-secondary btn-icon-only"
          onClick={toggleTheme}
          title={theme === 'dark' ? 'Chuyển sang Chế độ sáng' : 'Chuyển sang Chế độ tối'}
        >
          {theme === 'dark' ? <Sun size={18} color="#F59E0B" /> : <Moon size={18} color="#6366F1" />}
        </button>

        {/* Notification bell */}
        <button className="btn btn-secondary btn-icon-only" title="Thông báo hệ thống">
          <Bell size={18} />
        </button>

        {/* User Avatar & Name */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginLeft: 8 }}>
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 'var(--radius-full)',
              background: 'linear-gradient(135deg, var(--primary), var(--hitl-accent))',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#fff',
              fontWeight: 700,
              fontSize: '0.9rem',
            }}
          >
            {user?.full_name ? user.full_name.charAt(0).toUpperCase() : 'H'}
          </div>
          <div style={{ display: 'flex', flexDirection: 'column' }}>
            <span style={{ fontSize: '0.88rem', fontWeight: 600, color: 'var(--text-main)', lineHeight: 1.2 }}>
              {user?.full_name || 'Trần Hải'}
            </span>
            <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
              {user?.email || 'hai.tran@example.com'}
            </span>
          </div>
        </div>
      </div>
    </header>
  );
};
