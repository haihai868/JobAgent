import React, { useCallback, useEffect, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Eye,
  Lock,
  RefreshCw,
  Search,
  Shield,
  Unlock,
  UserCog,
  X,
} from 'lucide-react';
import { adminApi } from '../../services/api';
import { ApiError } from '../../services/apiClient';
import type {
  AdminUserDetailResponse,
  AdminUserListItem,
  UserResponse,
} from '../../types/api';

interface AdminUsersViewProps {
  currentAdmin: UserResponse;
  onNotify: (message: string) => void;
}

type PendingModalAction =
  | { kind: 'status'; user: AdminUserListItem; nextActive: boolean }
  | { kind: 'role'; user: AdminUserListItem; nextRole: 'USER' | 'ADMIN' };

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
    });
  } catch {
    return iso;
  }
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

export const AdminUsersView: React.FC<AdminUsersViewProps> = ({ currentAdmin, onNotify }) => {
  const [items, setItems] = useState<AdminUserListItem[]>([]);
  const [totalItems, setTotalItems] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [searchInput, setSearchInput] = useState('');
  const [appliedSearch, setAppliedSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState<'USER' | 'ADMIN' | ''>('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'active' | 'locked'>('all');
  const [sortOption, setSortOption] = useState<'created_desc' | 'created_asc' | 'email_asc'>('created_desc');

  // Detail slide-over
  const [detailUser, setDetailUser] = useState<AdminUserDetailResponse | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Confirm modal
  const [pendingAction, setPendingAction] = useState<PendingModalAction | null>(null);
  const [reason, setReason] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError(null);
    const sortBy = sortOption === 'email_asc' ? 'email' : 'created_at';
    const sortOrder = sortOption === 'created_desc' ? 'desc' : 'asc';
    try {
      const res = await adminApi.listUsers({
        page,
        pageSize: 15,
        search: appliedSearch,
        role: roleFilter,
        isActive: statusFilter,
        sortBy,
        sortOrder,
      });
      setItems(res.items);
      setTotalItems(res.total_items);
      setTotalPages(res.total_pages);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Không thể tải danh sách người dùng.');
    } finally {
      setLoading(false);
    }
  }, [page, appliedSearch, roleFilter, statusFilter, sortOption]);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  const openDetail = async (userId: string) => {
    setLoadingDetail(true);
    setDetailUser(null);
    try {
      const res = await adminApi.getUserDetail(userId);
      setDetailUser(res);
    } catch (err) {
      onNotify(err instanceof ApiError ? err.detail : 'Không thể tải chi tiết người dùng.');
    } finally {
      setLoadingDetail(false);
    }
  };

  const openActionModal = (action: PendingModalAction) => {
    setPendingAction(action);
    setReason('');
    setModalError(null);
  };

  const handleConfirmAction = async () => {
    if (!pendingAction) return;
    setSubmitting(true);
    setModalError(null);
    try {
      if (pendingAction.kind === 'status') {
        const res = await adminApi.updateUserStatus(pendingAction.user.id, {
          is_active: pendingAction.nextActive,
          reason: reason.trim() || null,
        });
        onNotify(res.message);
      } else {
        const res = await adminApi.updateUserRole(pendingAction.user.id, {
          role: pendingAction.nextRole,
          reason: reason.trim() || null,
        });
        onNotify(res.message);
      }
      const affectedId = pendingAction.user.id;
      setPendingAction(null);
      await loadUsers();
      if (detailUser && detailUser.id === affectedId) {
        void openDetail(affectedId);
      }
    } catch (err) {
      setModalError(err instanceof ApiError ? err.detail : 'Không thể cập nhật tài khoản.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="admin-content-wrap">
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Quản lý người dùng</h1>
          <p className="page-subtitle">
            Tra cứu tài khoản, giám sát hoạt động tổng hợp và quản lý trạng thái khóa hoặc vai trò quản trị.
          </p>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={loading}
            onClick={() => void loadUsers()}
          >
            <RefreshCw size={13} />
            Làm mới
          </button>
        </div>
      </div>

      {/* Search & Filter Toolbar */}
      <form
        className="card filter-panel"
        style={{ marginBottom: 0 }}
        onSubmit={(e) => {
          e.preventDefault();
          setPage(1);
          setAppliedSearch(searchInput);
        }}
      >
        <div className="filter-row">
          <div style={{ position: 'relative', flex: 2, minWidth: 220 }}>
            <Search
              size={14}
              style={{ position: 'absolute', left: 11, top: 11, color: 'var(--color-text-muted)' }}
            />
            <input
              type="text"
              className="input"
              style={{ paddingLeft: 32 }}
              placeholder="Tìm theo email hoặc họ tên người dùng..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
            />
          </div>

          <select
            className="select"
            style={{ width: 150 }}
            aria-label="Lọc theo vai trò"
            value={roleFilter}
            onChange={(e) => {
              setPage(1);
              setRoleFilter(e.target.value as 'USER' | 'ADMIN' | '');
            }}
          >
            <option value="">Tất cả vai trò</option>
            <option value="USER">Ứng viên (USER)</option>
            <option value="ADMIN">Quản trị (ADMIN)</option>
          </select>

          <select
            className="select"
            style={{ width: 165 }}
            aria-label="Lọc theo trạng thái"
            value={statusFilter}
            onChange={(e) => {
              setPage(1);
              setStatusFilter(e.target.value as 'all' | 'active' | 'locked');
            }}
          >
            <option value="all">Tất cả trạng thái</option>
            <option value="active">Đang hoạt động</option>
            <option value="locked">Đã khóa</option>
          </select>

          <select
            className="select"
            style={{ width: 150 }}
            aria-label="Sắp xếp"
            value={sortOption}
            onChange={(e) => {
              setPage(1);
              setSortOption(e.target.value as 'created_desc' | 'created_asc' | 'email_asc');
            }}
          >
            <option value="created_desc">Mới nhất</option>
            <option value="created_asc">Cũ nhất</option>
            <option value="email_asc">Email A–Z</option>
          </select>

          <button type="submit" className="btn btn-primary">
            Tìm kiếm
          </button>
        </div>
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

      {/* Users Table */}
      <div className="card" style={{ overflow: 'hidden' }}>
        <div
          style={{
            padding: '12px 14px',
            borderBottom: '1px solid var(--color-border-subtle)',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            fontSize: 12.5,
            color: 'var(--color-text-secondary)',
          }}
        >
          <span>
            Hiển thị <strong>{items.length}</strong> / <strong>{totalItems}</strong> tài khoản
          </span>
          <span>
            Trang {page} / {Math.max(1, totalPages)}
          </span>
        </div>

        {loading ? (
          <div className="empty-state">Đang tải danh sách người dùng...</div>
        ) : items.length === 0 ? (
          <div className="empty-state">Không tìm thấy tài khoản phù hợp với bộ lọc hiện tại.</div>
        ) : (
          <div className="admin-table-wrap">
            <table className="admin-table">
              <thead>
                <tr>
                  <th>Người dùng</th>
                  <th>Vai trò</th>
                  <th>Trạng thái</th>
                  <th>Hoạt động tổng hợp</th>
                  <th>Ngày tạo</th>
                  <th style={{ textAlign: 'right' }}>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {items.map((u) => {
                  const isSelf = u.id === currentAdmin.id;
                  const isAdminRole = u.role.toUpperCase() === 'ADMIN';
                  return (
                    <tr key={u.id}>
                      <td>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                          <strong style={{ fontSize: 13 }}>{u.full_name || 'Chưa cập nhật tên'}</strong>
                          {isSelf && (
                            <span className="badge badge-accent" style={{ fontSize: 10, padding: '1px 6px' }}>
                              Bạn
                            </span>
                          )}
                        </div>
                        <div style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>{u.email}</div>
                      </td>
                      <td>
                        <span className={`badge ${isAdminRole ? 'badge-accent' : ''}`}>
                          {isAdminRole ? 'ADMIN' : 'USER'}
                        </span>
                      </td>
                      <td>
                        <span className={`badge ${u.is_active ? 'badge-emerald' : 'badge-amber'}`}>
                          {u.is_active ? 'Đang hoạt động' : 'Đã khóa'}
                        </span>
                      </td>
                      <td style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                        {u.cv_count} CV • {u.saved_jobs_count} việc đã lưu • {u.chat_threads_count} phiên chat
                      </td>
                      <td style={{ fontSize: 12, color: 'var(--color-text-secondary)', whiteSpace: 'nowrap' }}>
                        {formatDate(u.created_at)}
                      </td>
                      <td>
                        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 6, flexWrap: 'wrap' }}>
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => void openDetail(u.id)}
                          >
                            <Eye size={13} />
                            Chi tiết
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            disabled={isSelf}
                            title={
                              isSelf
                                ? 'Không thể tự thay đổi vai trò của chính mình'
                                : isAdminRole
                                  ? 'Hạ xuống vai trò USER'
                                  : 'Nâng lên vai trò ADMIN'
                            }
                            onClick={() =>
                              openActionModal({
                                kind: 'role',
                                user: u,
                                nextRole: isAdminRole ? 'USER' : 'ADMIN',
                              })
                            }
                          >
                            <UserCog size={13} />
                            {isAdminRole ? 'Hạ quyền' : 'Cấp Admin'}
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            disabled={isSelf && u.is_active}
                            title={
                              isSelf && u.is_active
                                ? 'Không thể tự khóa tài khoản của chính mình'
                                : u.is_active
                                  ? 'Khóa tài khoản và thu hồi phiên đăng nhập'
                                  : 'Mở khóa tài khoản'
                            }
                            onClick={() =>
                              openActionModal({
                                kind: 'status',
                                user: u,
                                nextActive: !u.is_active,
                              })
                            }
                          >
                            {u.is_active ? <Lock size={13} /> : <Unlock size={13} />}
                            {u.is_active ? 'Khóa' : 'Mở khóa'}
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 12 }}>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={page <= 1 || loading}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            <ChevronLeft size={14} />
            Trang trước
          </button>
          <span style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
            Trang {page} / {totalPages}
          </span>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={page >= totalPages || loading}
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
          >
            Trang sau
            <ChevronRight size={14} />
          </button>
        </div>
      )}

      {/* Privacy-First User Detail SlideOver */}
      {(detailUser || loadingDetail) && (
        <div className="slideover-backdrop" onClick={() => setDetailUser(null)}>
          <div className="slideover-panel" onClick={(e) => e.stopPropagation()}>
            <div className="slideover-header">
              <div>
                <h2 style={{ margin: 0, fontSize: 16, fontWeight: 700 }}>
                  {loadingDetail ? 'Đang tải thông tin tài khoản...' : detailUser?.full_name || detailUser?.email}
                </h2>
                {detailUser && (
                  <div style={{ fontSize: 12.5, color: 'var(--color-text-secondary)', marginTop: 3 }}>
                    {detailUser.email}
                  </div>
                )}
              </div>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => setDetailUser(null)}
                aria-label="Đóng"
              >
                <X size={16} />
              </button>
            </div>

            <div className="slideover-body">
              {loadingDetail || !detailUser ? (
                <div style={{ fontSize: 13, color: 'var(--color-text-muted)' }}>Đang tải dữ liệu...</div>
              ) : (
                <>
                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    <span className={`badge ${detailUser.role === 'ADMIN' ? 'badge-accent' : ''}`}>
                      <Shield size={12} />
                      {detailUser.role}
                    </span>
                    <span className={`badge ${detailUser.is_active ? 'badge-emerald' : 'badge-amber'}`}>
                      {detailUser.is_active ? 'Đang hoạt động' : 'Đã khóa'}
                    </span>
                    <span className="badge">Tạo ngày {formatDate(detailUser.created_at)}</span>
                  </div>

                  <div className="card-elevated" style={{ padding: 12, fontSize: 12, color: 'var(--color-text-secondary)' }}>
                    Chế độ bảo vệ quyền riêng tư: chỉ hiển thị số liệu tổng hợp, không hiển thị nội dung CV, hồ sơ chi tiết hoặc tin nhắn riêng tư.
                  </div>

                  <div className="admin-user-metrics-grid">
                    <div className="admin-metric-mini">
                      <span style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>Số CV đã tải lên</span>
                      <strong style={{ fontSize: 18 }}>
                        {detailUser.metrics.cv_count} ({detailUser.metrics.failed_cv_count} lỗi)
                      </strong>
                    </div>
                    <div className="admin-metric-mini">
                      <span style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>Việc làm đã lưu</span>
                      <strong style={{ fontSize: 18 }}>{detailUser.metrics.saved_jobs_count}</strong>
                    </div>
                    <div className="admin-metric-mini">
                      <span style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>Phiên Chatbot AI</span>
                      <strong style={{ fontSize: 18 }}>
                        {detailUser.metrics.chat_threads_count} ({detailUser.metrics.chat_messages_30d} tin / 30 ngày)
                      </strong>
                    </div>
                    <div className="admin-metric-mini">
                      <span style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>Phiên đăng nhập hoạt động</span>
                      <strong style={{ fontSize: 18 }}>{detailUser.metrics.active_sessions_count}</strong>
                    </div>
                  </div>

                  <div>
                    <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 8 }}>
                      Nhật ký quản trị gần nhất ({detailUser.recent_audit_logs.length})
                    </div>
                    {detailUser.recent_audit_logs.length === 0 ? (
                      <div className="card-elevated" style={{ padding: 12, fontSize: 12, color: 'var(--color-text-muted)' }}>
                        Chưa có thao tác quản trị nào tác động lên tài khoản này.
                      </div>
                    ) : (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                        {detailUser.recent_audit_logs.map((log) => (
                          <div key={log.id} className="card-elevated" style={{ padding: '9px 11px', fontSize: 12 }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                              <strong>{log.action}</strong>
                              <span style={{ fontSize: 11, color: 'var(--color-text-muted)' }}>
                                {formatDateTime(log.created_at)}
                              </span>
                            </div>
                            <div style={{ color: 'var(--color-text-secondary)', marginTop: 3 }}>
                              Thực hiện bởi: {log.admin_email || 'Hệ thống / Bootstrap'}
                              {typeof log.after_state?.reason === 'string' && log.after_state.reason
                                ? ` • Lý do: ${log.after_state.reason}`
                                : ''}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Confirm Action Modal */}
      {pendingAction && (
        <div className="modal-backdrop" onClick={() => !submitting && setPendingAction(null)}>
          <div
            className="modal-card"
            style={{ maxWidth: 440 }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
              <h3 style={{ margin: 0, fontSize: 15.5, fontWeight: 700 }}>
                {pendingAction.kind === 'status'
                  ? pendingAction.nextActive
                    ? 'Xác nhận mở khóa tài khoản'
                    : 'Xác nhận khóa tài khoản'
                  : pendingAction.nextRole === 'ADMIN'
                    ? 'Xác nhận cấp quyền quản trị'
                    : 'Xác nhận hạ quyền quản trị'}
              </h3>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                disabled={submitting}
                onClick={() => setPendingAction(null)}
                aria-label="Đóng"
              >
                <X size={15} />
              </button>
            </div>

            <p style={{ margin: '0 0 12px', fontSize: 13, color: 'var(--color-text-secondary)', lineHeight: 1.5 }}>
              {pendingAction.kind === 'status' ? (
                pendingAction.nextActive ? (
                  <>
                    Tài khoản <strong>{pendingAction.user.email}</strong> sẽ được mở khóa và có thể đăng nhập lại bình thường.
                  </>
                ) : (
                  <>
                    Tài khoản <strong>{pendingAction.user.email}</strong> sẽ bị khóa ngay lập tức và toàn bộ phiên đăng nhập đang hoạt động sẽ bị thu hồi.
                  </>
                )
              ) : (
                <>
                  Cập nhật vai trò của <strong>{pendingAction.user.email}</strong> thành{' '}
                  <strong>{pendingAction.nextRole}</strong>. Mọi thay đổi đều được lưu trong nhật ký kiểm toán.
                </>
              )}
            </p>

            <div style={{ marginBottom: 12 }}>
              <label style={{ display: 'block', fontSize: 12, fontWeight: 500, marginBottom: 5 }}>
                Lý do thao tác (tùy chọn)
              </label>
              <textarea
                className="textarea"
                style={{ minHeight: 68 }}
                maxLength={500}
                placeholder="Nhập lý do ngắn để lưu vết vào nhật ký kiểm toán..."
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              />
            </div>

            {modalError && (
              <div
                style={{
                  marginBottom: 12,
                  padding: '8px 10px',
                  borderRadius: 'var(--radius-sm)',
                  backgroundColor: 'var(--color-amber-bg)',
                  border: '1px solid var(--color-amber-border)',
                  color: 'var(--color-amber-text)',
                  fontSize: 12,
                }}
              >
                {modalError}
              </div>
            )}

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={submitting}
                onClick={() => setPendingAction(null)}
              >
                Hủy bỏ
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={submitting}
                onClick={() => void handleConfirmAction()}
              >
                {submitting ? 'Đang xử lý...' : 'Xác nhận'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
