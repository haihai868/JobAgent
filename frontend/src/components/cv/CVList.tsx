import React, { useState } from 'react';
import { useApp } from '../../context/AppContext';
import { useAuth } from '../../context/AuthContext';
import {
  FileText,
  UploadCloud,
  Trash2,
  RefreshCw,
  ExternalLink,
  AlertCircle,
  FileCheck,
} from 'lucide-react';
import { UploadCVModal } from './UploadCVModal';

export const CVList: React.FC = () => {
  const { cvs, deleteCV, extractCVToProfile } = useApp();
  const { isAuthenticated, openAuthModal } = useAuth();
  const [isUploadOpen, setIsUploadOpen] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  if (!isAuthenticated) {
    return (
      <div style={{ textAlign: 'center', padding: '64px 20px' }}>
        <div className="card" style={{ maxWidth: 520, margin: '0 auto', padding: '48px 32px', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 16 }}>
          <div style={{ width: 64, height: 64, borderRadius: '50%', background: 'rgba(99, 102, 241, 0.1)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--primary)' }}>
            <FileText size={32} />
          </div>
          <h2 style={{ fontSize: '1.35rem', color: 'var(--text-main)', margin: 0 }}>
            Quản Lý CV Cá Nhân
          </h2>
          <p style={{ fontSize: '0.9rem', color: 'var(--text-muted)', lineHeight: 1.6, margin: 0 }}>
            Tệp CV và dữ liệu ứng tuyển được lưu trữ riêng biệt cho từng tài khoản. Vui lòng đăng nhập để xem danh sách CV và tải lên các bản CV mới của bạn.
          </p>
          <button className="btn btn-primary" onClick={() => openAuthModal('login')} style={{ marginTop: 8 }}>
            Đăng nhập để xem CV
          </button>
        </div>
      </div>
    );
  }

  const confirmDelete = async (id: string) => {
    if (window.confirm('Bạn có chắc chắn muốn xóa file CV này? Lưu ý: Dữ liệu trong Candidate Profile của bạn sẽ được giữ nguyên hoàn toàn.')) {
      setDeletingId(id);
      await deleteCV(id);
      setDeletingId(null);
    }
  };

  return (
    <div>
      {/* Top Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 28 }}>
        <div>
          <h1 style={{ fontSize: '1.6rem', color: 'var(--text-main)', marginBottom: 6 }}>
            Quản Lý CV Cá Nhân ({cvs.length})
          </h1>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            Lưu trữ nhiều phiên bản CV theo các định hướng nghề nghiệp khác nhau. 
            Mỗi file CV hoàn toàn độc lập với hồ sơ chuẩn hóa (Candidate Profile).
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => setIsUploadOpen(true)}>
          <UploadCloud size={18} />
          <span>Tải lên CV mới</span>
        </button>
      </div>

      {/* CV Items List */}
      {cvs.length === 0 ? (
        <div
          className="card"
          style={{
            textAlign: 'center',
            padding: '64px 20px',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: 16,
          }}
        >
          <div
            style={{
              width: 64,
              height: 64,
              borderRadius: '50%',
              background: 'var(--bg-surface-elevated)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--text-muted)',
            }}
          >
            <FileText size={32} />
          </div>
          <div>
            <h3 style={{ fontSize: '1.1rem', color: 'var(--text-main)', marginBottom: 6 }}>
              Chưa có file CV nào được tải lên
            </h3>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', maxWidth: 420 }}>
              Hãy tải lên bản CV đầu tiên của bạn để AI tự động trích xuất các kỹ năng và kinh nghiệm vào hồ sơ!
            </p>
          </div>
          <button className="btn btn-primary" onClick={() => setIsUploadOpen(true)}>
            <UploadCloud size={18} />
            <span>Tải lên CV ngay</span>
          </button>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {cvs.map(cv => {
            let statusBadge = <span className="badge badge-success">COMPLETED</span>;
            if (cv.status === 'PROCESSING') {
              statusBadge = <span className="badge badge-warning">PROCESSING</span>;
            } else if (cv.status === 'FAILED') {
              statusBadge = <span className="badge badge-danger">FAILED</span>;
            }

            return (
              <div
                key={cv.id}
                className="card"
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '20px 24px',
                  gap: 20,
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 18, flex: 1 }}>
                  <div
                    style={{
                      width: 48,
                      height: 48,
                      borderRadius: 'var(--radius-md)',
                      background: cv.file_type === 'pdf' ? 'rgba(239, 68, 68, 0.12)' : 'rgba(14, 165, 233, 0.12)',
                      color: cv.file_type === 'pdf' ? 'var(--danger)' : 'var(--info)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      fontWeight: 800,
                      fontSize: '0.8rem',
                      flexShrink: 0,
                    }}
                  >
                    {cv.file_type.toUpperCase()}
                  </div>

                  <div style={{ minWidth: 0 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 4 }}>
                      <h3 style={{ fontSize: '1rem', color: 'var(--text-main)', wordBreak: 'break-all' }}>
                        {cv.file_name}
                      </h3>
                      {statusBadge}
                    </div>
                    <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                      Dung lượng: {(cv.file_size / (1024 * 1024)).toFixed(2)} MB • Tải lên: {new Date(cv.created_at).toLocaleDateString('vi-VN')} {new Date(cv.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </div>
                  </div>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <button
                    className="btn btn-secondary btn-sm"
                    onClick={() => extractCVToProfile(cv.id)}
                    title="Trích xuất các kỹ năng và kinh nghiệm từ CV này vào Candidate Profile"
                  >
                    <RefreshCw size={14} color="var(--primary)" />
                    <span>Áp dụng vào Profile</span>
                  </button>

                  <button
                    className="btn btn-outline btn-sm btn-icon-only"
                    onClick={() => alert(`Xem file: ${cv.file_name}`)}
                    title="Xem chi tiết tệp"
                  >
                    <ExternalLink size={16} />
                  </button>

                  <button
                    className="btn btn-danger btn-sm btn-icon-only"
                    onClick={() => confirmDelete(cv.id)}
                    disabled={deletingId === cv.id}
                    title="Xóa CV khỏi danh mục (Profile được giữ nguyên)"
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Upload Modal */}
      {isUploadOpen && <UploadCVModal isOpen={isUploadOpen} onClose={() => setIsUploadOpen(false)} />}
    </div>
  );
};
