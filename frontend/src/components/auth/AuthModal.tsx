import React, { useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { useApp } from '../../context/AppContext';
import { X, Mail, Lock, User as UserIcon, Sparkles, LogIn, UserPlus, AlertCircle, CheckCircle2 } from 'lucide-react';

export const AuthModal: React.FC = () => {
  const { isAuthModalOpen, closeAuthModal, authModalTab, openAuthModal, login, register, isLoading } = useAuth();
  const { addToast, refreshProfile, refreshCVs, refreshSavedJobs } = useApp();

  const [activeTab, setActiveTab] = useState<'login' | 'register'>(authModalTab || 'login');

  // Login form state
  const [loginEmail, setLoginEmail] = useState('');
  const [loginPassword, setLoginPassword] = useState('');

  // Register form state
  const [regFullName, setRegFullName] = useState('');
  const [regEmail, setRegEmail] = useState('');
  const [regPassword, setRegPassword] = useState('');
  const [regConfirmPassword, setRegConfirmPassword] = useState('');

  // Error message
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Sync activeTab with context when modal opens
  React.useEffect(() => {
    setActiveTab(authModalTab);
    setErrorMessage(null);
  }, [authModalTab, isAuthModalOpen]);

  if (!isAuthModalOpen) return null;

  const handleLoginSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!loginEmail.trim() || !loginPassword) {
      setErrorMessage('Vui lòng nhập đầy đủ Email và Mật khẩu.');
      return;
    }

    try {
      await login(loginEmail, loginPassword);
      await Promise.all([refreshProfile(), refreshCVs(), refreshSavedJobs()]);
      addToast('Đăng nhập thành công! Chào mừng bạn trở lại.', 'success');
      closeAuthModal();
    } catch (err: any) {
      setErrorMessage(err.message || 'Email hoặc mật khẩu không chính xác.');
    }
  };

  const handleRegisterSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!regFullName.trim()) {
      setErrorMessage('Vui lòng nhập Họ và tên.');
      return;
    }
    if (!regEmail.trim()) {
      setErrorMessage('Vui lòng nhập địa chỉ Email.');
      return;
    }
    if (regPassword.length < 6) {
      setErrorMessage('Mật khẩu phải chứa ít nhất 6 ký tự.');
      return;
    }
    if (regPassword !== regConfirmPassword) {
      setErrorMessage('Mật khẩu xác nhận không khớp.');
      return;
    }

    try {
      await register(regEmail, regPassword, regFullName);
      await Promise.all([refreshProfile(), refreshCVs(), refreshSavedJobs()]);
      addToast(`Đăng ký tài khoản thành công! Xin chào ${regFullName}.`, 'success');
      closeAuthModal();
    } catch (err: any) {
      setErrorMessage(err.message || 'Đăng ký không thành công. Email này có thể đã được sử dụng.');
    }
  };

  const fillDemoAccount = () => {
    setLoginEmail('test@jobagent.com');
    setLoginPassword('password123');
    setErrorMessage(null);
  };

  return (
    <div
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        background: 'rgba(0, 0, 0, 0.72)',
        backdropFilter: 'blur(6px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 1050,
        padding: 20,
      }}
      onClick={e => {
        if (e.target === e.currentTarget) closeAuthModal();
      }}
    >
      <div
        style={{
          background: 'var(--bg-surface-elevated)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius-xl)',
          width: '100%',
          maxWidth: 440,
          boxShadow: '0 20px 60px rgba(0, 0, 0, 0.45)',
          overflow: 'hidden',
          animation: 'fadeIn 0.2s ease-out',
        }}
      >
        {/* Modal Top Header */}
        <div
          style={{
            padding: '24px 28px 18px',
            borderBottom: '1px solid var(--border-color)',
            position: 'relative',
            background: 'linear-gradient(135deg, rgba(99, 102, 241, 0.08), rgba(139, 92, 246, 0.04))',
          }}
        >
          <button
            onClick={closeAuthModal}
            className="btn btn-secondary btn-icon-only btn-sm"
            style={{
              position: 'absolute',
              top: 18,
              right: 18,
            }}
          >
            <X size={16} />
          </button>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
            <div
              style={{
                width: 38,
                height: 38,
                borderRadius: 'var(--radius-md)',
                background: 'linear-gradient(135deg, var(--primary), var(--hitl-accent))',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#fff',
              }}
            >
              <Sparkles size={20} />
            </div>
            <div>
              <h3 style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--text-main)', margin: 0 }}>
                JobAgent AI
              </h3>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
                Nền tảng Phát triển Nghề nghiệp Thông minh
              </span>
            </div>
          </div>

          {/* Tab buttons */}
          <div
            style={{
              display: 'flex',
              background: 'var(--bg-surface)',
              borderRadius: 'var(--radius-md)',
              padding: 4,
              marginTop: 16,
              gap: 4,
            }}
          >
            <button
              type="button"
              onClick={() => {
                setActiveTab('login');
                setErrorMessage(null);
              }}
              style={{
                flex: 1,
                padding: '8px 14px',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                background: activeTab === 'login' ? 'var(--primary)' : 'transparent',
                color: activeTab === 'login' ? '#fff' : 'var(--text-muted)',
                fontWeight: 600,
                fontSize: '0.85rem',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 6,
                transition: 'all 0.2s',
              }}
            >
              <LogIn size={15} /> Đăng nhập
            </button>
            <button
              type="button"
              onClick={() => {
                setActiveTab('register');
                setErrorMessage(null);
              }}
              style={{
                flex: 1,
                padding: '8px 14px',
                borderRadius: 'var(--radius-sm)',
                border: 'none',
                background: activeTab === 'register' ? 'var(--primary)' : 'transparent',
                color: activeTab === 'register' ? '#fff' : 'var(--text-muted)',
                fontWeight: 600,
                fontSize: '0.85rem',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 6,
                transition: 'all 0.2s',
              }}
            >
              <UserPlus size={15} /> Đăng ký
            </button>
          </div>
        </div>

        {/* Modal Form Body */}
        <div style={{ padding: '24px 28px' }}>
          {errorMessage && (
            <div
              style={{
                background: 'rgba(239, 68, 68, 0.1)',
                border: '1px solid rgba(239, 68, 68, 0.3)',
                borderRadius: 'var(--radius-md)',
                padding: '10px 14px',
                marginBottom: 18,
                fontSize: '0.82rem',
                color: 'var(--danger)',
                display: 'flex',
                alignItems: 'center',
                gap: 8,
              }}
            >
              <AlertCircle size={16} style={{ flexShrink: 0 }} />
              <div>{errorMessage}</div>
            </div>
          )}

          {activeTab === 'login' ? (
            /* LOGIN FORM */
            <form onSubmit={handleLoginSubmit}>
              <div className="form-group" style={{ marginBottom: 16 }}>
                <label className="form-label" style={{ fontSize: '0.82rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                  <Mail size={14} color="var(--primary)" /> Email
                </label>
                <input
                  type="email"
                  className="form-input"
                  placeholder="name@example.com"
                  value={loginEmail}
                  onChange={e => setLoginEmail(e.target.value)}
                  disabled={isLoading}
                  required
                />
              </div>

              <div className="form-group" style={{ marginBottom: 20 }}>
                <label className="form-label" style={{ fontSize: '0.82rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                  <Lock size={14} color="var(--primary)" /> Mật khẩu
                </label>
                <input
                  type="password"
                  className="form-input"
                  placeholder="Nhập mật khẩu của bạn"
                  value={loginPassword}
                  onChange={e => setLoginPassword(e.target.value)}
                  disabled={isLoading}
                  required
                />
              </div>

              <button
                type="submit"
                className="btn btn-primary"
                style={{ width: '100%', padding: '10px 16px', fontSize: '0.92rem', fontWeight: 600, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8 }}
                disabled={isLoading}
              >
                {isLoading ? (
                  <>
                    <Sparkles size={16} className="spin" /> Đang đăng nhập...
                  </>
                ) : (
                  <>
                    <LogIn size={16} /> Đăng nhập
                  </>
                )}
              </button>

              {/* Demo button */}
              <div
                style={{
                  marginTop: 18,
                  paddingTop: 16,
                  borderTop: '1px solid var(--border-color)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 10,
                  alignItems: 'center',
                }}
              >
                <button
                  type="button"
                  onClick={fillDemoAccount}
                  style={{
                    background: 'rgba(99, 102, 241, 0.08)',
                    border: '1px dashed var(--primary)',
                    color: 'var(--primary)',
                    padding: '8px 14px',
                    borderRadius: 'var(--radius-md)',
                    fontSize: '0.8rem',
                    cursor: 'pointer',
                    width: '100%',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: 6,
                  }}
                >
                  <CheckCircle2 size={14} /> Điền nhanh tài khoản Test có sẵn CV & Hồ sơ (test@jobagent.com)
                </button>

                <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                  Chưa có tài khoản?{' '}
                  <span
                    onClick={() => {
                      setActiveTab('register');
                      setErrorMessage(null);
                    }}
                    style={{ color: 'var(--primary)', fontWeight: 600, cursor: 'pointer' }}
                  >
                    Đăng ký ngay
                  </span>
                </div>
              </div>
            </form>
          ) : (
            /* REGISTER FORM */
            <form onSubmit={handleRegisterSubmit}>
              <div className="form-group" style={{ marginBottom: 14 }}>
                <label className="form-label" style={{ fontSize: '0.82rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                  <UserIcon size={14} color="var(--primary)" /> Họ và tên
                </label>
                <input
                  type="text"
                  className="form-input"
                  placeholder="Ví dụ: Nguyễn Văn An"
                  value={regFullName}
                  onChange={e => setRegFullName(e.target.value)}
                  disabled={isLoading}
                  required
                />
              </div>

              <div className="form-group" style={{ marginBottom: 14 }}>
                <label className="form-label" style={{ fontSize: '0.82rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                  <Mail size={14} color="var(--primary)" /> Email
                </label>
                <input
                  type="email"
                  className="form-input"
                  placeholder="name@example.com"
                  value={regEmail}
                  onChange={e => setRegEmail(e.target.value)}
                  disabled={isLoading}
                  required
                />
              </div>

              <div className="form-group" style={{ marginBottom: 14 }}>
                <label className="form-label" style={{ fontSize: '0.82rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                  <Lock size={14} color="var(--primary)" /> Mật khẩu
                </label>
                <input
                  type="password"
                  className="form-input"
                  placeholder="Tối thiểu 6 ký tự"
                  value={regPassword}
                  onChange={e => setRegPassword(e.target.value)}
                  disabled={isLoading}
                  required
                />
              </div>

              <div className="form-group" style={{ marginBottom: 20 }}>
                <label className="form-label" style={{ fontSize: '0.82rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                  <Lock size={14} color="var(--primary)" /> Xác nhận mật khẩu
                </label>
                <input
                  type="password"
                  className="form-input"
                  placeholder="Nhập lại mật khẩu"
                  value={regConfirmPassword}
                  onChange={e => setRegConfirmPassword(e.target.value)}
                  disabled={isLoading}
                  required
                />
              </div>

              <button
                type="submit"
                className="btn btn-primary"
                style={{ width: '100%', padding: '10px 16px', fontSize: '0.92rem', fontWeight: 600, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8 }}
                disabled={isLoading}
              >
                {isLoading ? (
                  <>
                    <Sparkles size={16} className="spin" /> Đang tạo tài khoản...
                  </>
                ) : (
                  <>
                    <UserPlus size={16} /> Tạo tài khoản
                  </>
                )}
              </button>

              <div
                style={{
                  marginTop: 18,
                  paddingTop: 16,
                  borderTop: '1px solid var(--border-color)',
                  textAlign: 'center',
                  fontSize: '0.8rem',
                  color: 'var(--text-muted)',
                }}
              >
                Đã có tài khoản?{' '}
                <span
                  onClick={() => {
                    setActiveTab('login');
                    setErrorMessage(null);
                  }}
                  style={{ color: 'var(--primary)', fontWeight: 600, cursor: 'pointer' }}
                >
                  Đăng nhập
                </span>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};

