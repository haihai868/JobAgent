import React, { useState, useRef } from 'react';
import { useApp } from '../../context/AppContext';
import { UploadCloud, FileText, CheckCircle2, AlertTriangle, X } from 'lucide-react';

interface UploadCVModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const UploadCVModal: React.FC<UploadCVModalProps> = ({ isOpen, onClose }) => {
  const { uploadCV } = useApp();
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [syncToProfile, setSyncToProfile] = useState<boolean>(true);
  const [isUploading, setIsUploading] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  if (!isOpen) return null;

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      validateAndSetFile(e.target.files[0]);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      validateAndSetFile(e.dataTransfer.files[0]);
    }
  };

  const validateAndSetFile = (file: File) => {
    setErrorMsg(null);
    const validExtensions = ['.pdf', '.docx'];
    const hasValidExt = validExtensions.some(ext => file.name.toLowerCase().endsWith(ext));
    if (!hasValidExt) {
      setErrorMsg('Định dạng tệp không được hỗ trợ. Vui lòng chọn tệp định dạng .PDF hoặc .DOCX.');
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setErrorMsg('Dung lượng tệp vượt quá giới hạn 10MB.');
      return;
    }
    setSelectedFile(file);
  };

  const handleSubmit = async () => {
    if (!selectedFile) return;
    setIsUploading(true);
    try {
      await uploadCV(selectedFile, syncToProfile);
      onClose();
    } catch {
      setErrorMsg('Có lỗi xảy ra trong quá trình tải lên. Vui lòng thử lại.');
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={e => e.stopPropagation()}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
          <h2 style={{ fontSize: '1.25rem', color: 'var(--text-main)' }}>Tải lên CV Mới</h2>
          <button className="btn btn-secondary btn-icon-only" onClick={onClose}>
            <X size={18} />
          </button>
        </div>

        {/* Drag and Drop Box */}
        <div
          onDragOver={e => e.preventDefault()}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          style={{
            border: '2px dashed var(--border-color)',
            borderRadius: 'var(--radius-lg)',
            padding: '36px 20px',
            textAlign: 'center',
            cursor: 'pointer',
            background: selectedFile ? 'var(--primary-light)' : 'var(--bg-surface-elevated)',
            transition: 'all var(--transition-fast)',
            marginBottom: 20,
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx"
            style={{ display: 'none' }}
            onChange={handleFileChange}
          />
          <div
            style={{
              width: 52,
              height: 52,
              borderRadius: '50%',
              background: 'var(--bg-surface)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              margin: '0 auto 12px',
              color: 'var(--primary)',
            }}
          >
            {selectedFile ? <FileText size={26} /> : <UploadCloud size={26} />}
          </div>

          {selectedFile ? (
            <div>
              <div style={{ fontWeight: 700, color: 'var(--text-main)', fontSize: '1rem', marginBottom: 4 }}>
                {selectedFile.name}
              </div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB • Nhấp để chọn tệp khác
              </div>
            </div>
          ) : (
            <div>
              <div style={{ fontWeight: 600, color: 'var(--text-main)', marginBottom: 4 }}>
                Kéo và thả file CV của bạn vào đây
              </div>
              <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                hoặc <span style={{ color: 'var(--primary)', fontWeight: 600 }}>Duyệt từ máy tính</span> (Hỗ trợ PDF, DOCX tối đa 10MB)
              </div>
            </div>
          )}
        </div>

        {errorMsg && (
          <div style={{ padding: '10px 14px', borderRadius: 'var(--radius-md)', background: 'var(--danger-bg)', color: 'var(--danger)', fontSize: '0.85rem', marginBottom: 16 }}>
            {errorMsg}
          </div>
        )}

        {/* Sync Profile Toggle */}
        <div
          style={{
            background: 'var(--bg-surface-elevated)',
            border: '1px solid var(--border-color)',
            borderRadius: 'var(--radius-md)',
            padding: '14px 16px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            marginBottom: 20,
          }}
        >
          <div>
            <div style={{ fontWeight: 600, fontSize: '0.9rem', color: 'var(--text-main)' }}>
              Cập nhật Candidate Profile theo CV này
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', maxWidth: 440 }}>
              Hệ thống sẽ tự động trích xuất các kỹ năng, kinh nghiệm mới để làm mới hồ sơ cá nhân chuẩn hóa.
            </div>
          </div>
          <div
            className={`toggle-switch ${syncToProfile ? 'active' : ''}`}
            onClick={() => setSyncToProfile(!syncToProfile)}
          >
            <div className="toggle-thumb" />
          </div>
        </div>

        {/* Data Independence Notice */}
        <div style={{ fontSize: '0.78rem', color: 'var(--text-dim)', lineHeight: 1.5, marginBottom: 24, display: 'flex', gap: 8, alignItems: 'flex-start' }}>
          <AlertTriangle size={15} color="var(--warning)" style={{ flexShrink: 0, marginTop: 2 }} />
          <span>
            <strong>Nguyên tắc độc lập dữ liệu:</strong> Candidate Profile là hồ sơ chuẩn hóa độc lập với file vật lý.
            Sau khi tải lên, bạn có thể xóa CV này bất kỳ lúc nào mà không làm ảnh hưởng đến dữ liệu Profile.
          </span>
        </div>

        {/* Actions */}
        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 12 }}>
          <button className="btn btn-secondary" onClick={onClose} disabled={isUploading}>
            Hủy bỏ
          </button>
          <button className="btn btn-primary" onClick={handleSubmit} disabled={!selectedFile || isUploading}>
            {isUploading ? 'Đang xử lý...' : 'Xác nhận tải lên'}
          </button>
        </div>
      </div>
    </div>
  );
};
