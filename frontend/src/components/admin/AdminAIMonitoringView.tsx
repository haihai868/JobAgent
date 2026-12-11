import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Cpu,
  ExternalLink,
  Eye,
  RefreshCw,
  Search,
  ShieldCheck,
  ThumbsDown,
  ThumbsUp,
  Wrench,
  X,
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
import type { AdminAILogItem, AdminAIMetricsResponse } from '../../types/api';

const PROVIDERS = [
  '9router',
  'gemini',
  'openai',
  'openrouter',
  'anthropic',
  'groq',
  'mistral',
  'mock',
  'deterministic',
];

const ROUTE_LABELS: Record<string, string> = {
  slash: 'Lệnh tắt (/)',
  graph_stateful: 'Hội thoại (Stateful)',
  graph_stateless: 'Khách (Stateless)',
  hitl_resume: 'Xác nhận HITL',
};

const STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  SUCCESS: { label: 'Thành công', cls: 'badge-emerald' },
  INTERRUPTED: { label: 'Chờ xác nhận', cls: 'badge-accent' },
  CANCELLED: { label: 'Đã dừng', cls: '' },
  ERROR: { label: 'Lỗi', cls: 'badge-amber' },
};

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
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    });
  } catch {
    return iso;
  }
}

export const AdminAIMonitoringView: React.FC = () => {
  const [days, setDays] = useState<7 | 30>(7);
  const [providerFilter, setProviderFilter] = useState('');
  const [metrics, setMetrics] = useState<AdminAIMetricsResponse | null>(null);
  const [loadingMetrics, setLoadingMetrics] = useState(true);
  const [metricsError, setMetricsError] = useState<string | null>(null);

  // Logs table state
  const [logs, setLogs] = useState<AdminAILogItem[]>([]);
  const [totalLogs, setTotalLogs] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loadingLogs, setLoadingLogs] = useState(true);

  // Log filters
  const [searchInput, setSearchInput] = useState('');
  const [appliedSearch, setAppliedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [routeFilter, setRouteFilter] = useState('');
  const [hitlFilter, setHitlFilter] = useState('');
  const [feedbackFilter, setFeedbackFilter] = useState('');
  const [sortOption, setSortOption] = useState<'created_desc' | 'latency_desc' | 'tokens_desc'>('created_desc');

  // Slide-over inspection
  const [selectedLog, setSelectedLog] = useState<AdminAILogItem | null>(null);

  const loadMetrics = useCallback(async () => {
    setLoadingMetrics(true);
    setMetricsError(null);
    try {
      const res = await adminApi.getAIMetrics({
        days,
        provider: providerFilter || undefined,
      });
      setMetrics(res);
    } catch (err) {
      setMetricsError(err instanceof ApiError ? err.detail : 'Không thể tải số liệu giám sát Chatbot AI.');
    } finally {
      setLoadingMetrics(false);
    }
  }, [days, providerFilter]);

  const loadLogs = useCallback(async () => {
    setLoadingLogs(true);
    const sortBy =
      sortOption === 'latency_desc'
        ? 'latency_ms'
        : sortOption === 'tokens_desc'
          ? 'total_tokens'
          : 'created_at';
    try {
      const res = await adminApi.listAILogs({
        page,
        pageSize: 15,
        days,
        status: statusFilter || undefined,
        routeType: routeFilter || undefined,
        llmProvider: providerFilter || undefined,
        hitlDecision: hitlFilter || undefined,
        feedbackRating: feedbackFilter || undefined,
        search: appliedSearch || undefined,
        sortBy,
        sortOrder: 'desc',
      });
      setLogs(res.items);
      setTotalLogs(res.total_items);
      setTotalPages(res.total_pages);
    } catch {
      setLogs([]);
    } finally {
      setLoadingLogs(false);
    }
  }, [page, days, statusFilter, routeFilter, providerFilter, hitlFilter, feedbackFilter, appliedSearch, sortOption]);

  useEffect(() => {
    void loadMetrics();
  }, [loadMetrics]);

  useEffect(() => {
    void loadLogs();
  }, [loadLogs]);

  const handleRefreshAll = () => {
    void loadMetrics();
    void loadLogs();
  };

  const chartData = (metrics?.daily_trends || []).map((pt) => ({
    ...pt,
    label: formatShortDate(pt.date),
  }));

  return (
    <div className="admin-content-wrap">
      {/* Header */}
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Giám sát Chatbot AI</h1>
          <p className="page-subtitle">
            Theo dõi lưu lượng lượt gọi, token theo nhà cung cấp LLM, độ trễ P50/P95, tỷ lệ duyệt HITL và đánh giá từ ứng viên.
          </p>
        </div>
        <div className="header-actions" style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <div className="currency-toggle" role="group" aria-label="Chọn cửa sổ thống kê AI">
            {([7, 30] as const).map((w) => (
              <button
                key={w}
                type="button"
                className={`currency-toggle-btn ${days === w ? 'active' : ''}`}
                onClick={() => {
                  setPage(1);
                  setDays(w);
                }}
              >
                {w} ngày
              </button>
            ))}
          </div>

          <select
            className="input"
            style={{ width: 150, height: 32, fontSize: 12.5 }}
            aria-label="Lọc nhà cung cấp LLM"
            value={providerFilter}
            onChange={(e) => {
              setPage(1);
              setProviderFilter(e.target.value);
            }}
          >
            <option value="">Tất cả nhà cung cấp</option>
            {PROVIDERS.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>

          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={loadingMetrics || loadingLogs}
            onClick={handleRefreshAll}
          >
            <RefreshCw size={13} />
            Làm mới
          </button>
        </div>
      </div>

      {/* Privacy-First Notice */}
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
          <strong>Bảo vệ quyền riêng tư:</strong> Hệ thống chỉ ghi nhận chỉ số vận hành (tokens, độ trễ, công cụ gọi, trạng thái HITL và phản hồi hữu ích) — <strong>không lưu hay hiển thị nội dung trò chuyện</strong> cá nhân của người dùng.
        </span>
      </div>

      {metricsError && (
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
          {metricsError}
        </div>
      )}

      {/* 4 KPI Cards */}
      {metrics && (
        <section className="admin-kpi-grid">
          <div className="overview-kpi-card accent-navy">
            <div className="overview-kpi-header">
              <span>Tổng lượt gọi ({metrics.window_days} ngày)</span>
              <span className="overview-icon-box navy">
                <Activity size={15} />
              </span>
            </div>
            <div className="overview-kpi-metric">{metrics.summary.total_calls}</div>
            <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
              {metrics.summary.success_calls} thành công • {metrics.summary.interrupted_calls} chờ HITL •{' '}
              {metrics.summary.error_calls} lỗi ({metrics.summary.error_rate_pct}%)
            </div>
          </div>

          <div className="overview-kpi-card accent-teal">
            <div className="overview-kpi-header">
              <span>Tổng token tiêu thụ</span>
              <span className="overview-icon-box teal">
                <Cpu size={15} />
              </span>
            </div>
            <div className="overview-kpi-metric">
              {metrics.summary.total_tokens.toLocaleString('vi-VN')}
            </div>
            <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
              Đầu vào: {metrics.summary.total_input_tokens.toLocaleString('vi-VN')} • Đầu ra:{' '}
              {metrics.summary.total_output_tokens.toLocaleString('vi-VN')}
            </div>
          </div>

          <div className="overview-kpi-card accent-amber">
            <div className="overview-kpi-header">
              <span>Độ trễ phản hồi (P50 / P95)</span>
              <span className="overview-icon-box amber">
                <Clock size={15} />
              </span>
            </div>
            <div className="overview-kpi-metric">
              {Math.round(metrics.summary.p50_latency_ms)} / {Math.round(metrics.summary.p95_latency_ms)} ms
            </div>
            <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
              Trung bình: {metrics.summary.avg_latency_ms} ms •{' '}
              {metrics.summary.ttft_p50_ms != null && metrics.summary.ttft_p95_ms != null
                ? `TTFT P50/P95: ${Math.round(metrics.summary.ttft_p50_ms)} / ${Math.round(metrics.summary.ttft_p95_ms)} ms`
                : 'TTFT: Chưa có lượt stream'}
            </div>
          </div>

          <div className="overview-kpi-card accent-emerald">
            <div className="overview-kpi-header">
              <span>Hài lòng &amp; duyệt HITL</span>
              <span className="overview-icon-box emerald">
                <CheckCircle2 size={15} />
              </span>
            </div>
            <div className="overview-kpi-metric">
              {metrics.feedback_analytics.total_feedback > 0
                ? `${metrics.feedback_analytics.satisfaction_rate_pct}%`
                : '—'}
            </div>
            <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
              {metrics.feedback_analytics.up_count} thích / {metrics.feedback_analytics.down_count} chưa • HITL duyệt:{' '}
              {metrics.hitl_analytics.total_decisions > 0
                ? `${metrics.hitl_analytics.approval_rate_pct}% (${metrics.hitl_analytics.approved_count}/${metrics.hitl_analytics.total_decisions})`
                : '0 lượt'}
            </div>
          </div>
        </section>
      )}

      {/* Charts & Breakdowns */}
      {metrics && (
        <section className="admin-charts-grid">
          <div className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <strong style={{ fontSize: 14 }}>Lưu lượng gọi &amp; lượt lỗi theo ngày</strong>
              <span className="badge" style={{ fontSize: 11 }}>{metrics.window_days} ngày gần nhất</span>
            </div>
            <div style={{ width: '100%', height: 230 }}>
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
                  <Bar dataKey="calls" name="Tổng lượt gọi" fill="#2E51A2" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="errors" name="Lượt lỗi" fill="#D97706" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <strong style={{ fontSize: 14 }}>Token tiêu thụ theo ngày</strong>
              <span className="badge" style={{ fontSize: 11 }}>
                {metrics.summary.total_tokens.toLocaleString('vi-VN')} tokens
              </span>
            </div>
            <div style={{ width: '100%', height: 230 }}>
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData} margin={{ top: 6, right: 12, left: -8, bottom: 0 }}>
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
                    dataKey="total_tokens"
                    name="Tổng tokens"
                    stroke="#059669"
                    fill="#059669"
                    fillOpacity={0.14}
                    strokeWidth={2}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        </section>
      )}

      {/* Provider, HITL & Error Breakdown */}
      {metrics && (
        <section className="admin-charts-grid">
          <div className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
            <strong style={{ fontSize: 14 }}>Phân bố theo nhà cung cấp LLM</strong>
            {metrics.by_provider.length === 0 ? (
              <div className="card-elevated" style={{ padding: 12, fontSize: 12.5, color: 'var(--color-text-muted)' }}>
                Chưa có lượt gọi Chatbot AI nào trong khoảng thời gian này.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {metrics.by_provider.map((p) => (
                  <div
                    key={p.provider}
                    className="card-elevated"
                    style={{
                      padding: '8px 12px',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: 10,
                      fontSize: 12.5,
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span className="badge badge-accent" style={{ fontSize: 11 }}>{p.provider}</span>
                      <strong>{p.calls} lượt</strong>
                      {p.error_calls > 0 && (
                        <span className="badge badge-amber" style={{ fontSize: 10.5 }}>
                          {p.error_calls} lỗi
                        </span>
                      )}
                    </div>
                    <div style={{ color: 'var(--color-text-secondary)', fontSize: 12 }}>
                      {p.total_tokens.toLocaleString('vi-VN')} tokens • TB {Math.round(p.avg_latency_ms)} ms
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
            <strong style={{ fontSize: 14 }}>Phân tích xác nhận HITL &amp; mã lỗi</strong>

            <div>
              <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--color-text-secondary)', marginBottom: 6 }}>
                Quyết định HITL theo công cụ nhạy cảm
              </div>
              {metrics.hitl_analytics.by_tool.length === 0 ? (
                <div className="card-elevated" style={{ padding: 10, fontSize: 12, color: 'var(--color-text-muted)' }}>
                  Chưa phát sinh lượt xác nhận/hủy HITL nào trong giai đoạn này.
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                  {metrics.hitl_analytics.by_tool.map((t) => (
                    <div
                      key={t.tool_name}
                      className="card-elevated"
                      style={{
                        padding: '8px 10px',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        fontSize: 12,
                      }}
                    >
                      <code style={{ fontFamily: 'var(--font-mono)', fontSize: 12 }}>{t.tool_name}</code>
                      <div style={{ display: 'flex', gap: 6 }}>
                        <span className="badge badge-emerald" style={{ fontSize: 11 }}>
                          Duyệt: {t.approved}
                        </span>
                        <span className="badge badge-amber" style={{ fontSize: 11 }}>
                          Hủy: {t.cancelled}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div>
              <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--color-text-secondary)', marginBottom: 6 }}>
                Phân loại lỗi LLM / Agent
              </div>
              {metrics.error_breakdown.length === 0 ? (
                <div className="card-elevated" style={{ padding: 10, fontSize: 12, color: 'var(--color-text-muted)' }}>
                  Không ghi nhận lỗi nào trong giai đoạn này.
                </div>
              ) : (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                  {metrics.error_breakdown.map((eb) => (
                    <span key={eb.error_type} className="badge badge-amber" style={{ fontSize: 11.5 }}>
                      <AlertTriangle size={11} />
                      {eb.error_type}: {eb.count}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        </section>
      )}

      {/* Logs Filter Bar */}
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
            placeholder="Tìm theo email, lệnh, request_id hoặc thread_id..."
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
          />
        </div>

        <select
          className="input"
          style={{ width: 135 }}
          aria-label="Lọc trạng thái thực thi"
          value={statusFilter}
          onChange={(e) => {
            setPage(1);
            setStatusFilter(e.target.value);
          }}
        >
          <option value="">Mọi trạng thái</option>
          <option value="SUCCESS">Thành công</option>
          <option value="INTERRUPTED">Chờ xác nhận</option>
          <option value="CANCELLED">Đã dừng</option>
          <option value="ERROR">Lỗi</option>
        </select>

        <select
          className="input"
          style={{ width: 150 }}
          aria-label="Lọc nhánh xử lý"
          value={routeFilter}
          onChange={(e) => {
            setPage(1);
            setRouteFilter(e.target.value);
          }}
        >
          <option value="">Mọi nhánh xử lý</option>
          <option value="slash">Lệnh tắt (/)</option>
          <option value="graph_stateful">Hội thoại (Stateful)</option>
          <option value="graph_stateless">Khách (Stateless)</option>
          <option value="hitl_resume">Xác nhận HITL</option>
        </select>

        <select
          className="input"
          style={{ width: 135 }}
          aria-label="Lọc quyết định HITL"
          value={hitlFilter}
          onChange={(e) => {
            setPage(1);
            setHitlFilter(e.target.value);
          }}
        >
          <option value="">Mọi HITL</option>
          <option value="APPROVED">Đã duyệt</option>
          <option value="CANCELLED">Đã hủy</option>
          <option value="PENDING">Đang chờ</option>
        </select>

        <select
          className="input"
          style={{ width: 135 }}
          aria-label="Lọc đánh giá người dùng"
          value={feedbackFilter}
          onChange={(e) => {
            setPage(1);
            setFeedbackFilter(e.target.value);
          }}
        >
          <option value="">Mọi đánh giá</option>
          <option value="UP">Hữu ích (UP)</option>
          <option value="DOWN">Chưa tốt (DOWN)</option>
        </select>

        <select
          className="input"
          style={{ width: 150 }}
          aria-label="Sắp xếp nhật ký AI"
          value={sortOption}
          onChange={(e) => {
            setPage(1);
            setSortOption(e.target.value as 'created_desc' | 'latency_desc' | 'tokens_desc');
          }}
        >
          <option value="created_desc">Mới nhất trước</option>
          <option value="latency_desc">Độ trễ cao nhất</option>
          <option value="tokens_desc">Token cao nhất</option>
        </select>

        <button type="submit" className="btn btn-primary btn-sm">
          Lọc
        </button>
      </form>

      {/* Telemetry Logs Table */}
      <div className="card admin-table-wrap">
        {loadingLogs ? (
          <div className="empty-state">Đang tải nhật ký vận hành Chatbot AI...</div>
        ) : logs.length === 0 ? (
          <div className="empty-state">Chưa có bản ghi telemetry nào khớp bộ lọc hiện tại.</div>
        ) : (
          <table className="admin-table">
            <thead>
              <tr>
                <th>Nhánh &amp; lệnh</th>
                <th>Người dùng</th>
                <th>Nhà cung cấp / Model</th>
                <th>Tokens &amp; độ trễ</th>
                <th>Trạng thái &amp; HITL</th>
                <th>Đánh giá</th>
                <th>Thời gian</th>
                <th style={{ textAlign: 'right' }}>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((log) => {
                const st = STATUS_BADGE[log.status] || { label: log.status, cls: '' };
                return (
                  <tr key={log.id}>
                    <td>
                      <div style={{ fontWeight: 600, fontSize: 12.5 }}>
                        {log.command_or_intent || '—'}
                      </div>
                      <div style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>
                        {ROUTE_LABELS[log.route_type] || log.route_type}
                        {log.tool_calls.length > 0 ? ` • ${log.tool_calls.length} tool` : ''}
                      </div>
                    </td>
                    <td style={{ fontSize: 12.5 }}>
                      {log.user_email || (log.user_id ? log.user_id.slice(0, 8) : 'Khách (Guest)')}
                    </td>
                    <td>
                      <span className="badge" style={{ fontSize: 11 }}>
                        {log.llm_provider || 'deterministic'}
                      </span>
                      {log.llm_model && (
                        <div
                          style={{
                            fontSize: 11,
                            color: 'var(--color-text-muted)',
                            marginTop: 2,
                            maxWidth: 180,
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                            whiteSpace: 'nowrap',
                          }}
                          title={log.llm_model}
                        >
                          {log.llm_model}
                        </div>
                      )}
                    </td>
                    <td>
                      <div style={{ fontSize: 12.5, fontWeight: 600 }}>{log.latency_ms} ms</div>
                      <div style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>
                        {log.ttft_ms != null ? `TTFT ${log.ttft_ms} ms • ` : ''}
                        {log.total_tokens != null
                          ? `${log.total_tokens.toLocaleString('vi-VN')} tokens`
                          : '0 tokens'}
                      </div>
                    </td>
                    <td>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: 3, alignItems: 'flex-start' }}>
                        <span className={`badge ${st.cls}`} style={{ fontSize: 11 }}>
                          {st.label}
                        </span>
                        {log.hitl_decision && (
                          <span className="badge" style={{ fontSize: 10.5 }}>
                            HITL: {log.hitl_decision}
                          </span>
                        )}
                        {log.error_type && (
                          <span style={{ fontSize: 10.5, color: 'var(--color-amber-text)' }}>
                            {log.error_type}
                          </span>
                        )}
                      </div>
                    </td>
                    <td>
                      {log.feedback_rating === 'UP' ? (
                        <span className="badge badge-emerald" style={{ fontSize: 11 }}>
                          <ThumbsUp size={11} />
                          Hữu ích
                        </span>
                      ) : log.feedback_rating === 'DOWN' ? (
                        <span className="badge badge-amber" style={{ fontSize: 11 }}>
                          <ThumbsDown size={11} />
                          Chưa tốt
                        </span>
                      ) : (
                        <span style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>—</span>
                      )}
                    </td>
                    <td style={{ fontSize: 11.5, color: 'var(--color-text-secondary)' }}>
                      {formatDateTime(log.created_at)}
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => setSelectedLog(log)}
                      >
                        <Eye size={13} />
                        Chi tiết
                      </button>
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
            Hiển thị {logs.length} / {totalLogs} lượt gọi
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

      {/* Technical Trace Slide-Over */}
      {selectedLog && (
        <div
          className="slideover-backdrop"
          onClick={(e) => {
            if (e.target === e.currentTarget) setSelectedLog(null);
          }}
        >
          <aside className="slideover-panel" role="dialog" aria-label="Chi tiết kỹ thuật lượt gọi Chatbot AI">
            <div className="slideover-header">
              <div>
                <h2 style={{ margin: 0, fontSize: 15.5 }}>
                  Chi tiết lượt gọi: {selectedLog.command_or_intent || selectedLog.route_type}
                </h2>
                <div style={{ fontSize: 12, color: 'var(--color-text-muted)', marginTop: 2 }}>
                  {selectedLog.user_email || 'Khách (Guest)'} • {formatDateTime(selectedLog.created_at)}
                </div>
              </div>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                aria-label="Đóng"
                onClick={() => setSelectedLog(null)}
              >
                <X size={16} />
              </button>
            </div>

            <div className="slideover-body" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div
                className="card-elevated"
                style={{ padding: 12, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, fontSize: 12.5 }}
              >
                <div>
                  <div style={{ color: 'var(--color-text-muted)', fontSize: 11.5 }}>Trạng thái</div>
                  <strong>{STATUS_BADGE[selectedLog.status]?.label || selectedLog.status}</strong>
                </div>
                <div>
                  <div style={{ color: 'var(--color-text-muted)', fontSize: 11.5 }}>Nhánh xử lý</div>
                  <strong>{ROUTE_LABELS[selectedLog.route_type] || selectedLog.route_type}</strong>
                </div>
                <div>
                  <div style={{ color: 'var(--color-text-muted)', fontSize: 11.5 }}>Nhà cung cấp / Model</div>
                  <strong>
                    {selectedLog.llm_provider || 'deterministic'}
                    {selectedLog.llm_model ? ` (${selectedLog.llm_model})` : ''}
                  </strong>
                </div>
                <div>
                  <div style={{ color: 'var(--color-text-muted)', fontSize: 11.5 }}>Độ trễ / TTFT</div>
                  <strong>
                    {selectedLog.latency_ms} ms
                    {selectedLog.ttft_ms != null ? ` (TTFT: ${selectedLog.ttft_ms} ms)` : ''}
                  </strong>
                </div>
                <div>
                  <div style={{ color: 'var(--color-text-muted)', fontSize: 11.5 }}>Tokens (Vào / Ra / Tổng)</div>
                  <strong>
                    {selectedLog.input_tokens ?? 0} / {selectedLog.output_tokens ?? 0} /{' '}
                    {selectedLog.total_tokens ?? 0}
                  </strong>
                </div>
                <div>
                  <div style={{ color: 'var(--color-text-muted)', fontSize: 11.5 }}>Quyết định HITL</div>
                  <strong>
                    {selectedLog.hitl_decision
                      ? `${selectedLog.hitl_decision}${selectedLog.hitl_tool_name ? ` (${selectedLog.hitl_tool_name})` : ''}`
                      : 'Không áp dụng'}
                  </strong>
                </div>
              </div>

              {(selectedLog.request_id || selectedLog.thread_id) && (
                <div className="card-elevated" style={{ padding: 12, fontSize: 12, display: 'flex', flexDirection: 'column', gap: 4 }}>
                  {selectedLog.request_id && (
                    <div>
                      <span style={{ color: 'var(--color-text-muted)' }}>Request ID: </span>
                      <code style={{ fontFamily: 'var(--font-mono)' }}>{selectedLog.request_id}</code>
                    </div>
                  )}
                  {selectedLog.thread_id && (
                    <div>
                      <span style={{ color: 'var(--color-text-muted)' }}>Thread ID: </span>
                      <code style={{ fontFamily: 'var(--font-mono)' }}>{selectedLog.thread_id}</code>
                    </div>
                  )}
                </div>
              )}

              {/* Tool Calls Timeline */}
              <div className="card-elevated" style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12.5, fontWeight: 600 }}>
                  <Wrench size={13} />
                  <span>Công cụ đã gọi ({selectedLog.tool_calls.length})</span>
                </div>
                {selectedLog.tool_calls.length === 0 ? (
                  <div style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>
                    Không có công cụ ngoài nào được kích hoạt trong lượt này.
                  </div>
                ) : (
                  selectedLog.tool_calls.map((tc, i) => (
                    <div
                      key={`${tc.name}-${i}`}
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        fontSize: 12,
                        padding: '6px 8px',
                        borderRadius: 6,
                        backgroundColor: 'var(--color-bg-surface)',
                        border: '1px solid var(--color-border-subtle)',
                      }}
                    >
                      <code style={{ fontFamily: 'var(--font-mono)' }}>{tc.name}</code>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        <span className={`badge ${tc.status === 'ok' ? 'badge-emerald' : 'badge-amber'}`} style={{ fontSize: 10.5 }}>
                          {tc.status}
                        </span>
                        <span style={{ color: 'var(--color-text-muted)' }}>{tc.duration_ms} ms</span>
                      </div>
                    </div>
                  ))
                )}
              </div>

              {/* Error Diagnostics */}
              {selectedLog.error_type && (
                <div className="card-elevated" style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 6 }}>
                  <div style={{ fontSize: 12.5, fontWeight: 600 }}>Chẩn đoán lỗi kỹ thuật</div>
                  <div>
                    <span className="badge badge-amber">{selectedLog.error_type}</span>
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
                    {selectedLog.error_message || 'Không có thông điệp lỗi chi tiết.'}
                  </pre>
                </div>
              )}

              {/* User Feedback */}
              {selectedLog.feedback_rating && (
                <div className="card-elevated" style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 6 }}>
                  <div style={{ fontSize: 12.5, fontWeight: 600 }}>Phản hồi từ người dùng</div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span
                      className={`badge ${selectedLog.feedback_rating === 'UP' ? 'badge-emerald' : 'badge-amber'}`}
                    >
                      {selectedLog.feedback_rating === 'UP' ? 'Hữu ích (UP)' : 'Chưa tốt (DOWN)'}
                    </span>
                    {selectedLog.feedback_at && (
                      <span style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>
                        {formatDateTime(selectedLog.feedback_at)}
                      </span>
                    )}
                  </div>
                  {selectedLog.feedback_comment && (
                    <div style={{ fontSize: 12.5, color: 'var(--color-text-secondary)' }}>
                      “{selectedLog.feedback_comment}”
                    </div>
                  )}
                </div>
              )}

              {selectedLog.langsmith_run_url && (
                <a
                  href={selectedLog.langsmith_run_url}
                  target="_blank"
                  rel="noreferrer"
                  className="btn btn-secondary btn-sm"
                  style={{ textDecoration: 'none', alignSelf: 'flex-start' }}
                >
                  <ExternalLink size={13} />
                  Mở trace trên LangSmith
                </a>
              )}
            </div>
          </aside>
        </div>
      )}
    </div>
  );
};
