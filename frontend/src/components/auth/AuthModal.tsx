import React, { useState } from 'react';
import { UserCheck, X } from 'lucide-react';
import { authApi } from '../../services/api';
import { ApiError } from '../../services/apiClient';
import type { UserResponse } from '../../types/api';

interface DemoPersona {
  email: string;
  password: string;
  name: string;
  role: string;
  tags: string;
}

const DEMO_PERSONAS: DemoPersona[] = [
  {
    email: 'senior.backend@jobagent.demo',
    password: 'DemoPass123!',
    name: 'Nguyễn Minh Tuấn',
    role: 'Senior Backend & AI',
    tags: 'Python · FastAPI · LangGraph · K8s',
  },
  {
    email: 'junior.python@jobagent.demo',
    password: 'DemoPass123!',
    name: 'Trần Thị Lan',
    role: 'Junior Python (Gap)',
    tags: 'Python · MySQL · JS · REST API',
  },
  {
    email: 'frontend.react@jobagent.demo',
    password: 'DemoPass123!',
    name: 'Lê Hoàng Nam',
    role: 'Frontend React / TS',
    tags: 'TypeScript · React · Next.js · Tailwind',
  },
  {
    email: 'ai.ml@jobagent.demo',
    password: 'DemoPass123!',
    name: 'Phạm Thu Hà',
    role: 'AI / ML Engineer',
    tags: 'Python · PyTorch · RAG · LangGraph',
  },
];

interface AuthModalProps {
  isOpen: boolean;
  onClose: () => void;
  onAuthenticated: (user: UserResponse) => void;
}

export const AuthModal: React.FC<AuthModalProps> = ({
  isOpen,
  onClose,
  onAuthenticated,
}) => {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const user =
        mode === 'login'
          ? await authApi.login(email.trim(), password)
          : await authApi.register(email.trim(), password, fullName.trim());
      onAuthenticated(user);
      onClose();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : 'Không thể kết nối máy chủ xác thực. Vui lòng thử lại.',
      );
    } finally {
      setLoading(false);
    }
  };

  const handleDemoLogin = async (persona: DemoPersona) => {
    setError(null);
    setEmail(persona.email);
    setPassword(persona.password);
    setLoading(true);
    try {
      const user = await authApi.login(persona.email, persona.password);
      onAuthenticated(user);
      onClose();
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : 'Không thể đăng nhập tài khoản mẫu. Hãy kiểm tra backend đã khởi động.',
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="overlay-backdrop" onClick={onClose}>
      <div className="modal-box" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <div>
            <h2 style={{ margin: 0, fontSize: 18, fontWeight: 700 }}>
              {mode === 'login' ? 'Đăng nhập tài khoản' : 'Tạo tài khoản mới'}
            </h2>
            <p style={{ margin: '4px 0 0', fontSize: 13, color: 'var(--color-text-secondary)' }}>
              {mode === 'login'
                ? 'Đồng bộ hồ sơ năng lực, CV và danh sách việc làm đã lưu của bạn.'
                : 'Khởi tạo không gian tìm việc và hồ sơ năng lực riêng biệt.'}
            </p>
          </div>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={onClose}
            aria-label="Đóng"
          >
            <X size={16} />
          </button>
        </div>

        <div className="theme-toggle-row">
          <button
            type="button"
            className={`theme-btn ${mode === 'login' ? 'active' : ''}`}
            onClick={() => {
              setMode('login');
              setError(null);
            }}
          >
            Đăng nhập
          </button>
          <button
            type="button"
            className={`theme-btn ${mode === 'register' ? 'active' : ''}`}
            onClick={() => {
              setMode('register');
              setError(null);
            }}
          >
            Đăng ký
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {mode === 'register' && (
            <label style={{ display: 'flex', flexDirection: 'column', gap: 5, fontSize: 12, fontWeight: 500 }}>
              Họ và tên
              <input
                className="input"
                type="text"
                placeholder="Trần Văn Hải"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
            </label>
          )}

          <label style={{ display: 'flex', flexDirection: 'column', gap: 5, fontSize: 12, fontWeight: 500 }}>
            Email
            <input
              className="input"
              type="email"
              required
              placeholder="ban@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>

          <label style={{ display: 'flex', flexDirection: 'column', gap: 5, fontSize: 12, fontWeight: 500 }}>
            Mật khẩu
            <input
              className="input"
              type="password"
              required
              minLength={6}
              placeholder="Tối thiểu 6 ký tự"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>

          {error && (
            <div
              style={{
                padding: '9px 12px',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--color-muted-alert-bg)',
                border: '1px solid var(--color-border-strong)',
                fontSize: 12,
                color: 'var(--color-text-primary)',
              }}
            >
              {error}
            </div>
          )}

          <button type="submit" className="btn btn-primary" disabled={loading} style={{ marginTop: 4 }}>
            {loading
              ? 'Đang xử lý...'
              : mode === 'login'
                ? 'Đăng nhập với email'
                : 'Đăng ký và bắt đầu'}
          </button>
        </form>

        {mode === 'login' && (
          <div className="demo-personas-section">
            <div className="demo-personas-header">
              <UserCheck size={13} />
              <span>Đăng nhập nhanh tài khoản mẫu (có sẵn hồ sơ)</span>
            </div>
            <div className="demo-personas-grid">
              {DEMO_PERSONAS.map((persona) => (
                <button
                  key={persona.email}
                  type="button"
                  className="demo-persona-btn"
                  disabled={loading}
                  onClick={() => void handleDemoLogin(persona)}
                  title={`${persona.email} / ${persona.password}`}
                >
                  <span className="demo-persona-role">{persona.role}</span>
                  <span className="demo-persona-name">{persona.name}</span>
                  <span className="demo-persona-tags">{persona.tags}</span>
                </button>
              ))}
            </div>
          </div>
        )}

        <div style={{ fontSize: 12, color: 'var(--color-text-muted)', textAlign: 'center' }}>
          Bạn vẫn có thể đóng hộp thoại này để tra cứu việc làm ở chế độ khách.
        </div>
      </div>
    </div>
  );
};
