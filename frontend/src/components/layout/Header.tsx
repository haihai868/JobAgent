import React from 'react';
import { useApp } from '../../context/AppContext';
import { useAuth } from '../../context/AuthContext';
import { Search, Sun, Moon, Compass, Bell, LogIn, UserPlus, LogOut } from 'lucide-react';
import { NotificationDropdown } from '../notifications/NotificationDropdown';

export const Header: React.FC = () => {
  const {
    theme,
    toggleTheme,
    setIsAIDrawerOpen,
    isAIDrawerOpen,
    jobFilter,
    setJobFilter,
    searchJobs,
    setActiveTab,
    addToast,
    refreshProfile,
    refreshCVs,
    refreshSavedJobs,
    unreadNotificationCount,
    isNotificationOpen,
    setIsNotificationOpen,
    refreshNotifications,
  } = useApp();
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

  const handleBellClick = () => {
    if (!isAuthenticated) {
      addToast('Vui lòng đăng nhập để xem thông báo cá nhân.', 'info');
      openAuthModal('login');
      return;
    }
    const nextState = !isNotificationOpen;
    setIsNotificationOpen(nextState);
    if (nextState) {
      refreshNotifications();
    }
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
          className="btn btn-secondary btn-sm"
          onClick={() => setIsAIDrawerOpen(!isAIDrawerOpen)}
          title="Mở chatbot AI"
          style={{ display: 'flex', alignItems: 'center', gap: 6 }}
        >
          <Compass size={15} color="var(--primary)" />
          <span>Chatbot AI</span>
        </button>

        {/* Theme Toggle Button */}
        <button
          className="btn btn-secondary btn-icon-only"
          onClick={toggleTheme}
          title={theme === 'dark' ? 'Chuyển sang Chế độ sáng' : 'Chuyển sang Chế độ tối'}
        >
          {theme === 'dark' ? <Sun size={18} color="#F59E0B" /> : <Moon size={18} color="#6366F1" />}
        </button>

        {/* Notification bell & Dropdown */}
        <div style={{ position: 'relative' }}>
          <button
            className="btn btn-secondary btn-icon-only"
            onClick={handleBellClick}
            title={isAuthenticated ? 'Thông báo của bạn' : 'Đăng nhập để xem thông báo'}
            style={{ position: 'relative' }}
          >
            <Bell size={18} />
            {isAuthenticated && unreadNotificationCount > 0 && (
              <span
                style={{
                  position: 'absolute',
                  top: -4,
                  right: -4,
                  minWidth: 18,
                  height: 18,
                  borderRadius: 'var(--radius-full)',
                  backgroundColor: 'var(--danger)',
                  color: '#fff',
                  fontSize: '0.68rem',
                  fontWeight: 700,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  padding: '0 4px',
                  border: '2px solid var(--bg-surface)',
                  boxShadow: '0 2px 6px rgba(239, 68, 68, 0.45)',
                  animation: 'pulse 2s infinite',
                }}
              >
                {unreadNotificationCount > 99 ? '99+' : unreadNotificationCount}
              </span>
            )}
          </button>

          {isNotificationOpen && (
            <NotificationDropdown onClose={() => setIsNotificationOpen(false)} />
          )}
        </div>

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
