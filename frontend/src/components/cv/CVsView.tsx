import React, { useRef, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Copy,
  Download,
  FileText,
  RefreshCw,
  ShieldCheck,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import type { CVDraftResponse, CVResponse, JobItemResponse } from '../../types/api';

interface CVsViewProps {
  isAuthenticated: boolean;
  cvs: CVResponse[];
  loadingCvs: boolean;
  availableJobs: JobItemResponse[];
  cvDraft: CVDraftResponse | null;
  generatingDraft: boolean;
  onUploadCv: (file: File, updateProfile: boolean) => Promise<void>;
  onDeleteCv: (cvId: string) => Promise<void>;
  onExtractToProfile: (cvId: string) => Promise<void>;
  onGenerateDraft: (params: {
    targetJobId: string | null;
    naturalLanguageInput: string;
    language: 'vi' | 'en';
  }) => Promise<void>;
  onCopyText: (text: string) => void;
  onDownloadMarkdown: (title: string, content: string) => void;
  onRequireAuth: () => void;
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export const CVsView: React.FC<CVsViewProps> = ({
  isAuthenticated,
  cvs,
  loadingCvs,
  availableJobs,
  cvDraft,
  generatingDraft,
  onUploadCv,
  onDeleteCv,
  onExtractToProfile,
  onGenerateDraft,
  onCopyText,
  onDownloadMarkdown,
  onRequireAuth,
}) => {
  const [updateProfile, setUpdateProfile] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [busyCvId, setBusyCvId] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [selectedJobId, setSelectedJobId] = useState<string>('');
  const [language, setLanguage] = useState<'vi' | 'en'>('vi');
  const [nlNote, setNlNote] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);

  if (!isAuthenticated) {
    return (
      <div className="card empty-state">
        <FileText size={28} />
        <h2 style={{ margin: 0, fontSize: 17, color: 'var(--color-text-primary)' }}>
          Đăng nhập để quản lý CV và tạo bản thảo chuẩn ATS
        </h2>
        <p style={{ margin: 0, maxWidth: 440, fontSize: 13 }}>
          Lưu trữ nhiều phiên bản CV và tạo bản thảo được tối ưu riêng cho từng vị trí ứng tuyển.
        </p>
        <button type="button" className="btn btn-primary" onClick={onRequireAuth}>
          Đăng nhập ngay
        </button>
      </div>
    );
  }

  const handleFiles = async (fileList: FileList | null) => {
    const file = fileList?.[0];
    if (!file) return;
    setUploading(true);
    try {
      await onUploadCv(file, updateProfile);
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleExtract = async (cvId: string) => {
    setBusyCvId(cvId);
    try {
      await onExtractToProfile(cvId);
    } finally {
      setBusyCvId(null);
    }
  };

  const handleDelete = async (cv: CVResponse) => {
    const ok = window.confirm(
      `Xóa tệp "${cv.file_name}"?\n\nLưu ý: Thao tác này không ảnh hưởng đến thông tin trong Hồ sơ năng lực của bạn.`,
    );
    if (!ok) return;
    setBusyCvId(cv.id);
    try {
      await onDeleteCv(cv.id);
    } finally {
      setBusyCvId(null);
    }
  };

  const atsReport = cvDraft?.ats_compliance_report ?? null;
  const missingWarnings = cvDraft?.missing_keywords_warnings ?? [];
  const atsSafe = atsReport
    ? atsReport.format_safety_passed && atsReport.zero_hallucination_passed
    : cvDraft
      ? !/[\u{1F300}-\u{1FAFF}]/u.test(cvDraft.markdown_content)
      : false;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Quản lý CV của tôi</h1>
          <p className="page-subtitle">
            Lưu trữ các tệp CV gốc và tạo bản thảo được tối ưu theo từng vị trí ứng tuyển.
          </p>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
          >
            <UploadCloud size={15} />
            {uploading ? 'Đang tải lên...' : 'Tải lên CV mới'}
          </button>
        </div>
      </div>

      <div className="two-col-layout">
        {/* Left Column: Multi-CV list + Upload zone */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          {loadingCvs ? (
            <div className="card empty-state">Đang tải danh sách CV...</div>
          ) : cvs.length === 0 ? (
            <div className="card empty-state">
              <FileText size={24} />
              <div>Bạn chưa tải lên phiên bản CV nào.</div>
            </div>
          ) : (
            cvs.map((cv) => {
              const isBusy = busyCvId === cv.id;
              const statusLabel =
                cv.status === 'COMPLETED'
                  ? 'Hoàn tất trích xuất'
                  : cv.status === 'FAILED'
                    ? 'Lỗi trích xuất'
                    : 'Đang xử lý';
              return (
                <div
                  key={cv.id}
                  className="card"
                  style={{ padding: '14px 16px', display: 'flex', flexDirection: 'column', gap: 10 }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                    <FileText size={17} style={{ color: 'var(--color-brand-text)', flexShrink: 0 }} />
                    <div
                      style={{
                        flex: 1,
                        minWidth: 0,
                        fontSize: 14,
                        fontWeight: 600,
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                      }}
                    >
                      {cv.file_name}
                    </div>
                    <span className={`badge ${cv.status === 'COMPLETED' ? 'badge-accent' : ''}`}>
                      {statusLabel}
                    </span>
                  </div>

                  <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                    {formatSize(cv.file_size)} • Định dạng {cv.file_type.toUpperCase()} • Tải lên{' '}
                    {new Date(cv.created_at).toLocaleDateString('vi-VN')}
                  </div>

                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={isBusy}
                      onClick={() => handleExtract(cv.id)}
                    >
                      <RefreshCw size={12} />
                      Áp dụng vào hồ sơ
                    </button>
                    <button
                      type="button"
                      className="btn btn-outline-muted btn-sm"
                      disabled={isBusy}
                      onClick={() => handleDelete(cv)}
                    >
                      <Trash2 size={12} />
                      Xóa file CV
                    </button>
                  </div>
                </div>
              );
            })
          )}

          {/* Upload CV Dropzone + Profile Independence Toggle */}
          <div className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
            <strong style={{ fontSize: 14 }}>Tải lên phiên bản CV mới</strong>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx"
              style={{ display: 'none' }}
              onChange={(e) => handleFiles(e.target.files)}
            />
            <div
              className={`dropzone ${dragging ? 'dragging' : ''}`}
              onClick={() => fileInputRef.current?.click()}
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragging(false);
                void handleFiles(e.dataTransfer.files);
              }}
            >
              <UploadCloud size={22} style={{ color: 'var(--color-brand-text)' }} />
              <div style={{ fontSize: 13, fontWeight: 500 }}>
                {uploading
                  ? 'Đang tải tệp và bóc tách dữ liệu...'
                  : 'Kéo thả tệp PDF hoặc DOCX vào đây (tối đa 10 MB)'}
              </div>
              <div style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>
                Hoặc nhấp để chọn tệp từ máy tính của bạn
              </div>
            </div>

            <label
              className="card-elevated"
              style={{
                padding: '10px 12px',
                display: 'flex',
                alignItems: 'flex-start',
                gap: 10,
                cursor: 'pointer',
              }}
            >
              <input
                type="checkbox"
                checked={updateProfile}
                onChange={(e) => setUpdateProfile(e.target.checked)}
                style={{ marginTop: 3, accentColor: 'var(--color-brand-primary)' }}
              />
              <div>
                <div style={{ fontSize: 13, fontWeight: 500 }}>
                  Tự động trích xuất và cập nhật vào hồ sơ năng lực
                </div>
                <div style={{ fontSize: 11.5, color: 'var(--color-text-secondary)', marginTop: 2 }}>
                  Tự động cập nhật các kỹ năng và kinh nghiệm từ CV vào Hồ sơ năng lực của bạn.
                </div>
              </div>
            </label>
          </div>
        </div>

        {/* Right Column: ATS CV Draft Generator & Compliance Preview */}
        <div className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10, flexWrap: 'wrap' }}>
            <div>
              <h2 style={{ margin: 0, fontSize: 16, fontWeight: 700 }}>
                Bản thảo CV chuẩn ATS
              </h2>
              <p style={{ margin: '3px 0 0', fontSize: 12, color: 'var(--color-text-secondary)' }}>
                Tạo bản thảo CV được tối ưu từ hồ sơ năng lực theo vị trí ứng tuyển mục tiêu.
              </p>
            </div>
            {cvDraft && (
              <div style={{ display: 'flex', gap: 6 }}>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => onCopyText(cvDraft.markdown_content)}
                >
                  <Copy size={12} />
                  Sao chép
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => onDownloadMarkdown(cvDraft.title, cvDraft.markdown_content)}
                >
                  <Download size={12} />
                  Tải .md
                </button>
              </div>
            )}
          </div>

          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <select
              className="select"
              style={{ flex: 2, minWidth: 200 }}
              value={selectedJobId}
              onChange={(e) => setSelectedJobId(e.target.value)}
            >
              <option value="">Tạo từ hồ sơ chung (không gắn JD cụ thể)</option>
              {availableJobs.map((j, i) => (
                <option key={j.id} value={j.id}>
                  #{i + 1} {j.title} — {j.company}
                </option>
              ))}
            </select>
            <select
              className="select"
              style={{ width: 120 }}
              value={language}
              onChange={(e) => setLanguage(e.target.value as 'vi' | 'en')}
            >
              <option value="vi">Tiếng Việt</option>
              <option value="en">English</option>
            </select>
            <button
              type="button"
              className="btn btn-primary"
              disabled={generatingDraft}
              onClick={() =>
                onGenerateDraft({
                  targetJobId: selectedJobId || null,
                  naturalLanguageInput: nlNote.trim(),
                  language,
                })
              }
            >
              {generatingDraft ? 'Đang tạo...' : 'Tạo bản thảo CV'}
            </button>
          </div>

          <input
            className="input"
            type="text"
            placeholder="Ghi chú bổ sung (tùy chọn, vd: nhấn mạnh kinh nghiệm FastAPI và dự án thực tế)..."
            value={nlNote}
            onChange={(e) => setNlNote(e.target.value)}
          />

          {cvDraft ? (
            <>
              <div className="kpi-grid-2x2">
                <div className="kpi-tile">
                  <div className="kpi-label">Tiêu đề bản thảo</div>
                  <div className="kpi-value accent" style={{ fontSize: 13 }}>
                    {cvDraft.title}
                  </div>
                </div>
                <div className="kpi-tile">
                  <div className="kpi-label">Vị trí mục tiêu</div>
                  <div className="kpi-value" style={{ fontSize: 13 }}>
                    {cvDraft.target_job_title || 'Tổng quát theo hồ sơ'}
                  </div>
                </div>
                <div className="kpi-tile">
                  <div className="kpi-label">Điểm kiểm định ATS</div>
                  <div className="kpi-value accent" style={{ fontSize: 13 }}>
                    {atsReport
                      ? `${atsReport.overall_ats_score}/100 (${atsSafe ? 'Đạt chuẩn máy quét' : 'Cần kiểm tra lại'})`
                      : atsSafe
                        ? 'Đạt cấu trúc chuẩn'
                        : 'Cần bỏ ký tự biểu tượng'}
                  </div>
                </div>
                <div className="kpi-tile">
                  <div className="kpi-label">Độ phủ từ khóa hợp lệ</div>
                  <div className="kpi-value" style={{ fontSize: 13 }}>
                    {atsReport
                      ? `${atsReport.keyword_coverage_pct}% (${atsReport.matched_keywords_count}/${atsReport.total_jd_keywords_count})`
                      : `${cvDraft.highlights.length} hạng mục`}
                  </div>
                </div>
              </div>

              {atsReport && (
                <div
                  className="card-elevated"
                  style={{ padding: '10px 12px', display: 'flex', flexDirection: 'column', gap: 8 }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 600 }}>
                      <ShieldCheck size={14} style={{ color: 'var(--color-brand-text)' }} />
                      Chi tiết điểm chuẩn ATS
                    </span>
                    <span className={`badge ${atsSafe ? 'badge-emerald' : 'badge-amber'}`}>
                      {atsSafe ? '0 emoji • Trung thực hồ sơ' : 'Có cảnh báo ATS'}
                    </span>
                  </div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                    <span className="badge badge-neutral">
                      Cấu trúc: {atsReport.breakdown.structure_score}/30
                    </span>
                    <span className="badge badge-neutral">
                      Từ khóa: {atsReport.breakdown.keyword_coverage_score}/40
                    </span>
                    <span className="badge badge-neutral">
                      STAR/XYZ: {atsReport.breakdown.star_action_score}/20
                    </span>
                    <span className="badge badge-neutral">
                      Chống bịa đặt: {atsReport.breakdown.zero_hallucination_score}/10
                    </span>
                  </div>
                  {atsReport.violations.length > 0 && (
                    <div style={{ fontSize: 11.5, color: 'var(--color-amber-text)' }}>
                      {atsReport.violations.join(' • ')}
                    </div>
                  )}
                </div>
              )}

              {missingWarnings.length > 0 && (
                <div
                  className="card-elevated"
                  style={{ padding: '10px 12px', display: 'flex', flexDirection: 'column', gap: 6 }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 600 }}>
                    <AlertCircle size={14} style={{ color: 'var(--color-amber-text)', flexShrink: 0 }} />
                    <span>Từ khóa JD chưa có trong hồ sơ (không tự chèn để giữ trung thực)</span>
                  </div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                    {missingWarnings.map((kw) => (
                      <span key={kw} className="badge badge-amber">
                        {kw}
                      </span>
                    ))}
                  </div>
                  <div style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>
                    Nếu bạn đã có kinh nghiệm với các kỹ năng trên, hãy bổ sung vào Hồ sơ năng lực trước khi tạo lại CV.
                  </div>
                </div>
              )}

              {cvDraft.highlights.length > 0 && (
                <div
                  className="card-elevated"
                  style={{ padding: '10px 12px', display: 'flex', flexDirection: 'column', gap: 5 }}
                >
                  <div style={{ fontSize: 11.5, fontWeight: 600, color: 'var(--color-text-primary)' }}>
                    Tóm tắt điểm mạnh được tối ưu trong bản thảo
                  </div>
                  {cvDraft.highlights.map((h, i) => (
                    <div
                      key={i}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: 6,
                        fontSize: 12,
                        color: 'var(--color-text-secondary)',
                      }}
                    >
                      <CheckCircle2 size={13} style={{ color: 'var(--color-brand-text)', flexShrink: 0 }} />
                      <span>{h}</span>
                    </div>
                  ))}
                </div>
              )}

              <div className="cv-preview-paper">{cvDraft.markdown_content}</div>
            </>
          ) : (
            <div className="card-elevated empty-state" style={{ padding: '44px 20px' }}>
              <FileText size={24} />
              <div style={{ fontSize: 13 }}>
                Chọn công việc mục tiêu (hoặc giữ mặc định theo hồ sơ) và bấm <strong>Tạo bản thảo CV</strong> để xem trước bản thảo Markdown chuẩn ATS.
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
