import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  ArrowLeft,
  Bell,
  Briefcase,
  FileText,
  LayoutDashboard,
  LogOut,
  Moon,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sun,
  Tag,
  Users,
} from 'lucide-react';
import { Navigate, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { authApi } from '../../services/api';
import { tokenStorage } from '../../services/apiClient';
import type { UserResponse } from '../../types/api';
import { AdminAIMonitoringView } from './AdminAIMonitoringView';
import { AdminCVsView } from './AdminCVsView';
import { AdminDashboardView } from './AdminDashboardView';
import { AdminJobsView } from './AdminJobsView';
import { AdminUsersView } from './AdminUsersView';

type ThemeMode = 'light' | 'dark';
const THEME_KEY = 'jobagent_theme';

interface AdminNavItem {
  key: string;
  label: string;
  to?: string;
  icon: React.ReactNode;
  tier: 'core' | 'advanced';
  soon?: boolean;
}

const ADMIN_NAV_ITEMS: AdminNavItem[] = [
  {
    key: 'dashboard',
    label: 'Tổng quan hệ thống',
    to: '/admin/dashboard',
    icon: <LayoutDashboard size={15} />,
    tier: 'core',
  },
  {
    key: 'users',
    label: 'Quản lý người dùng',
    to: '/admin/users',
    icon: <Users size={15} />,
    tier: 'core',
  },
  {
    key: 'jobs',
    label: 'Quản lý việc làm',
    to: '/admin/jobs',
    icon: <Briefcase size={15} />,
    tier: 'core',
  },
  {
    key: 'cvs',
    label: 'Xử lý CV',
    to: '/admin/cvs',
    icon: <FileText size={15} />,
    tier: 'core',
  },
  {
    key: 'ai',
    label: 'Giám sát Chatbot AI',
    to: '/admin/ai-monitoring',
    icon: <Activity size={15} />,
    tier: 'core',
  },
  {
    key: 'taxonomy',
    label: 'Danh mục kỹ năng',
    icon: <Tag size={15} />,
    tier: 'advanced',
    soon: true,
  },
  {
    key: 'broadcast',
    label: 'Phát thông báo',
    icon: <Bell size={15} />,
    tier: 'advanced',
    soon: true,
  },
  {
    key: 'system',
    label: 'Cấu hình & nhật ký',
    icon: <Settings size={15} />,
    tier: 'advanced',
    soon: true,
  },
];

export const AdminPortalRoot: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const [user, setUser] = useState<UserResponse | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [theme, setTheme] = useState<ThemeMode>(() => {
    const saved = localStorage.getItem(THEME_KEY);
    return saved === 'dark' ? 'dark' : 'light';
  });
  const [toast, setToast] = useState<string | null>(null);

  const pushToast = useCallback((msg: string) => {
    setToast(msg);
    window.setTimeout(() => {
      setToast((prev) => (prev === msg ? null : prev));
    }, 3600);
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  useEffect(() => {
    if (!tokenStorage.getAccess()) {
      setUser(null);
      setCheckingAuth(false);
      return;
    }
    authApi
      .me()
      .then((u) => setUser(u))
      .catch(() => {
        tokenStorage.clear();
        setUser(null);
      })
      .finally(() => setCheckingAuth(false));
  }, []);

  const handleLogout = () => {
    authApi.logout();
    setUser(null);
    navigate('/');
  };

  if (checkingAuth) {
    return (
      <div className="app-shell" style={{ alignItems: 'center', justifyContent: 'center' }}>
        <div className="card" style={{ padding: '20px 28px', fontSize: 13.5, color: 'var(--color-text-secondary)' }}>
          Đang xác thực quyền quản trị...
        </div>
      </div>
    );
  }

  if (!user || user.role !== 'ADMIN') {
    return (
      <div className="app-shell" style={{ alignItems: 'center', justifyContent: 'center', padding: 24 }}>
        <div
          className="card"
          style={{
            maxWidth: 440,
            width: '100%',
            padding: 26,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            textAlign: 'center',
            gap: 12,
          }}
        >
          <span className="overview-icon-box amber" style={{ width: 42, height: 42 }}>
            <ShieldAlert size={20} />
          </span>
          <h1 style={{ margin: 0, fontSize: 18, fontWeight: 700 }}>
            403 — Khu vực chỉ dành cho quản trị viên
          </h1>
          <p style={{ margin: 0, fontSize: 13, color: 'var(--color-text-secondary)', lineHeight: 1.55 }}>
            {!user
              ? 'Bạn cần đăng nhập bằng tài khoản có vai trò quản trị (ADMIN) để truy cập trang này.'
              : `Tài khoản ${user.email} hiện không có quyền quản trị hệ thống.`}
          </p>
          <button type="button" className="btn btn-primary" onClick={() => navigate('/')}>
            <ArrowLeft size={14} />
            Quay lại trang chính
          </button>
        </div>
      </div>
    );
  }

  const pageLabel = location.pathname.includes('/admin/users')
    ? 'Quản lý người dùng'
    : location.pathname.includes('/admin/jobs')
      ? 'Quản lý việc làm'
      : location.pathname.includes('/admin/cvs')
        ? 'Xử lý CV'
        : location.pathname.includes('/admin/ai-monitoring')
          ? 'Giám sát Chatbot AI'
          : 'Tổng quan hệ thống';

  const initials = (user.full_name || user.email).slice(0, 2).toUpperCase();
  const coreItems = ADMIN_NAV_ITEMS.filter((i) => i.tier === 'core');
  const advItems = ADMIN_NAV_ITEMS.filter((i) => i.tier === 'advanced');

  return (
    <div className="app-shell">
      {/* Admin Left Sidebar */}
      <aside className="sidebar admin-sidebar">
        <div className="brand-header">
          <div className="brand-mark">
            <ShieldCheck size={16} />
          </div>
          <div>
            <div className="brand-name">JobAgent Admin</div>
            <div className="brand-sub">Khu vực quản trị hệ thống</div>
          </div>
        </div>

        <nav className="nav-list" aria-label="Điều hướng quản trị">
          <div className="admin-nav-group-label">Quản trị cốt lõi</div>
          {coreItems.map((item) =>
            item.soon || !item.to ? (
              <button
                key={item.key}
                type="button"
                disabled
                className="nav-item admin-nav-item-disabled"
                title="Sẽ triển khai ở bước tiếp theo"
              >
                {item.icon}
                <span>{item.label}</span>
                <span className="admin-soon-pill">Sắp ra mắt</span>
              </button>
            ) : (
              <NavLink
                key={item.key}
                to={item.to}
                className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}
                style={{ textDecoration: 'none' }}
              >
                {item.icon}
                <span>{item.label}</span>
              </NavLink>
            ),
          )}

          <div className="admin-nav-group-label" style={{ marginTop: 8 }}>
            Vận hành nâng cao
          </div>
          {advItems.map((item) => (
            <button
              key={item.key}
              type="button"
              disabled
              className="nav-item admin-nav-item-disabled"
              title="Sẽ triển khai ở giai đoạn vận hành nâng cao"
            >
              {item.icon}
              <span>{item.label}</span>
              <span className="admin-soon-pill">Sắp ra mắt</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            style={{ width: '100%' }}
            onClick={() => navigate('/')}
          >
            <ArrowLeft size={13} />
            Quay lại không gian ứng viên
          </button>

          <div className="theme-toggle-row" role="group" aria-label="Chọn giao diện sáng hoặc tối">
            <button
              type="button"
              className={`theme-btn ${theme === 'light' ? 'active' : ''}`}
              onClick={() => setTheme('light')}
            >
              <Sun size={13} />
              Sáng
            </button>
            <button
              type="button"
              className={`theme-btn ${theme === 'dark' ? 'active' : ''}`}
              onClick={() => setTheme('dark')}
            >
              <Moon size={13} />
              Tối
            </button>
          </div>

          <div className="user-pill">
            <div className="user-avatar">{initials}</div>
            <div className="user-meta">
              <div className="user-name">{user.full_name || 'Quản trị viên'}</div>
              <div className="user-email">{user.email}</div>
            </div>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              style={{ height: 28, padding: '0 6px' }}
              onClick={handleLogout}
              title="Đăng xuất"
              aria-label="Đăng xuất"
            >
              <LogOut size={14} />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Admin Viewport (Chatbot Drawer hidden for wide tables & charts) */}
      <div className="workspace-body">
        <div className="main-column">
          <header className="workspace-header-bar">
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <span style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>Quản trị hệ thống</span>
              <span style={{ fontSize: 12, color: 'var(--color-border-strong)' }}>/</span>
              <strong style={{ fontSize: 13 }}>{pageLabel}</strong>
            </div>
            <span className="badge badge-accent">ADMIN</span>
          </header>

          <main className="main-viewport">
            <Routes>
              <Route path="dashboard" element={<AdminDashboardView />} />
              <Route
                path="users"
                element={<AdminUsersView currentAdmin={user} onNotify={pushToast} />}
              />
              <Route path="jobs" element={<AdminJobsView onNotify={pushToast} />} />
              <Route path="cvs" element={<AdminCVsView onNotify={pushToast} />} />
              <Route path="ai-monitoring" element={<AdminAIMonitoringView />} />
              <Route path="*" element={<Navigate to="/admin/dashboard" replace />} />
            </Routes>
          </main>
        </div>
      </div>

      {toast && (
        <div className="toast-stack" role="status" aria-live="polite">
          <div className="toast-item accent">{toast}</div>
        </div>
      )}
    </div>
  );
};
