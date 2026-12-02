import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Clock,
  Edit3,
  Eye,
  EyeOff,
  GitMerge,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { adminApi } from '../../services/api';
import { ApiError } from '../../services/apiClient';
import type {
  AdminJobBulkImportResponse,
  AdminJobDuplicateGroup,
  AdminJobItem,
  AdminJobStatus,
  AdminJobUpsertPayload,
  AdminMutableJobStatus,
} from '../../types/api';

interface AdminJobsViewProps {
  onNotify: (message: string) => void;
}

const STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  ACTIVE: { label: 'Đang hiển thị', cls: 'badge-emerald' },
  HIDDEN: { label: 'Đang ẩn', cls: 'badge-amber' },
  EXPIRED: { label: 'Hết hạn', cls: '' },
  DUPLICATE: { label: 'Đã gộp trùng', cls: 'badge-accent' },
};

function formatDate(iso?: string | null): string {
  if (!iso) return '—';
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

function toDatetimeLocalValue(iso?: string | null): string {
  if (!iso) return '';
  try {
    const d = new Date(iso);
    const pad = (n: number) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
  } catch {
    return '';
  }
}

interface JobFormState {
  title: string;
  company: string;
  location: string;
  employment_type: string;
  is_remote: boolean;
  salary_min: string;
  salary_max: string;
  salary_currency: 'VND' | 'USD';
  description: string;
  required_skills: string;
  preferred_skills: string;
  url: string;
  source: string;
  external_id: string;
  status: AdminMutableJobStatus;
  expires_at: string;
}

const EMPTY_FORM: JobFormState = {
  title: '',
  company: '',
  location: '',
  employment_type: 'Full-time',
  is_remote: false,
  salary_min: '',
  salary_max: '',
  salary_currency: 'VND',
  description: '',
  required_skills: '',
  preferred_skills: '',
  url: '',
  source: 'Admin',
  external_id: '',
  status: 'ACTIVE',
  expires_at: '',
};

const SAMPLE_JSON_IMPORT = JSON.stringify(
  [
    {
      title: 'Backend Python Engineer',
      company: 'TechVN Corp',
      location: 'Hà Nội',
      employment_type: 'Full-time',
      is_remote: true,
      salary_min: 25000000,
      salary_max: 40000000,
      salary_currency: 'VND',
      required_skills: ['Python', 'FastAPI', 'PostgreSQL'],
      source: 'BulkImport',
    },
  ],
  null,
  2,
);

const SAMPLE_CSV_IMPORT =
  'title,company,location,employment_type,is_remote,salary_min,salary_max,salary_currency,required_skills,source\n' +
  'Senior React Developer,Fintech Studio,TP. Hồ Chí Minh,Full-time,true,2000,3200,USD,React;TypeScript;Next.js,BulkImport';

export const AdminJobsView: React.FC<AdminJobsViewProps> = ({ onNotify }) => {
  const [activeTab, setActiveTab] = useState<'list' | 'duplicates'>('list');

  // List state
  const [items, setItems] = useState<AdminJobItem[]>([]);
  const [totalItems, setTotalItems] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [searchInput, setSearchInput] = useState('');
  const [appliedSearch, setAppliedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<AdminJobStatus | ''>('');
  const [sourceFilter, setSourceFilter] = useState('');
  const [currencyFilter, setCurrencyFilter] = useState<'VND' | 'USD' | ''>('');
  const [hasSalaryFilter, setHasSalaryFilter] = useState<'all' | 'yes' | 'no'>('all');
  const [sortOption, setSortOption] = useState<'created_desc' | 'title_asc' | 'salary_desc'>('created_desc');

  // Upsert modal
  const [formModalOpen, setFormModalOpen] = useState(false);
  const [editingJob, setEditingJob] = useState<AdminJobItem | null>(null);
  const [form, setForm] = useState<JobFormState>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [savingForm, setSavingForm] = useState(false);

  // Delete confirm modal
  const [deletingJob, setDeletingJob] = useState<AdminJobItem | null>(null);
  const [deletingBusy, setDeletingBusy] = useState(false);

  // Expire overdue action
  const [expiringBusy, setExpiringBusy] = useState(false);

  // Bulk import modal
  const [bulkOpen, setBulkOpen] = useState(false);
  const [bulkMode, setBulkMode] = useState<'json' | 'csv'>('json');
  const [bulkText, setBulkText] = useState(SAMPLE_JSON_IMPORT);
  const [bulkPolicy, setBulkPolicy] = useState<'skip' | 'update'>('skip');
  const [bulkBusy, setBulkBusy] = useState(false);
  const [bulkError, setBulkError] = useState<string | null>(null);
  const [bulkResult, setBulkResult] = useState<AdminJobBulkImportResponse | null>(null);

  // Duplicates state
  const [dupGroups, setDupGroups] = useState<AdminJobDuplicateGroup[]>([]);
  const [loadingDups, setLoadingDups] = useState(false);
  const [selectedPrimaryByKey, setSelectedPrimaryByKey] = useState<Record<string, string>>({});
  const [mergeTargetGroup, setMergeTargetGroup] = useState<AdminJobDuplicateGroup | null>(null);
  const [mergeReason, setMergeReason] = useState('');
  const [mergingBusy, setMergingBusy] = useState(false);

  const loadJobs = useCallback(async () => {
    setLoading(true);
    setError(null);
    const sortBy =
      sortOption === 'title_asc' ? 'title' : sortOption === 'salary_desc' ? 'salary_max' : 'created_at';
    const sortOrder = sortOption === 'title_asc' ? 'asc' : 'desc';
    try {
      const res = await adminApi.listJobs({
        page,
        pageSize: 15,
        search: appliedSearch,
        status: statusFilter,
        source: sourceFilter,
        salaryCurrency: currencyFilter,
        hasSalary: hasSalaryFilter,
        sortBy,
        sortOrder,
      });
      setItems(res.items);
      setTotalItems(res.total_items);
      setTotalPages(res.total_pages);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : 'Không thể tải danh sách việc làm.');
    } finally {
      setLoading(false);
    }
  }, [page, appliedSearch, statusFilter, sourceFilter, currencyFilter, hasSalaryFilter, sortOption]);

  const loadDuplicates = useCallback(async () => {
    setLoadingDups(true);
    try {
      const res = await adminApi.listDuplicateJobs();
      setDupGroups(res.groups);
      const defaults: Record<string, string> = {};
      for (const grp of res.groups) {
        if (grp.jobs.length > 0) {
          defaults[`${grp.match_type}:${grp.match_key}`] = grp.jobs[0].id;
        }
      }
      setSelectedPrimaryByKey(defaults);
    } catch (err) {
      onNotify(err instanceof ApiError ? err.detail : 'Không thể tải danh sách việc làm trùng lặp.');
    } finally {
      setLoadingDups(false);
    }
  }, [onNotify]);

  useEffect(() => {
    if (activeTab === 'list') {
      void loadJobs();
    } else {
      void loadDuplicates();
    }
  }, [activeTab, loadJobs, loadDuplicates]);

  const openCreateModal = () => {
    setEditingJob(null);
    setForm(EMPTY_FORM);
    setFormError(null);
    setFormModalOpen(true);
  };

  const openEditModal = (job: AdminJobItem) => {
    setEditingJob(job);
    const safeStatus: AdminMutableJobStatus =
      job.status === 'HIDDEN' || job.status === 'EXPIRED' ? job.status : 'ACTIVE';
    setForm({
      title: job.title,
      company: job.company,
      location: job.location || '',
      employment_type: job.employment_type || 'Full-time',
      is_remote: Boolean(job.is_remote),
      salary_min: job.salary_min != null ? String(job.salary_min) : '',
      salary_max: job.salary_max != null ? String(job.salary_max) : '',
      salary_currency: job.salary_currency === 'USD' ? 'USD' : 'VND',
      description: job.description || '',
      required_skills: (job.required_skills || []).join(', '),
      preferred_skills: (job.preferred_skills || []).join(', '),
      url: job.url || '',
      source: job.source || 'Admin',
      external_id: job.external_id || '',
      status: safeStatus,
      expires_at: toDatetimeLocalValue(job.expires_at),
    });
    setFormError(null);
    setFormModalOpen(true);
  };

  const handleSubmitForm = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const minNum = form.salary_min.trim() ? Number(form.salary_min.trim()) : null;
    const maxNum = form.salary_max.trim() ? Number(form.salary_max.trim()) : null;
    if ((minNum !== null && Number.isNaN(minNum)) || (maxNum !== null && Number.isNaN(maxNum))) {
      setFormError('Mức lương tối thiểu / tối đa phải là số nguyên hợp lệ.');
      return;
    }
    if (minNum !== null && maxNum !== null && minNum > maxNum) {
      setFormError('Lương tối thiểu không được lớn hơn lương tối đa.');
      return;
    }

    const payload: AdminJobUpsertPayload = {
      title: form.title.trim(),
      company: form.company.trim(),
      location: form.location.trim() || null,
      employment_type: form.employment_type.trim() || 'Full-time',
      is_remote: form.is_remote,
      salary_min: minNum !== null ? Math.round(minNum) : null,
      salary_max: maxNum !== null ? Math.round(maxNum) : null,
      salary_currency: form.salary_currency,
      description: form.description.trim() || null,
      required_skills: form.required_skills
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
      preferred_skills: form.preferred_skills
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
      url: form.url.trim() || null,
      source: form.source.trim() || 'Admin',
      external_id: form.external_id.trim() || null,
      status: form.status,
      expires_at: form.expires_at ? new Date(form.expires_at).toISOString() : null,
    };

    setSavingForm(true);
    try {
      if (editingJob) {
        await adminApi.updateJob(editingJob.id, payload);
        onNotify(`Đã cập nhật tin tuyển dụng "${payload.title}".`);
      } else {
        await adminApi.createJob(payload);
        onNotify(`Đã thêm tin tuyển dụng "${payload.title}".`);
      }
      setFormModalOpen(false);
      await loadJobs();
    } catch (err) {
      setFormError(err instanceof ApiError ? err.detail : 'Không thể lưu tin tuyển dụng.');
    } finally {
      setSavingForm(false);
    }
  };

  const handleToggleStatus = async (job: AdminJobItem, nextStatus: AdminMutableJobStatus) => {
    try {
      await adminApi.updateJobStatus(job.id, { status: nextStatus });
      onNotify(
        nextStatus === 'ACTIVE'
          ? `Đã hiển thị lại "${job.title}".`
          : nextStatus === 'HIDDEN'
            ? `Đã ẩn tin "${job.title}".`
            : `Đã đánh dấu hết hạn "${job.title}".`,
      );
      await loadJobs();
    } catch (err) {
      onNotify(err instanceof ApiError ? err.detail : 'Không thể thay đổi trạng thái tin tuyển dụng.');
    }
  };

  const handleConfirmDelete = async () => {
    if (!deletingJob) return;
    setDeletingBusy(true);
    try {
      const res = await adminApi.deleteJob(deletingJob.id);
      onNotify(res.message);
      setDeletingJob(null);
      await loadJobs();
    } catch (err) {
      onNotify(err instanceof ApiError ? err.detail : 'Không thể xóa tin tuyển dụng.');
    } finally {
      setDeletingBusy(false);
    }
  };

  const handleExpireOverdue = async () => {
    setExpiringBusy(true);
    try {
      const res = await adminApi.expireOverdueJobs();
      onNotify(
        res.expired_count > 0
          ? `Đã chuyển ${res.expired_count} tin quá hạn sang trạng thái Hết hạn.`
          : 'Không có tin tuyển dụng nào đang quá hạn.',
      );
      await loadJobs();
    } catch (err) {
      onNotify(err instanceof ApiError ? err.detail : 'Không thể quét tin quá hạn.');
    } finally {
      setExpiringBusy(false);
    }
  };

  const handleBulkFileUpload = (file: File | null) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const content = String(reader.result || '');
      setBulkText(content);
      if (file.name.toLowerCase().endsWith('.csv')) {
        setBulkMode('csv');
      } else if (file.name.toLowerCase().endsWith('.json')) {
        setBulkMode('json');
      }
    };
    reader.readAsText(file, 'utf-8');
  };

  const handleBulkImportSubmit = async () => {
    setBulkError(null);
    setBulkResult(null);
    setBulkBusy(true);
    try {
      if (bulkMode === 'json') {
        let parsed: unknown;
        try {
          parsed = JSON.parse(bulkText);
        } catch {
          setBulkError('Nội dung JSON không hợp lệ. Vui lòng kiểm tra cú pháp mảng JSON.');
          setBulkBusy(false);
          return;
        }
        const itemsArr = Array.isArray(parsed)
          ? parsed
          : typeof parsed === 'object' && parsed !== null && Array.isArray((parsed as { items?: unknown }).items)
            ? (parsed as { items: Array<Record<string, unknown>> }).items
            : null;
        if (!itemsArr) {
          setBulkError('JSON cần là một mảng các đối tượng việc làm (hoặc đối tượng có trường "items").');
          setBulkBusy(false);
          return;
        }
        const res = await adminApi.bulkImportJobs({
          items: itemsArr as Array<Record<string, unknown>>,
          on_duplicate: bulkPolicy,
        });
        setBulkResult(res);
        onNotify(`Nhập hàng loạt xong: +${res.created_count} mới, ${res.updated_count} cập nhật, ${res.skipped_count} bỏ qua.`);
      } else {
        const res = await adminApi.bulkImportJobs({
          csv_content: bulkText,
          on_duplicate: bulkPolicy,
        });
        setBulkResult(res);
        onNotify(`Nhập CSV xong: +${res.created_count} mới, ${res.updated_count} cập nhật, ${res.skipped_count} bỏ qua.`);
      }
      await loadJobs();
    } catch (err) {
      setBulkError(err instanceof ApiError ? err.detail : 'Không thể nhập hàng loạt việc làm.');
    } finally {
      setBulkBusy(false);
    }
  };

  const handleConfirmMerge = async () => {
    if (!mergeTargetGroup) return;
    const key = `${mergeTargetGroup.match_type}:${mergeTargetGroup.match_key}`;
    const primaryId = selectedPrimaryByKey[key] || mergeTargetGroup.jobs[0]?.id;
    const duplicateIds = mergeTargetGroup.jobs
      .filter((j) => j.id !== primaryId)
      .map((j) => j.id);
    if (!primaryId || duplicateIds.length === 0) return;

    setMergingBusy(true);
    try {
      const res = await adminApi.mergeDuplicateJobs({
        primary_job_id: primaryId,
        duplicate_job_ids: duplicateIds,
        reason: mergeReason.trim() || null,
      });
      onNotify(res.message);
      setMergeTargetGroup(null);
      setMergeReason('');
      await loadDuplicates();
    } catch (err) {
      onNotify(err instanceof ApiError ? err.detail : 'Không thể gộp các tin trùng lặp.');
    } finally {
      setMergingBusy(false);
    }
  };

  return (
    <div className="admin-content-wrap">
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Quản lý kho việc làm</h1>
          <p className="page-subtitle">
            Kiểm duyệt vòng đời tin tuyển dụng, chuẩn hóa mức lương, nhập hàng loạt và gộp tin trùng lặp an toàn.
          </p>
        </div>
        <div className="header-actions" style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={expiringBusy}
            onClick={() => void handleExpireOverdue()}
            title="Chuyển toàn bộ việc làm quá hạn hiển thị sang trạng thái Hết hạn"
          >
            <Clock size={13} />
            {expiringBusy ? 'Đang quét...' : 'Quét hết hạn'}
          </button>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => {
              setBulkResult(null);
              setBulkError(null);
              setBulkOpen(true);
            }}
          >
            <Upload size={13} />
            Nhập hàng loạt
          </button>
          <button type="button" className="btn btn-primary btn-sm" onClick={openCreateModal}>
            <Plus size={14} />
            Thêm việc làm
          </button>
        </div>
      </div>

      {/* Mode tabs */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
        <div className="currency-toggle" role="tablist" aria-label="Chế độ quản lý việc làm">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'list'}
            className={`currency-toggle-btn ${activeTab === 'list' ? 'active' : ''}`}
            onClick={() => setActiveTab('list')}
          >
            Danh sách việc làm ({totalItems})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'duplicates'}
            className={`currency-toggle-btn ${activeTab === 'duplicates' ? 'active' : ''}`}
            onClick={() => setActiveTab('duplicates')}
          >
            <GitMerge size={12} style={{ marginRight: 4, verticalAlign: '-1px' }} />
            Rà soát trùng lặp {dupGroups.length > 0 ? `(${dupGroups.length})` : ''}
          </button>
        </div>

        <button
          type="button"
          className="btn btn-ghost btn-sm"
          onClick={() => (activeTab === 'list' ? void loadJobs() : void loadDuplicates())}
        >
          <RefreshCw size={13} />
          Làm mới
        </button>
      </div>

      {activeTab === 'list' ? (
        <>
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
                placeholder="Tìm tiêu đề, công ty hoặc địa điểm..."
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
              />
            </div>

            <select
              className="input"
              style={{ width: 148 }}
              aria-label="Lọc trạng thái việc làm"
              value={statusFilter}
              onChange={(e) => {
                setPage(1);
                setStatusFilter(e.target.value as AdminJobStatus | '');
              }}
            >
              <option value="">Tất cả trạng thái</option>
              <option value="ACTIVE">Đang hiển thị</option>
              <option value="HIDDEN">Đang ẩn</option>
              <option value="EXPIRED">Hết hạn</option>
              <option value="DUPLICATE">Đã gộp trùng</option>
            </select>

            <select
              className="input"
              style={{ width: 145 }}
              aria-label="Lọc trạng thái mức lương"
              value={hasSalaryFilter}
              onChange={(e) => {
                setPage(1);
                setHasSalaryFilter(e.target.value as 'all' | 'yes' | 'no');
              }}
            >
              <option value="all">Mọi mức lương</option>
              <option value="yes">Có mức lương</option>
              <option value="no">Thỏa thuận</option>
            </select>

            <select
              className="input"
              style={{ width: 120 }}
              aria-label="Lọc tiền tệ"
              value={currencyFilter}
              onChange={(e) => {
                setPage(1);
                setCurrencyFilter(e.target.value as 'VND' | 'USD' | '');
              }}
            >
              <option value="">Mọi tiền tệ</option>
              <option value="VND">VND</option>
              <option value="USD">USD</option>
            </select>

            <input
              type="text"
              className="input"
              style={{ width: 125 }}
              placeholder="Nguồn (vd Admin)"
              value={sourceFilter}
              onChange={(e) => {
                setPage(1);
                setSourceFilter(e.target.value);
              }}
            />

            <select
              className="input"
              style={{ width: 155 }}
              aria-label="Sắp xếp"
              value={sortOption}
              onChange={(e) => {
                setPage(1);
                setSortOption(e.target.value as 'created_desc' | 'title_asc' | 'salary_desc');
              }}
            >
              <option value="created_desc">Mới nhất trước</option>
              <option value="salary_desc">Lương cao trước</option>
              <option value="title_asc">Tiêu đề A-Z</option>
            </select>

            <button type="submit" className="btn btn-primary btn-sm">
              Tìm kiếm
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

          {/* Jobs Table */}
          <div className="card admin-table-wrap">
            {loading ? (
              <div className="empty-state">Đang tải danh sách việc làm...</div>
            ) : items.length === 0 ? (
              <div className="empty-state">Không tìm thấy tin tuyển dụng phù hợp bộ lọc hiện tại.</div>
            ) : (
              <table className="admin-table">
                <thead>
                  <tr>
                    <th>Công việc & công ty</th>
                    <th>Mức lương</th>
                    <th>Trạng thái</th>
                    <th>Nguồn / hạn</th>
                    <th>Lượt lưu</th>
                    <th style={{ textAlign: 'right' }}>Thao tác</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((job) => {
                    const st = STATUS_BADGE[job.status] || { label: job.status, cls: '' };
                    return (
                      <tr key={job.id}>
                        <td>
                          <div style={{ fontWeight: 600, fontSize: 13 }}>{job.title}</div>
                          <div style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>
                            {job.company}
                            {job.location ? ` • ${job.location}` : ''}
                            {job.is_remote ? ' • Remote' : ''}
                          </div>
                        </td>
                        <td>
                          {job.salary_range ? (
                            <span className="badge badge-emerald" style={{ fontSize: 11.5 }}>
                              {job.salary_range}
                            </span>
                          ) : (
                            <span style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>Thỏa thuận</span>
                          )}
                        </td>
                        <td>
                          <span className={`badge ${st.cls}`} style={{ fontSize: 11 }}>
                            {st.label}
                          </span>
                        </td>
                        <td>
                          <div style={{ fontSize: 12.5 }}>{job.source}</div>
                          <div style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>
                            Hạn: {formatDate(job.expires_at)}
                          </div>
                        </td>
                        <td style={{ fontSize: 12.5, fontWeight: 600 }}>{job.saved_count}</td>
                        <td>
                          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 6 }}>
                            <button
                              type="button"
                              className="btn btn-ghost btn-sm"
                              title="Chỉnh sửa việc làm"
                              onClick={() => openEditModal(job)}
                            >
                              <Edit3 size={13} />
                              Sửa
                            </button>
                            {job.status === 'ACTIVE' ? (
                              <button
                                type="button"
                                className="btn btn-ghost btn-sm"
                                title="Ẩn khỏi kết quả tìm kiếm ứng viên"
                                onClick={() => void handleToggleStatus(job, 'HIDDEN')}
                              >
                                <EyeOff size={13} />
                                Ẩn
                              </button>
                            ) : job.status !== 'DUPLICATE' ? (
                              <button
                                type="button"
                                className="btn btn-ghost btn-sm"
                                title="Hiển thị lại tin tuyển dụng"
                                onClick={() => void handleToggleStatus(job, 'ACTIVE')}
                              >
                                <Eye size={13} />
                                Hiện
                              </button>
                            ) : null}
                            <button
                              type="button"
                              className="btn btn-ghost btn-sm"
                              style={{ color: 'var(--color-amber-text)' }}
                              title="Xóa tin tuyển dụng"
                              onClick={() => setDeletingJob(job)}
                            >
                              <Trash2 size={13} />
                            </button>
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
                Hiển thị {items.length} / {totalItems} việc làm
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
        </>
      ) : (
        /* Duplicates Review Tab */
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {loadingDups ? (
            <div className="card empty-state">Đang quét các cụm việc làm trùng lặp...</div>
          ) : dupGroups.length === 0 ? (
            <div className="card empty-state">
              Tuyệt vời! Không phát hiện cụm việc làm nào bị trùng lặp trong hệ thống.
            </div>
          ) : (
            dupGroups.map((group) => {
              const gKey = `${group.match_type}:${group.match_key}`;
              const selectedPrimary = selectedPrimaryByKey[gKey] || group.jobs[0]?.id;
              return (
                <div key={gKey} className="card" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span className="badge badge-amber" style={{ fontSize: 11 }}>
                        {group.jobs.length} bản ghi trùng
                      </span>
                      <span style={{ fontSize: 12.5, color: 'var(--color-text-secondary)' }}>
                        Khớp theo:{' '}
                        <strong>
                          {group.match_type === 'canonical_hash' ? 'Tiêu đề + Công ty + Địa điểm' : `Mã nguồn (${group.match_key})`}
                        </strong>
                      </span>
                    </div>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => {
                        setMergeTargetGroup(group);
                        setMergeReason('');
                      }}
                    >
                      <GitMerge size={13} />
                      Gộp vào bản ghi chính
                    </button>
                  </div>

                  <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {group.jobs.map((member) => {
                      const isPrimary = selectedPrimary === member.id;
                      return (
                        <label
                          key={member.id}
                          className="card-elevated"
                          style={{
                            padding: '10px 12px',
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            gap: 12,
                            cursor: 'pointer',
                            borderColor: isPrimary ? 'var(--color-brand)' : undefined,
                          }}
                        >
                          <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
                            <input
                              type="radio"
                              name={`primary-${gKey}`}
                              checked={isPrimary}
                              onChange={() =>
                                setSelectedPrimaryByKey((prev) => ({ ...prev, [gKey]: member.id }))
                              }
                            />
                            <div style={{ minWidth: 0 }}>
                              <div style={{ fontWeight: 600, fontSize: 13 }}>
                                {member.title}{' '}
                                {isPrimary && (
                                  <span className="badge badge-accent" style={{ fontSize: 10.5, marginLeft: 4 }}>
                                    Bản ghi chính
                                  </span>
                                )}
                              </div>
                              <div style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>
                                {member.company} • {member.location || 'Không rõ địa điểm'} • Nguồn: {member.source} • Tạo lúc {formatDate(member.created_at)}
                              </div>
                            </div>
                          </div>

                          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexShrink: 0, flexWrap: 'wrap' }}>
                            <span className={`badge ${member.has_salary ? 'badge-emerald' : ''}`} style={{ fontSize: 11 }}>
                              {member.salary_range || 'Thỏa thuận'}
                            </span>
                            <span className="badge" style={{ fontSize: 11 }}>
                              {member.skills_count} kỹ năng
                            </span>
                            <span className="badge" style={{ fontSize: 11 }}>
                              {member.saved_count} lượt lưu
                            </span>
                          </div>
                        </label>
                      );
                    })}
                  </div>
                </div>
              );
            })
          )}
        </div>
      )}

      {/* Create / Edit Job Modal */}
      {formModalOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label={editingJob ? 'Chỉnh sửa việc làm' : 'Thêm việc làm mới'}>
          <div className="modal-card" style={{ maxWidth: 640, maxHeight: '90vh', overflowY: 'auto' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h2 style={{ margin: 0, fontSize: 16 }}>
                {editingJob ? 'Chỉnh sửa tin tuyển dụng' : 'Thêm tin tuyển dụng mới'}
              </h2>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => setFormModalOpen(false)}
                aria-label="Đóng"
              >
                <X size={16} />
              </button>
            </div>

            {formError && (
              <div
                style={{
                  padding: '9px 12px',
                  borderRadius: 8,
                  background: 'var(--color-amber-bg)',
                  color: 'var(--color-amber-text)',
                  fontSize: 12.5,
                }}
              >
                {formError}
              </div>
            )}

            <form onSubmit={handleSubmitForm} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Tiêu đề công việc *</label>
                  <input
                    className="input"
                    required
                    value={form.title}
                    onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
                  />
                </div>
                <div>
                  <label className="form-label">Công ty *</label>
                  <input
                    className="input"
                    required
                    value={form.company}
                    onChange={(e) => setForm((f) => ({ ...f, company: e.target.value }))}
                  />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Địa điểm</label>
                  <input
                    className="input"
                    placeholder="Hà Nội, TP.HCM..."
                    value={form.location}
                    onChange={(e) => setForm((f) => ({ ...f, location: e.target.value }))}
                  />
                </div>
                <div>
                  <label className="form-label">Hình thức</label>
                  <input
                    className="input"
                    value={form.employment_type}
                    onChange={(e) => setForm((f) => ({ ...f, employment_type: e.target.value }))}
                  />
                </div>
                <div>
                  <label className="form-label">Trạng thái</label>
                  <select
                    className="input"
                    value={form.status}
                    onChange={(e) =>
                      setForm((f) => ({ ...f, status: e.target.value as AdminMutableJobStatus }))
                    }
                  >
                    <option value="ACTIVE">Đang hiển thị (ACTIVE)</option>
                    <option value="HIDDEN">Đang ẩn (HIDDEN)</option>
                    <option value="EXPIRED">Hết hạn (EXPIRED)</option>
                  </select>
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 110px', gap: 10 }}>
                <div>
                  <label className="form-label">Lương tối thiểu</label>
                  <input
                    type="number"
                    min={0}
                    className="input"
                    placeholder="VD: 20000000"
                    value={form.salary_min}
                    onChange={(e) => setForm((f) => ({ ...f, salary_min: e.target.value }))}
                  />
                </div>
                <div>
                  <label className="form-label">Lương tối đa</label>
                  <input
                    type="number"
                    min={0}
                    className="input"
                    placeholder="VD: 35000000"
                    value={form.salary_max}
                    onChange={(e) => setForm((f) => ({ ...f, salary_max: e.target.value }))}
                  />
                </div>
                <div>
                  <label className="form-label">Tiền tệ</label>
                  <select
                    className="input"
                    value={form.salary_currency}
                    onChange={(e) =>
                      setForm((f) => ({ ...f, salary_currency: e.target.value as 'VND' | 'USD' }))
                    }
                  >
                    <option value="VND">VND</option>
                    <option value="USD">USD</option>
                  </select>
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Kỹ năng bắt buộc (phân cách dấu phẩy)</label>
                  <input
                    className="input"
                    placeholder="Python, FastAPI, PostgreSQL"
                    value={form.required_skills}
                    onChange={(e) => setForm((f) => ({ ...f, required_skills: e.target.value }))}
                  />
                </div>
                <div>
                  <label className="form-label">Kỹ năng ưu tiên</label>
                  <input
                    className="input"
                    placeholder="Docker, Redis, AWS"
                    value={form.preferred_skills}
                    onChange={(e) => setForm((f) => ({ ...f, preferred_skills: e.target.value }))}
                  />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 10 }}>
                <div>
                  <label className="form-label">Nguồn tin</label>
                  <input
                    className="input"
                    value={form.source}
                    onChange={(e) => setForm((f) => ({ ...f, source: e.target.value }))}
                  />
                </div>
                <div>
                  <label className="form-label">Hạn hiển thị (tùy chọn)</label>
                  <input
                    type="datetime-local"
                    className="input"
                    value={form.expires_at}
                    onChange={(e) => setForm((f) => ({ ...f, expires_at: e.target.value }))}
                  />
                </div>
                <div style={{ display: 'flex', alignItems: 'flex-end', paddingBottom: 8 }}>
                  <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, cursor: 'pointer' }}>
                    <input
                      type="checkbox"
                      checked={form.is_remote}
                      onChange={(e) => setForm((f) => ({ ...f, is_remote: e.target.checked }))}
                    />
                    Làm việc từ xa (Remote)
                  </label>
                </div>
              </div>

              <div>
                <label className="form-label">Đường dẫn gốc (URL)</label>
                <input
                  className="input"
                  placeholder="https://..."
                  value={form.url}
                  onChange={(e) => setForm((f) => ({ ...f, url: e.target.value }))}
                />
              </div>

              <div>
                <label className="form-label">Mô tả công việc</label>
                <textarea
                  className="input"
                  rows={4}
                  value={form.description}
                  onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 4 }}>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => setFormModalOpen(false)}>
                  Hủy
                </button>
                <button type="submit" className="btn btn-primary btn-sm" disabled={savingForm}>
                  {savingForm ? 'Đang lưu...' : editingJob ? 'Lưu thay đổi' : 'Tạo việc làm'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Bulk Import Modal */}
      {bulkOpen && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Nhập hàng loạt việc làm">
          <div className="modal-card" style={{ maxWidth: 640, maxHeight: '90vh', overflowY: 'auto' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <h2 style={{ margin: 0, fontSize: 16 }}>Nhập hàng loạt việc làm (JSON / CSV)</h2>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setBulkOpen(false)}>
                <X size={16} />
              </button>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
              <div className="currency-toggle">
                <button
                  type="button"
                  className={`currency-toggle-btn ${bulkMode === 'json' ? 'active' : ''}`}
                  onClick={() => {
                    setBulkMode('json');
                    if (bulkText === SAMPLE_CSV_IMPORT) setBulkText(SAMPLE_JSON_IMPORT);
                  }}
                >
                  JSON
                </button>
                <button
                  type="button"
                  className={`currency-toggle-btn ${bulkMode === 'csv' ? 'active' : ''}`}
                  onClick={() => {
                    setBulkMode('csv');
                    if (bulkText === SAMPLE_JSON_IMPORT) setBulkText(SAMPLE_CSV_IMPORT);
                  }}
                >
                  CSV
                </button>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <label style={{ fontSize: 12.5, color: 'var(--color-text-secondary)' }}>Khi gặp trùng:</label>
                <select
                  className="input"
                  style={{ width: 140 }}
                  value={bulkPolicy}
                  onChange={(e) => setBulkPolicy(e.target.value as 'skip' | 'update')}
                >
                  <option value="skip">Bỏ qua (skip)</option>
                  <option value="update">Cập nhật (update)</option>
                </select>
              </div>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <input
                type="file"
                accept=".json,.csv,application/json,text/csv"
                onChange={(e) => handleBulkFileUpload(e.target.files?.[0] || null)}
                style={{ fontSize: 12.5 }}
              />
              <span style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>Tối đa 200 việc làm / lần</span>
            </div>

            <textarea
              className="input"
              rows={9}
              style={{ fontFamily: 'var(--font-mono)', fontSize: 12 }}
              value={bulkText}
              onChange={(e) => setBulkText(e.target.value)}
            />

            {bulkError && (
              <div
                style={{
                  padding: '9px 12px',
                  borderRadius: 8,
                  background: 'var(--color-amber-bg)',
                  color: 'var(--color-amber-text)',
                  fontSize: 12.5,
                }}
              >
                {bulkError}
              </div>
            )}

            {bulkResult && (
              <div className="card-elevated" style={{ padding: 12, fontSize: 12.5, display: 'flex', flexDirection: 'column', gap: 6 }}>
                <strong>
                  Kết quả nhập ({bulkResult.total_rows} dòng): +{bulkResult.created_count} tạo mới •{' '}
                  {bulkResult.updated_count} cập nhật • {bulkResult.skipped_count} bỏ qua •{' '}
                  {bulkResult.errors.length} lỗi
                </strong>
                {bulkResult.errors.length > 0 && (
                  <ul style={{ margin: 0, paddingLeft: 18, color: 'var(--color-amber-text)' }}>
                    {bulkResult.errors.slice(0, 6).map((err) => (
                      <li key={err.row_index}>
                        Dòng {err.row_index} {err.title ? `(${err.title})` : ''}: {err.error}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setBulkOpen(false)}>
                Đóng
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={bulkBusy || !bulkText.trim()}
                onClick={() => void handleBulkImportSubmit()}
              >
                {bulkBusy ? 'Đang nhập...' : 'Thực hiện nhập'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deletingJob && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Xác nhận xóa việc làm">
          <div className="modal-card" style={{ maxWidth: 440 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <AlertTriangle size={18} style={{ color: 'var(--color-amber-text)' }} />
              <h2 style={{ margin: 0, fontSize: 15.5 }}>Xác nhận xóa tin tuyển dụng</h2>
            </div>
            <p style={{ margin: 0, fontSize: 13, color: 'var(--color-text-secondary)', lineHeight: 1.55 }}>
              Bạn chắc chắn muốn xóa tin <strong>{deletingJob.title}</strong> ({deletingJob.company})?
              {deletingJob.saved_count > 0 && (
                <>
                  {' '}
                  Hiện có <strong>{deletingJob.saved_count} ứng viên</strong> đang lưu công việc này và liên kết đã lưu sẽ bị xóa theo.
                </>
              )}
            </p>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setDeletingJob(null)}>
                Hủy
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={deletingBusy}
                onClick={() => void handleConfirmDelete()}
              >
                {deletingBusy ? 'Đang xóa...' : 'Xác nhận xóa'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Merge Duplicates Confirm Modal */}
      {mergeTargetGroup && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Xác nhận gộp trùng lặp">
          <div className="modal-card" style={{ maxWidth: 480 }}>
            <h2 style={{ margin: 0, fontSize: 15.5 }}>Xác nhận gộp việc làm trùng lặp</h2>
            <p style={{ margin: 0, fontSize: 13, color: 'var(--color-text-secondary)', lineHeight: 1.55 }}>
              Hệ thống sẽ chuyển toàn bộ lượt lưu việc làm của các ứng viên từ{' '}
              <strong>{mergeTargetGroup.jobs.length - 1} bản ghi phụ</strong> sang bản ghi chính đã chọn (tự động loại trùng nếu ứng viên đã lưu cả hai), đồng thời chuyển bản ghi phụ sang trạng thái <strong>Đã gộp trùng</strong>.
            </p>
            <div>
              <label className="form-label">Ghi chú kiểm toán (tùy chọn)</label>
              <input
                className="input"
                placeholder="VD: Gộp tin đăng trùng nguồn"
                value={mergeReason}
                onChange={(e) => setMergeReason(e.target.value)}
              />
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setMergeTargetGroup(null)}>
                Hủy
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={mergingBusy}
                onClick={() => void handleConfirmMerge()}
              >
                {mergingBusy ? 'Đang gộp...' : 'Xác nhận gộp'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
