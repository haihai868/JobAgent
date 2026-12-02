import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Eye,
  FileText,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldCheck,
  X,
} from 'lucide-react';
import { adminApi } from '../../services/api';
import { ApiError } from '../../services/apiClient';
import type { AdminCVItem, AdminCVSummary } from '../../types/api';

interface AdminCVsViewProps {
  onNotify: (message: string) => void;
}

const CV_ERROR_CODES = [
  'FILE_NOT_FOUND',
  'UNSUPPORTED_FORMAT',
  'PDF_ENCRYPTED',
  'CORRUPT_PDF',
  'CORRUPT_DOCX',
  'LLM_TIMEOUT',
  'EXTRACTION_ERROR',
  'PARSE_ERROR',
];

const CV_STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  COMPLETED: { label: 'Hoàn tất', cls: 'badge-emerald' },
  FAILED: { label: 'Lỗi xử lý', cls: 'badge-amber' },
  PROCESSING: { label: 'Đang xử lý', cls: 'badge-accent' },
  UPLOADED: { label: 'Chờ xử lý', cls: '' },
};

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDateTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

export const AdminCVsView: React.FC<AdminCVsViewProps> = ({ onNotify }) => {
  const [summary, setSummary] = useState<AdminCVSummary | null>(null);
  const [items, setItems] = useState<AdminCVItem[]>([]);
  const [totalItems, setTotalItems] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [searchInput, setSearchInput] = useState('');
  const [appliedSearch, setAppliedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [fileTypeFilter, setFileTypeFilter] = useState<'' | 'pdf' | 'docx'>('');
  const [errorCodeFilter, setErrorCodeFilter] = useState('');
  const [sortOption, setSortOption] = useState<'created_desc' | 'duration_desc' | 'retry_desc'>('created_desc');

  // Single retry state
  const [retryingId, setRetryingId] = useState<string | null>(null);

  // Batch retry modal
  const [batchModalOpen, setBatchModalOpen] = useState(false);
  const [batchErrorCode, setBatchErrorCode] = useState('');
  const [batchReason, setBatchReason] = useState('');
  const [batchBusy, setBatchBusy] = useState(false);

  // Diagnostic slide-over
  const [selectedCv, setSelectedCv] = useState<AdminCVItem | null>(null);

  const loadCvs = useCallback(async () => {
    setLoading(true);
    setError(null);
    const sortBy =
      sortOption === 'duration_desc'
        ? 'processing_duration_ms'
        : sortOption === 'retry_desc'
          ? 'retry_count'
          : 'created_at';
    try {
      const res = await adminApi.listCvs({
        page,
        pageSize: 15,
        search: appliedSearch,
        status: statusFilter,
        fileType: fileTypeFilter,
        errorCode: errorCodeFilter,
        sortBy,
        sortOrder: 'desc',
      });
      setSummary(res.summary);
      setItems(res.items);
      setTotalItems(res.total_items);
      setTotalPages(res.total_pages);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Không thể tải danh sách giám sát CV.');
    } finally {
      setLoading(false);
    }
  }, [page, appliedSearch, statusFilter, fileTypeFilter, errorCodeFilter, sortOption]);

  useEffect(() => {
    void loadCvs();
  }, [loadCvs]);

  const handleRetrySingle = async (cv: AdminCVItem) => {
    setRetryingId(cv.id);
    try {
      const res = await adminApi.retryCv(cv.id);
      onNotify(res.message);
      if (selectedCv && selectedCv.id === cv.id) {
        setSelectedCv(res.cv);
      }
      await loadCvs();
    } catch (err) {
      onNotify(err instanceof ApiError ? err.detail : 'Không thể chạy lại CV này.');
    } finally {
      setRetryingId(null);
    }
  };

  const handleBatchRetry = async () => {
    setBatchBusy(true);
    try {
      const res = await adminApi.retryFailedCvs({
        error_code: batchErrorCode || null,
        limit: 50,
        reason: batchReason.trim() || null,
      });
      onNotify(res.message);
      setBatchModalOpen(false);
      setBatchErrorCode('');
      setBatchReason('');
      await loadCvs();
    } catch (err) {
      onNotify(err instanceof ApiError ? err.detail : 'Không thể thử lại hàng loạt CV lỗi.');
    } finally {
      setBatchBusy(false);
    }
  };

  return (
    <div className="admin-content-wrap">
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Giám sát xử lý CV</h1>
          <p className="page-subtitle">
            Theo dõi chất lượng đọc tệp PDF/DOCX, mã lỗi kỹ thuật và chạy lại pipeline an toàn khi xảy ra sự cố.
          </p>
        </div>
        <div className="header-actions" style={{ display: 'flex', gap: 8 }}>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={loading}
            onClick={() => void loadCvs()}
          >
            <RefreshCw size={13} />
            Làm mới
          </button>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            disabled={!summary || summary.failed === 0}
            onClick={() => setBatchModalOpen(true)}
          >
            <RotateCcw size={13} />
            Thử lại tất cả CV lỗi ({summary?.failed ?? 0})
          </button>
        </div>
      </div>

      {/* Privacy-First & Profile Independence Notice */}
      <div
        className="card"
        style={{
          padding: '10px 14px',
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          fontSize: 12.5,
          color: 'var(--color-text-secondary)',
          backgroundColor: 'var(--color-bg-elevated)',
        }}
      >
        <ShieldCheck size={16} style={{ color: 'var(--color-brand-text)', flexShrink: 0 }} />
        <span>
          <strong>Chế độ tôn trọng quyền riêng tư:</strong> Trang này chỉ hiển thị metadata và mã lỗi kỹ thuật — không hiển thị nội dung CV cá nhân và thao tác thử lại <strong>không bao giờ ghi đè Hồ sơ năng lực</strong> của ứng viên.
        </span>
      </div>

      {/* 4 KPI Cards */}
      {summary && (
        <section className="admin-kpi-grid">
          <div className="overview-kpi-card accent-navy">
            <div className="overview-kpi-header">
              <span>Tổng số tệp CV</span>
              <span className="overview-icon-box navy">
                <FileText size={15} />
              </span>
            </div>
            <div className="overview-kpi-metric">{summary.total}</div>
            <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
              {summary.completed} hoàn tất • {summary.processing} đang xử lý
            </div>
          </div>

          <div className="overview-kpi-card accent-emerald">
            <div className="overview-kpi-header">
              <span>Tỷ lệ thành công</span>
              <span className="overview-icon-box emerald">
                <CheckCircle2 size={15} />
              </span>
            </div>
            <div className="overview-kpi-metric">{summary.completed_rate_pct}%</div>
            <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
              Đọc định dạng PDF & DOCX
            </div>
          </div>

          <div className="overview-kpi-card accent-amber">
            <div className="overview-kpi-header">
              <span>CV đang lỗi</span>
              <span className="overview-icon-box amber">
                <AlertTriangle size={15} />
              </span>
            </div>
            <div className="overview-kpi-metric">{summary.failed}</div>
            <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
              Cần kiểm tra mã lỗi hoặc chạy lại
            </div>
          </div>

          <div className="overview-kpi-card accent-teal">
            <div className="overview-kpi-header">
              <span>Thời gian xử lý TB</span>
              <span className="overview-icon-box teal">
                <Clock size={15} />
              </span>
            </div>
            <div className="overview-kpi-metric">
              {summary.avg_duration_ms != null ? `${Math.round(summary.avg_duration_ms)} ms` : '—'}
            </div>
            <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
              Đo trên các tệp đã ghi nhận
            </div>
          </div>
        </section>
      )}

      {/* Filter Bar */}
      <form
        className="card"
        style={{ padding: 14, display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}
        onSubmit={(e) => {
          e.preventDefault();
          setPage(1);
          setAppliedSearch(searchInput.trim());
        }}
      >
        <div style={{ position: 'relative', flex: '1 1 220px', minWidth: 190 }}>
          <Search
            size={14}
            style={{
              position: 'absolute',
              left: 10,
              top: '50%',
              transform: 'translateY(-50%)',
              color: 'var(--color-text-muted)',
            }}
          />
          <input
            type="text"
            className="input"
            style={{ paddingLeft: 32 }}
            placeholder="Tìm theo tên tệp CV hoặc email người tải..."
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
          />
        </div>

        <select
          className="input"
          style={{ width: 148 }}
          aria-label="Lọc trạng thái CV"
          value={statusFilter}
          onChange={(e) => {
            setPage(1);
            setStatusFilter(e.target.value);
          }}
        >
          <option value="">Tất cả trạng thái</option>
          <option value="COMPLETED">Hoàn tất</option>
          <option value="FAILED">Lỗi xử lý</option>
          <option value="PROCESSING">Đang xử lý</option>
          <option value="UPLOADED">Chờ xử lý</option>
        </select>

        <select
          className="input"
          style={{ width: 120 }}
          aria-label="Lọc định dạng tệp"
          value={fileTypeFilter}
          onChange={(e) => {
            setPage(1);
            setFileTypeFilter(e.target.value as '' | 'pdf' | 'docx');
          }}
        >
          <option value="">Mọi định dạng</option>
          <option value="pdf">PDF</option>
          <option value="docx">DOCX</option>
        </select>

        <select
          className="input"
          style={{ width: 175 }}
          aria-label="Lọc mã lỗi"
          value={errorCodeFilter}
          onChange={(e) => {
            setPage(1);
            setErrorCodeFilter(e.target.value);
          }}
        >
          <option value="">Tất cả mã lỗi</option>
          {CV_ERROR_CODES.map((code) => (
            <option key={code} value={code}>
              {code}
            </option>
          ))}
        </select>

        <select
          className="input"
          style={{ width: 165 }}
          aria-label="Sắp xếp danh sách CV"
          value={sortOption}
          onChange={(e) => {
            setPage(1);
            setSortOption(e.target.value as 'created_desc' | 'duration_desc' | 'retry_desc');
          }}
        >
          <option value="created_desc">Mới tải lên nhất</option>
          <option value="duration_desc">Xử lý lâu nhất</option>
          <option value="retry_desc">Số lần thử lại cao</option>
        </select>

        <button type="submit" className="btn btn-primary btn-sm">
          Lọc
        </button>
      </form>

      {error && (
        <div
          className="card"
          style={{
            padding: '12px 14px',
            borderColor: 'var(--color-amber-border)',
            backgroundColor: 'var(--color-amber-bg)',
            color: 'var(--color-amber-text)',
            fontSize: 13,
          }}
        >
          {error}
        </div>
      )}

      {/* CV Monitoring Table */}
      <div className="card admin-table-wrap">
        {loading ? (
          <div className="empty-state">Đang tải danh sách xử lý CV...</div>
        ) : items.length === 0 ? (
          <div className="empty-state">Không có bản ghi CV nào khớp bộ lọc hiện tại.</div>
        ) : (
          <table className="admin-table">
            <thead>
              <tr>
                <th>Tệp CV</th>
                <th>Người tải lên</th>
                <th>Trạng thái</th>
                <th>Chẩn đoán lỗi</th>
                <th>Hiệu năng</th>
                <th>Thời gian</th>
                <th style={{ textAlign: 'right' }}>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {items.map((cv) => {
                const st = CV_STATUS_BADGE[cv.status] || { label: cv.status, cls: '' };
                const canRetry = cv.status !== 'COMPLETED';
                return (
                  <tr key={cv.id}>
                    <td>
                      <div style={{ fontWeight: 600, fontSize: 13 }}>{cv.file_name}</div>
                      <div style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>
                        {cv.file_type.toUpperCase()} • {formatBytes(cv.file_size)}
                      </div>
                    </td>
                    <td style={{ fontSize: 12.5 }}>{cv.user_email || cv.user_id}</td>
                    <td>
                      <span className={`badge ${st.cls}`} style={{ fontSize: 11 }}>
                        {st.label}
                      </span>
                    </td>
                    <td style={{ maxWidth: 260 }}>
                      {cv.error_code ? (
                        <div>
                          <span className="badge badge-amber" style={{ fontSize: 10.5 }}>
                            {cv.error_code}
                          </span>
                          {cv.error_message && (
                            <div
                              style={{
                                fontSize: 11.5,
                                color: 'var(--color-text-muted)',
                                marginTop: 3,
                                overflow: 'hidden',
                                textOverflow: 'ellipsis',
                                whiteSpace: 'nowrap',
                              }}
                              title={cv.error_message}
                            >
                              {cv.error_message}
                            </div>
                          )}
                        </div>
                      ) : (
                        <span style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>—</span>
                      )}
                    </td>
                    <td>
                      <div style={{ fontSize: 12.5 }}>
                        {cv.processing_duration_ms != null ? `${cv.processing_duration_ms} ms` : '—'}
                      </div>
                      <div style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>
                        Thử lại: {cv.retry_count} lần
                      </div>
                    </td>
                    <td style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                      {formatDateTime(cv.created_at)}
                    </td>
                    <td>
                      <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 6 }}>
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={() => setSelectedCv(cv)}
                          title="Xem chi tiết chẩn đoán kỹ thuật"
                        >
                          <Eye size={13} />
                          Chi tiết
                        </button>
                        {canRetry && (
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            disabled={retryingId === cv.id}
                            onClick={() => void handleRetrySingle(cv)}
                          >
                            <RotateCcw size={12} />
                            {retryingId === cv.id ? 'Đang chạy...' : 'Thử lại'}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}

        {/* Pagination */}
        <div
          style={{
            padding: '10px 14px',
            borderTop: '1px solid var(--color-border-subtle)',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            fontSize: 12.5,
            color: 'var(--color-text-secondary)',
          }}
        >
          <span>
            Hiển thị {items.length} / {totalItems} tệp CV
          </span>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              <ChevronLeft size={13} />
              Trước
            </button>
            <span>
              Trang {page} / {totalPages}
            </span>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Sau
              <ChevronRight size={13} />
            </button>
          </div>
        </div>
      </div>

      {/* Batch Retry Modal */}
      {batchModalOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Thử lại hàng loạt CV lỗi">
          <div className="modal-card" style={{ maxWidth: 460 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h2 style={{ margin: 0, fontSize: 15.5 }}>Thử lại hàng loạt CV đang lỗi</h2>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setBatchModalOpen(false)}>
                <X size={16} />
              </button>
            </div>
            <p style={{ margin: 0, fontSize: 13, color: 'var(--color-text-secondary)', lineHeight: 1.55 }}>
              Hệ thống sẽ chạy lại tối đa 50 tệp CV ở trạng thái lỗi (mặc định bỏ qua các tệp mất file vật lý hoặc sai định dạng) và <strong>không làm thay đổi Hồ sơ năng lực</strong> của ứng viên.
            </p>
            <div>
              <label className="form-label">Lọc theo mã lỗi cụ thể (tùy chọn)</label>
              <select
                className="input"
                value={batchErrorCode}
                onChange={(e) => setBatchErrorCode(e.target.value)}
              >
                <option value="">Tất cả lỗi có thể thử lại</option>
                {CV_ERROR_CODES.map((code) => (
                  <option key={code} value={code}>
                    {code}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="form-label">Lý do kiểm toán (tùy chọn)</label>
              <input
                className="input"
                placeholder="VD: Chạy lại sau khi khắc phục lỗi mạng LLM"
                value={batchReason}
                onChange={(e) => setBatchReason(e.target.value)}
              />
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setBatchModalOpen(false)}>
                Hủy
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={batchBusy}
                onClick={() => void handleBatchRetry()}
              >
                {batchBusy ? 'Đang chạy lại...' : 'Xác nhận thử lại'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Technical Diagnostics Slide-Over (Privacy-First) */}
      {selectedCv && (
        <div
          className="slideover-backdrop"
          onClick={(e) => {
            if (e.target === e.currentTarget) setSelectedCv(null);
          }}
        >
          <aside className="slideover-panel" role="dialog" aria-label="Chẩn đoán kỹ thuật CV">
            <div className="slideover-header">
              <div>
                <h2 style={{ margin: 0, fontSize: 15.5 }}>{selectedCv.file_name}</h2>
                <div style={{ fontSize: 12, color: 'var(--color-text-muted)', marginTop: 2 }}>
                  {selectedCv.user_email || selectedCv.user_id}
                </div>
              </div>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setSelectedCv(null)}>
                <X size={16} />
              </button>
            </div>

            <div className="slideover-body" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div className="card-elevated" style={{ padding: 12, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, fontSize: 12.5 }}>
                <div>
                  <div style={{ color: 'var(--color-text-muted)', fontSize: 11.5 }}>Trạng thái</div>
                  <strong>{CV_STATUS_BADGE[selectedCv.status]?.label || selectedCv.status}</strong>
                </div>
                <div>
                  <div style={{ color: 'var(--color-text-muted)', fontSize: 11.5 }}>Định dạng & dung lượng</div>
                  <strong>
                    {selectedCv.file_type.toUpperCase()} • {formatBytes(selectedCv.file_size)}
                  </strong>
                </div>
                <div>
                  <div style={{ color: 'var(--color-text-muted)', fontSize: 11.5 }}>Thời gian xử lý</div>
                  <strong>
                    {selectedCv.processing_duration_ms != null ? `${selectedCv.processing_duration_ms} ms` : '—'}
                  </strong>
                </div>
                <div>
                  <div style={{ color: 'var(--color-text-muted)', fontSize: 11.5 }}>Số lần đã thử lại</div>
                  <strong>{selectedCv.retry_count}</strong>
                </div>
                <div>
                  <div style={{ color: 'var(--color-text-muted)', fontSize: 11.5 }}>Tải lên lúc</div>
                  <strong>{formatDateTime(selectedCv.created_at)}</strong>
                </div>
                <div>
                  <div style={{ color: 'var(--color-text-muted)', fontSize: 11.5 }}>Cập nhật lúc</div>
                  <strong>{formatDateTime(selectedCv.updated_at)}</strong>
                </div>
              </div>

              <div className="card-elevated" style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 6 }}>
                <div style={{ fontSize: 12, fontWeight: 600 }}>Chẩn đoán lỗi kỹ thuật</div>
                {selectedCv.error_code ? (
                  <>
                    <div>
                      <span className="badge badge-amber">{selectedCv.error_code}</span>
                    </div>
                    <pre
                      style={{
                        margin: 0,
                        whiteSpace: 'pre-wrap',
                        wordBreak: 'break-word',
                        fontSize: 12,
                        fontFamily: 'var(--font-mono)',
                        color: 'var(--color-text-secondary)',
                      }}
                    >
                      {selectedCv.error_message || 'Không có thông điệp chi tiết.'}
                    </pre>
                  </>
                ) : (
                  <div style={{ fontSize: 12.5, color: 'var(--color-text-muted)' }}>
                    Không ghi nhận lỗi kỹ thuật trên bản ghi CV này.
                  </div>
                )}
              </div>

              {selectedCv.status !== 'COMPLETED' && (
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={retryingId === selectedCv.id}
                  onClick={() => void handleRetrySingle(selectedCv)}
                >
                  <RotateCcw size={13} />
                  {retryingId === selectedCv.id ? 'Đang chạy lại...' : 'Chạy lại pipeline cho CV này'}
                </button>
              )}
            </div>
          </aside>
        </div>
      )}
    </div>
  );
};
