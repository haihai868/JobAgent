import React, { useState } from 'react';
import {
  Banknote,
  Bookmark,
  BookmarkCheck,
  Briefcase,
  Building2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Eye,
  FileText,
  Globe,
  MapPin,
  Search,
  Target,
  TrendingUp,
  UserCheck,
} from 'lucide-react';
import type { JobItemResponse } from '../../types/api';

type SearchMode = 'db' | 'web' | 'hybrid';
type SalaryCurrency = 'VND' | 'USD';

interface JobsViewProps {
  jobs: JobItemResponse[];
  totalItems: number;
  page: number;
  totalPages: number;
  loading: boolean;
  isAuthenticated: boolean;
  activeJobId: string | null;
  onSearch: (params: {
    query: string;
    location: string;
    skills: string[];
    remote: boolean | null;
    minSalary: number | null;
    maxSalary: number | null;
    salaryCurrency: SalaryCurrency | null;
    useProfile: boolean;
    searchMode: SearchMode;
    page: number;
  }) => void;
  onOpenDetail: (jobId: string) => void;
  onToggleSave: (jobId: string, currentlySaved: boolean) => void;
  onQuickAction: (action: 'match' | 'gap' | 'cv', job: JobItemResponse, index: number) => void;
  onRequireAuth: () => void;
}

const QUICK_SKILLS = ['Python', 'FastAPI', 'Docker', 'PostgreSQL', 'React', 'TypeScript'];

const SALARY_PRESETS: Record<SalaryCurrency, Array<{ label: string; value: number | null }>> = {
  VND: [
    { label: 'Tất cả', value: null },
    { label: '≥ 15tr', value: 15 },
    { label: '≥ 25tr', value: 25 },
    { label: '≥ 40tr', value: 40 },
  ],
  USD: [
    { label: 'Tất cả', value: null },
    { label: '≥ $1,000', value: 1000 },
    { label: '≥ $2,000', value: 2000 },
    { label: '≥ $3,000', value: 3000 },
  ],
};

function parseSalaryInput(raw: string, currency: SalaryCurrency): number | null {
  const cleaned = raw.trim().replace(/,/g, '');
  if (!cleaned) return null;
  const num = Number(cleaned);
  if (!Number.isFinite(num) || num < 0) return null;
  if (currency === 'VND') {
    return num >= 100000 ? Math.round(num) : Math.round(num * 1_000_000);
  }
  return Math.round(num);
}

export const JobsView: React.FC<JobsViewProps> = ({
  jobs,
  totalItems,
  page,
  totalPages,
  loading,
  isAuthenticated,
  activeJobId,
  onSearch,
  onOpenDetail,
  onToggleSave,
  onQuickAction,
  onRequireAuth,
}) => {
  const [query, setQuery] = useState('');
  const [location, setLocation] = useState('');
  const [selectedSkills, setSelectedSkills] = useState<string[]>([]);
  const [remoteOnly, setRemoteOnly] = useState(false);
  const [searchMode, setSearchMode] = useState<SearchMode>('db');
  const [salaryCurrency, setSalaryCurrency] = useState<SalaryCurrency>('VND');
  const [minSalaryInput, setMinSalaryInput] = useState('');
  const [maxSalaryInput, setMaxSalaryInput] = useState('');
  const [salaryError, setSalaryError] = useState<string | null>(null);

  const runSearch = (
    nextPage = 1,
    useProfile = false,
    overrides?: {
      skills?: string[];
      remote?: boolean;
      mode?: SearchMode;
      currency?: SalaryCurrency;
      minInput?: string;
      maxInput?: string;
    },
  ) => {
    const sk = overrides?.skills ?? selectedSkills;
    const rem = overrides?.remote ?? remoteOnly;
    const mode = overrides?.mode ?? searchMode;
    const cur = overrides?.currency ?? salaryCurrency;
    const minStr = overrides?.minInput !== undefined ? overrides.minInput : minSalaryInput;
    const maxStr = overrides?.maxInput !== undefined ? overrides.maxInput : maxSalaryInput;

    const minVal = parseSalaryInput(minStr, cur);
    const maxVal = parseSalaryInput(maxStr, cur);
    if (minVal !== null && maxVal !== null && minVal > maxVal) {
      setSalaryError('Mức lương tối thiểu không được lớn hơn mức tối đa.');
      return;
    }
    setSalaryError(null);

    const hasSalaryFilter = minVal !== null || maxVal !== null;
    onSearch({
      query: query.trim(),
      location: location.trim(),
      skills: sk,
      remote: rem ? true : null,
      minSalary: minVal,
      maxSalary: maxVal,
      salaryCurrency: hasSalaryFilter ? cur : null,
      useProfile,
      searchMode: mode,
      page: nextPage,
    });
  };

  const toggleSkill = (skill: string) => {
    const exists = selectedSkills.includes(skill);
    const next = exists ? selectedSkills.filter((s) => s !== skill) : [...selectedSkills, skill];
    setSelectedSkills(next);
    runSearch(1, false, { skills: next });
  };

  const toggleRemote = () => {
    const next = !remoteOnly;
    setRemoteOnly(next);
    runSearch(1, false, { remote: next });
  };

  const handleCurrencyChange = (nextCurrency: SalaryCurrency) => {
    if (nextCurrency === salaryCurrency) return;
    const hadSalaryFilter = Boolean(minSalaryInput.trim() || maxSalaryInput.trim());
    setSalaryCurrency(nextCurrency);
    setMinSalaryInput('');
    setMaxSalaryInput('');
    setSalaryError(null);
    if (hadSalaryFilter) {
      runSearch(1, false, { currency: nextCurrency, minInput: '', maxInput: '' });
    }
  };

  const handleSalaryPreset = (presetValue: number | null) => {
    const nextMin = presetValue === null ? '' : String(presetValue);
    setMinSalaryInput(nextMin);
    setMaxSalaryInput('');
    setSalaryError(null);
    runSearch(1, false, { minInput: nextMin, maxInput: '' });
  };

  const handleUseProfile = () => {
    if (!isAuthenticated) {
      onRequireAuth();
      return;
    }
    runSearch(1, true);
  };

  const hasActiveFilters = Boolean(
    query.trim() ||
      location.trim() ||
      selectedSkills.length > 0 ||
      remoteOnly ||
      minSalaryInput.trim() ||
      maxSalaryInput.trim(),
  );

  const presets = SALARY_PRESETS[salaryCurrency];

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Tìm kiếm việc làm</h1>
          <p className="page-subtitle">
            Tra cứu theo vai trò, mức lương và danh mục kỹ năng chuẩn hóa, đánh số thứ tự để tham chiếu nhanh với Chatbot AI.
          </p>
        </div>
        <div className="header-actions">
          <button type="button" className="btn btn-secondary btn-sm" onClick={handleUseProfile}>
            <UserCheck size={14} />
            Điền tiêu chí từ hồ sơ
          </button>
        </div>
      </div>

      {/* Filter Panel */}
      <form
        className="card filter-panel"
        onSubmit={(e) => {
          e.preventDefault();
          runSearch(1, false);
        }}
      >
        <div className="filter-row">
          <div style={{ position: 'relative', flex: 2, minWidth: 220 }}>
            <Search
              size={14}
              style={{
                position: 'absolute',
                left: 11,
                top: 11,
                color: 'var(--color-text-muted)',
              }}
            />
            <input
              className="input"
              style={{ paddingLeft: 32 }}
              type="text"
              placeholder="Chức danh, từ khóa công việc (vd: Backend, Python, AI)..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <div style={{ position: 'relative', flex: 1, minWidth: 150, maxWidth: 210 }}>
            <MapPin
              size={14}
              style={{
                position: 'absolute',
                left: 11,
                top: 11,
                color: 'var(--color-text-muted)',
              }}
            />
            <input
              className="input"
              style={{ paddingLeft: 32 }}
              type="text"
              placeholder="Địa điểm (Hà Nội, TP.HCM...)"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
            />
          </div>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleUseProfile}
            title="Lọc việc làm tự động dựa trên kỹ năng và vai trò trong hồ sơ năng lực"
          >
            <UserCheck size={14} />
            Điền từ hồ sơ
          </button>
          <button type="submit" className="btn btn-primary" disabled={loading}>
            Tìm kiếm
          </button>
        </div>

        <div className="filter-chips-row">
          <span
            style={{
              fontSize: 12,
              color: 'var(--color-text-muted)',
              marginRight: 2,
              display: 'inline-flex',
              alignItems: 'center',
              gap: 4,
            }}
          >
            <Globe size={12} />
            Nguồn:
          </span>
          {(
            [
              { key: 'db', label: 'Kho nội bộ' },
              { key: 'web', label: 'Tìm trên Web' },
              { key: 'hybrid', label: 'Kết hợp tự động' },
            ] as const
          ).map((modeOpt) => (
            <button
              key={modeOpt.key}
              type="button"
              className={`chip-btn ${searchMode === modeOpt.key ? 'active' : ''}`}
              onClick={() => {
                setSearchMode(modeOpt.key);
                runSearch(1, false, { mode: modeOpt.key });
              }}
            >
              {modeOpt.label}
            </button>
          ))}
        </div>

        {/* Salary Filter Row */}
        <div className="salary-filter-row">
          <span
            style={{
              fontSize: 12,
              color: 'var(--color-text-muted)',
              display: 'inline-flex',
              alignItems: 'center',
              gap: 4,
            }}
          >
            <Banknote size={13} />
            Mức lương:
          </span>

          <div className="currency-toggle" role="group" aria-label="Đơn vị tiền tệ lọc lương">
            {(['VND', 'USD'] as const).map((cur) => (
              <button
                key={cur}
                type="button"
                className={`currency-toggle-btn ${salaryCurrency === cur ? 'active' : ''}`}
                onClick={() => handleCurrencyChange(cur)}
              >
                {cur}
              </button>
            ))}
          </div>

          <div style={{ display: 'inline-flex', alignItems: 'center', gap: 5, flexWrap: 'wrap' }}>
            {presets.map((preset) => {
              const isPresetActive =
                preset.value === null
                  ? !minSalaryInput.trim() && !maxSalaryInput.trim()
                  : minSalaryInput.trim() === String(preset.value) && !maxSalaryInput.trim();
              return (
                <button
                  key={preset.label}
                  type="button"
                  className={`chip-btn ${isPresetActive ? 'active' : ''}`}
                  onClick={() => handleSalaryPreset(preset.value)}
                >
                  {preset.label}
                </button>
              );
            })}
          </div>

          <div className="salary-range-inputs">
            <input
              type="number"
              min={0}
              step={salaryCurrency === 'VND' ? 1 : 100}
              className="input salary-num-input"
              aria-label="Mức lương tối thiểu"
              placeholder={salaryCurrency === 'VND' ? 'Từ (tr)' : 'Từ ($)'}
              value={minSalaryInput}
              onChange={(e) => {
                setMinSalaryInput(e.target.value);
                if (salaryError) setSalaryError(null);
              }}
            />
            <span style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>–</span>
            <input
              type="number"
              min={0}
              step={salaryCurrency === 'VND' ? 1 : 100}
              className="input salary-num-input"
              aria-label="Mức lương tối đa"
              placeholder={salaryCurrency === 'VND' ? 'Đến (tr)' : 'Đến ($)'}
              value={maxSalaryInput}
              onChange={(e) => {
                setMaxSalaryInput(e.target.value);
                if (salaryError) setSalaryError(null);
              }}
            />
            <span style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>
              {salaryCurrency === 'VND' ? 'triệu VND' : 'USD'}
            </span>
          </div>
        </div>

        {salaryError && <div className="salary-filter-error">{salaryError}</div>}

        <div className="filter-chips-row">
          <span style={{ fontSize: 12, color: 'var(--color-text-muted)', marginRight: 2 }}>
            Bộ lọc nhanh:
          </span>
          {QUICK_SKILLS.map((skill) => (
            <button
              key={skill}
              type="button"
              className={`chip-btn ${selectedSkills.includes(skill) ? 'active' : ''}`}
              onClick={() => toggleSkill(skill)}
            >
              {skill}
            </button>
          ))}
          <button
            type="button"
            className={`chip-btn ${remoteOnly ? 'active' : ''}`}
            onClick={toggleRemote}
          >
            Làm việc từ xa (Remote)
          </button>
          {hasActiveFilters && (
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              style={{ height: 26, fontSize: 12 }}
              onClick={() => {
                setQuery('');
                setLocation('');
                setSelectedSkills([]);
                setRemoteOnly(false);
                setMinSalaryInput('');
                setMaxSalaryInput('');
                setSalaryError(null);
                onSearch({
                  query: '',
                  location: '',
                  skills: [],
                  remote: null,
                  minSalary: null,
                  maxSalary: null,
                  salaryCurrency: null,
                  useProfile: false,
                  searchMode,
                  page: 1,
                });
              }}
            >
              Xóa bộ lọc
            </button>
          )}
        </div>
      </form>

      {/* Result meta bar */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          marginBottom: 12,
          fontSize: 12,
          color: 'var(--color-text-secondary)',
        }}
      >
        <span>
          Tìm thấy <strong>{totalItems}</strong> công việc phù hợp • Đánh số # để tham chiếu nhanh trong Chatbot AI
        </span>
        <span>
          Trang {page} / {Math.max(1, totalPages)}
        </span>
      </div>

      {/* Job Cards */}
      {loading ? (
        <div className="card empty-state">Đang tải danh sách công việc...</div>
      ) : jobs.length === 0 ? (
        <div className="card empty-state">
          <Briefcase size={24} />
          <div>Không tìm thấy công việc phù hợp với tiêu chí hiện tại.</div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => {
              setQuery('');
              setLocation('');
              setSelectedSkills([]);
              setRemoteOnly(false);
              setSearchMode('db');
              setMinSalaryInput('');
              setMaxSalaryInput('');
              setSalaryError(null);
              onSearch({
                query: '',
                location: '',
                skills: [],
                remote: null,
                minSalary: null,
                maxSalary: null,
                salaryCurrency: null,
                useProfile: false,
                searchMode: 'db',
                page: 1,
              });
            }}
          >
            Xem tất cả công việc
          </button>
        </div>
      ) : (
        <div className="job-list">
          {jobs.map((job, idx) => {
            const ordinal = (page - 1) * 10 + idx + 1;
            const isSelected = activeJobId === job.id;
            return (
              <article
                key={job.id}
                className={`card job-card ${isSelected ? 'selected' : ''}`}
              >
                <div className="job-card-top">
                  <span className="badge badge-index">#{ordinal}</span>
                  <h3 className="job-card-title" onClick={() => onOpenDetail(job.id)}>
                    {job.title}
                  </h3>
                  {job.source && (
                    <span className={`badge ${job.source.includes('Web') ? 'badge-teal' : ''}`}>
                      {job.source}
                    </span>
                  )}
                  {job.is_remote && <span className="badge badge-accent">Remote</span>}
                  <button
                    type="button"
                    className={`btn btn-sm job-save-btn ${job.is_saved ? 'btn-primary' : 'btn-secondary'}`}
                    onClick={() => onToggleSave(job.id, job.is_saved)}
                  >
                    {job.is_saved ? <BookmarkCheck size={13} /> : <Bookmark size={13} />}
                    {job.is_saved ? 'Đã lưu' : 'Lưu việc làm'}
                  </button>
                </div>

                <div className="job-meta-line">
                  <span className="job-meta-item">
                    <Building2 size={13} />
                    <strong style={{ color: 'var(--color-text-primary)', fontWeight: 500 }}>
                      {job.company}
                    </strong>
                  </span>
                  <span
                    className={job.salary_range ? 'badge badge-emerald' : 'badge'}
                    style={{ fontSize: 11.5 }}
                  >
                    <Banknote size={12} />
                    {job.salary_range || 'Thỏa thuận'}
                  </span>
                  {job.location && (
                    <span className="job-meta-item">
                      <MapPin size={12} />
                      {job.location}
                    </span>
                  )}
                  {job.employment_type && (
                    <span className="job-meta-item">
                      <Briefcase size={12} />
                      {job.employment_type}
                    </span>
                  )}
                  {job.expires_at && (() => {
                    const expDate = new Date(job.expires_at);
                    const isExpired = !Number.isNaN(expDate.getTime()) && expDate.getTime() < Date.now();
                    return (
                      <span
                        className={isExpired ? 'badge badge-amber' : 'job-meta-item'}
                        style={isExpired ? { fontSize: 11.5 } : undefined}
                      >
                        <Clock size={12} />
                        {isExpired ? 'Hết hạn: ' : 'Hạn: '}
                        {expDate.toLocaleDateString('vi-VN')}
                      </span>
                    );
                  })()}
                </div>

                {job.required_skills.length > 0 && (
                  <div className="job-skills-row">
                    {job.required_skills.slice(0, 6).map((skill) => {
                      const isMatched = selectedSkills.some(
                        (s) => s.toLowerCase() === skill.toLowerCase(),
                      );
                      return (
                        <span
                          key={skill}
                          className={`badge job-skill-badge ${isMatched ? 'matched-filter' : ''}`}
                        >
                          {skill}
                        </span>
                      );
                    })}
                  </div>
                )}

                {job.description_snippet && (
                  <p className="job-snippet">{job.description_snippet}</p>
                )}

                <div className="job-action-pills">
                  <button
                    type="button"
                    className="job-action-btn job-action-btn--detail"
                    onClick={() => onOpenDetail(job.id)}
                  >
                    <Eye size={13} />
                    Xem chi tiết JD
                  </button>
                  <button
                    type="button"
                    className="job-action-btn job-action-btn--match"
                    onClick={() => onQuickAction('match', job, ordinal)}
                  >
                    <Target size={13} />
                    Đánh giá độ phù hợp
                  </button>
                  <button
                    type="button"
                    className="job-action-btn job-action-btn--gap"
                    onClick={() => onQuickAction('gap', job, ordinal)}
                  >
                    <TrendingUp size={13} />
                    Phân tích khoảng cách kỹ năng
                  </button>
                  <button
                    type="button"
                    className="job-action-btn job-action-btn--cv"
                    onClick={() => onQuickAction('cv', job, ordinal)}
                  >
                    <FileText size={13} />
                    Tạo bản thảo CV
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div
          style={{
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            gap: 12,
            marginTop: 18,
          }}
        >
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={page <= 1 || loading}
            onClick={() => runSearch(page - 1, false)}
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
            onClick={() => runSearch(page + 1, false)}
          >
            Trang sau
            <ChevronRight size={14} />
          </button>
        </div>
      )}
    </div>
  );
};
