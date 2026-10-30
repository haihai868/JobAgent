import React from 'react';
import { useApp } from '../../context/AppContext';
import { useAuth } from '../../context/AuthContext';
import { Search, Sun, Moon, Sparkles, Bell, LogIn, UserPlus, LogOut } from 'lucide-react';

export const Header: React.FC = () => {
  const { theme, toggleTheme, setIsAIDrawerOpen, isAIDrawerOpen, jobFilter, setJobFilter, searchJobs, setActiveTab, addToast, refreshProfile, refreshCVs, refreshSavedJobs } = useApp();
  const { user, isAuthenticated, openAuthModal, logout } = useAuth();

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setActiveTab('jobs');
    searchJobs();
  };

  const handleLogout = async () => {
    await logout();
    await Promise.all([refreshProfile(), refreshCVs(), refreshSavedJobs()]);
    addToast('Đã đăng xuất tài khoản thành công.', 'info');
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

        {/* User Auth Section */}
        {isAuthenticated && user ? (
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
              {user.full_name ? user.full_name.charAt(0).toUpperCase() : user.email.charAt(0).toUpperCase()}
            </div>
            <div style={{ display: 'flex', flexDirection: 'column' }}>
              <span style={{ fontSize: '0.88rem', fontWeight: 600, color: 'var(--text-main)', lineHeight: 1.2 }}>
                {user.full_name || user.email.split('@')[0]}
              </span>
              <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                {user.email}
              </span>
            </div>
            <button
              className="btn btn-secondary btn-icon-only btn-sm"
              onClick={handleLogout}
              title="Đăng xuất"
              style={{ marginLeft: 4 }}
            >
              <LogOut size={15} color="var(--danger)" />
            </button>
          </div>
        ) : (
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginLeft: 8 }}>
            <button
              className="btn btn-secondary btn-sm"
              onClick={() => openAuthModal('login')}
              style={{ display: 'flex', alignItems: 'center', gap: 6 }}
            >
              <LogIn size={15} />
              <span>Đăng nhập</span>
            </button>
            <button
              className="btn btn-primary btn-sm"
              onClick={() => openAuthModal('register')}
              style={{ display: 'flex', alignItems: 'center', gap: 6 }}
            >
              <UserPlus size={15} />
              <span>Đăng ký</span>
            </button>
          </div>
        )}
      </div>
    </header>
  );
};
