import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Briefcase,
  FileText,
  MessageSquare,
  RefreshCw,
  Tag,
  Users,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { adminApi } from '../../services/api';
import { ApiError } from '../../services/apiClient';
import type { AdminDashboardOverviewResponse } from '../../types/api';

function formatShortDate(isoDate: string): string {
  const parts = isoDate.split('-');
  if (parts.length !== 3) return isoDate;
  return `${parts[2]}/${parts[1]}`;
}

function formatDateTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString('vi-VN', {
      day: '2-digit',
      month: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

export const AdminDashboardView: React.FC = () => {
  const [days, setDays] = useState<7 | 30>(7);
  const [data, setData] = useState<AdminDashboardOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOverview = useCallback(async (windowDays: 7 | 30) => {
    setLoading(true);
    setError(null);
    try {
      const res = await adminApi.getDashboardOverview(windowDays);
      setData(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Không thể tải dữ liệu tổng quan hệ thống.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOverview(days);
  }, [days, loadOverview]);

  const chartData = (data?.trends || []).map((pt) => ({
    ...pt,
    label: formatShortDate(pt.date),
  }));

  return (
    <div className="admin-content-wrap">
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Tổng quan hệ thống</h1>
          <p className="page-subtitle">
            Theo dõi số liệu người dùng, xử lý CV, kho việc làm và hoạt động Chatbot AI theo thời gian thực.
          </p>
        </div>
        <div className="header-actions" style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <div className="currency-toggle" role="group" aria-label="Chọn khoảng thời gian thống kê">
            {([7, 30] as const).map((w) => (
              <button
                key={w}
                type="button"
                className={`currency-toggle-btn ${days === w ? 'active' : ''}`}
                onClick={() => setDays(w)}
              >
                {w} ngày
              </button>
            ))}
          </div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={loading}
            onClick={() => void loadOverview(days)}
          >
            <RefreshCw size={13} />
            Làm mới
          </button>
        </div>
      </div>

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

      {loading && !data ? (
        <div className="card empty-state">Đang tải số liệu tổng quan hệ thống...</div>
      ) : data ? (
        <>
          {/* 4 KPI Cards */}
          <section className="admin-kpi-grid">
            <div className="overview-kpi-card accent-navy">
              <div className="overview-kpi-header">
                <span>Người dùng</span>
                <span className="overview-icon-box navy">
                  <Users size={15} />
                </span>
              </div>
              <div className="overview-kpi-metric">{data.kpis.users.total_users}</div>
              <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                +{data.kpis.users.new_users_in_window} mới ({data.window_days} ngày) •{' '}
                {data.kpis.users.admin_users} quản trị • {data.kpis.users.locked_users} đã khóa
              </div>
            </div>

            <div className="overview-kpi-card accent-emerald">
              <div className="overview-kpi-header">
                <span>Xử lý CV</span>
                <span className="overview-icon-box emerald">
                  <FileText size={15} />
                </span>
              </div>
              <div className="overview-kpi-metric">
                {data.kpis.cvs.completed_rate_pct}%
              </div>
              <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                {data.kpis.cvs.completed_cvs}/{data.kpis.cvs.total_cvs} hoàn tất •{' '}
                {data.kpis.cvs.failed_cvs} lỗi • {data.kpis.cvs.processing_cvs} đang xử lý
              </div>
            </div>

            <div className="overview-kpi-card accent-teal">
              <div className="overview-kpi-header">
                <span>Kho việc làm</span>
                <span className="overview-icon-box teal">
                  <Briefcase size={15} />
                </span>
              </div>
              <div className="overview-kpi-metric">{data.kpis.jobs.active_jobs}</div>
              <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                {data.kpis.jobs.total_jobs} tổng • {data.kpis.jobs.hidden_jobs} ẩn •{' '}
                {data.kpis.jobs.expired_jobs} hết hạn • {data.kpis.jobs.salaried_jobs} có lương
              </div>
            </div>

            <div className="overview-kpi-card accent-amber">
              <div className="overview-kpi-header">
                <span>Hoạt động Chatbot AI</span>
                <span className="overview-icon-box amber">
                  <MessageSquare size={15} />
                </span>
              </div>
              <div className="overview-kpi-metric">{data.kpis.ai_activity.messages_in_window}</div>
              <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                Tin nhắn ({data.window_days} ngày) • {data.kpis.ai_activity.total_threads} hội thoại •{' '}
                {data.kpis.ai_activity.active_chat_users_in_window} người dùng
              </div>
              {data.kpis.ai_activity.telemetry?.enabled && (
                <div style={{ fontSize: 11.5, color: 'var(--color-text-muted)', marginTop: 2 }}>
                  {(data.kpis.ai_activity.telemetry.total_tokens ?? 0).toLocaleString('vi-VN')} tokens • P95{' '}
                  {Math.round(data.kpis.ai_activity.telemetry.p95_latency_ms ?? 0)} ms • Lỗi{' '}
                  {data.kpis.ai_activity.telemetry.error_rate_pct ?? 0}%
                </div>
              )}
            </div>
          </section>

          {/* 2 Recharts Trend Visualizations */}
          <section className="admin-charts-grid">
            <div className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <strong style={{ fontSize: 14 }}>Tương tác Chatbot AI & người dùng mới</strong>
                <span className="badge" style={{ fontSize: 11 }}>{data.window_days} ngày gần nhất</span>
              </div>
              <div style={{ width: '100%', height: 240 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartData} margin={{ top: 6, right: 12, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border-subtle)" />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: 'var(--color-text-muted)' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: 'var(--color-text-muted)' }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'var(--color-bg-surface)',
                        border: '1px solid var(--color-border-strong)',
                        borderRadius: 8,
                        fontSize: 12,
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Area
                      type="monotone"
                      dataKey="chat_messages"
                      name="Tin nhắn Chatbot AI"
                      stroke="#2E51A2"
                      fill="#2E51A2"
                      fillOpacity={0.14}
                      strokeWidth={2}
                    />
                    <Area
                      type="monotone"
                      dataKey="new_users"
                      name="Người dùng mới"
                      stroke="#059669"
                      fill="#059669"
                      fillOpacity={0.12}
                      strokeWidth={2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <strong style={{ fontSize: 14 }}>Lưu lượng tải lên & lỗi xử lý CV</strong>
                <span className="badge" style={{ fontSize: 11 }}>{data.window_days} ngày gần nhất</span>
              </div>
              <div style={{ width: '100%', height: 240 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ top: 6, right: 12, left: -16, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border-subtle)" />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: 'var(--color-text-muted)' }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: 'var(--color-text-muted)' }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: 'var(--color-bg-surface)',
                        border: '1px solid var(--color-border-strong)',
                        borderRadius: 8,
                        fontSize: 12,
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="cv_uploads" name="CV tải lên" fill="#2E51A2" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="cv_failed" name="CV lỗi xử lý" fill="#D97706" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </section>

          {/* Operational Alerts */}
          <section className="admin-charts-grid">
            <div className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <AlertTriangle size={15} style={{ color: 'var(--color-amber-text)' }} />
                  <strong style={{ fontSize: 14 }}>Lỗi hệ thống gần nhất</strong>
                </div>
                <span className="badge" style={{ fontSize: 11 }}>
                  {data.alerts.recent_system_errors.length} sự kiện
                </span>
              </div>

              {data.alerts.recent_system_errors.length === 0 ? (
                <div className="card-elevated" style={{ padding: 14, fontSize: 12.5, color: 'var(--color-text-muted)' }}>
                  Chưa ghi nhận lỗi nghiêm trọng nào trên hệ thống.
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {data.alerts.recent_system_errors.map((errItem) => (
                    <div
                      key={errItem.id}
                      className="card-elevated"
                      style={{ padding: '9px 11px', display: 'flex', flexDirection: 'column', gap: 4 }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                          <span className="badge badge-amber" style={{ fontSize: 10.5, padding: '1px 6px' }}>
                            {errItem.level}
                          </span>
                          <strong style={{ fontSize: 12 }}>{errItem.service}</strong>
                        </div>
                        <span style={{ fontSize: 11, color: 'var(--color-text-muted)' }}>
                          {formatDateTime(errItem.created_at)}
                        </span>
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', wordBreak: 'break-word' }}>
                        {errItem.message}
                      </div>
                      {errItem.request_id && (
                        <div style={{ fontSize: 11, fontFamily: 'var(--font-mono)', color: 'var(--color-text-muted)' }}>
                          Mã truy vết: {errItem.request_id}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <Activity size={15} style={{ color: 'var(--color-brand-text)' }} />
                  <strong style={{ fontSize: 14 }}>Hàng đợi cần chú ý</strong>
                </div>
                <span className="badge badge-accent" style={{ fontSize: 11 }}>
                  <Tag size={11} />
                  {data.alerts.pending_ai_skills_count} kỹ năng tự học chờ duyệt
                </span>
              </div>

              <div>
                <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--color-text-secondary)', marginBottom: 8 }}>
                  CV lỗi xử lý gần đây ({data.alerts.recent_failed_cvs.length})
                </div>
                {data.alerts.recent_failed_cvs.length === 0 ? (
                  <div className="card-elevated" style={{ padding: 14, fontSize: 12.5, color: 'var(--color-text-muted)' }}>
                    Không có tệp CV nào đang ở trạng thái lỗi.
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {data.alerts.recent_failed_cvs.map((cv) => (
                      <div
                        key={cv.id}
                        className="card-elevated"
                        style={{
                          padding: '9px 11px',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          gap: 10,
                        }}
                      >
                        <div style={{ minWidth: 0 }}>
                          <div
                            style={{
                              fontSize: 12.5,
                              fontWeight: 600,
                              overflow: 'hidden',
                              textOverflow: 'ellipsis',
                              whiteSpace: 'nowrap',
                            }}
                          >
                            {cv.file_name}
                          </div>
                          <div style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>
                            {cv.user_email || cv.user_id} • {cv.file_type.toUpperCase()} •{' '}
                            {formatDateTime(cv.created_at)}
                            {typeof cv.retry_count === 'number' && cv.retry_count > 0
                              ? ` • Đã thử lại ${cv.retry_count} lần`
                              : ''}
                          </div>
                          {cv.error_message && (
                            <div
                              style={{
                                fontSize: 11.5,
                                color: 'var(--color-amber-text)',
                                marginTop: 2,
                                overflow: 'hidden',
                                textOverflow: 'ellipsis',
                                whiteSpace: 'nowrap',
                              }}
                            >
                              {cv.error_message}
                            </div>
                          )}
                        </div>
                        <span className="badge badge-amber" style={{ fontSize: 10.5, flexShrink: 0 }}>
                          {cv.error_code || 'Lỗi xử lý'}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
};
