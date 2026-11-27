import React, { useState } from 'react';
import {
  Bookmark,
  BookmarkCheck,
  Briefcase,
  ChevronLeft,
  ChevronRight,
  Globe,
  MapPin,
  Search,
  UserCheck,
} from 'lucide-react';
import type { JobItemResponse } from '../../types/api';

type SearchMode = 'db' | 'web' | 'hybrid';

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

  const runSearch = (
    nextPage = 1,
    useProfile = false,
    overrideSkills?: string[],
    overrideRemote?: boolean,
    overrideMode?: SearchMode,
  ) => {
    const sk = overrideSkills ?? selectedSkills;
    const rem = overrideRemote ?? remoteOnly;
    const mode = overrideMode ?? searchMode;
    onSearch({
      query: query.trim(),
      location: location.trim(),
      skills: sk,
      remote: rem ? true : null,
      useProfile,
      searchMode: mode,
      page: nextPage,
    });
  };

  const toggleSkill = (skill: string) => {
    const exists = selectedSkills.includes(skill);
    const next = exists ? selectedSkills.filter((s) => s !== skill) : [...selectedSkills, skill];
    setSelectedSkills(next);
    runSearch(1, false, next, remoteOnly);
  };

  const toggleRemote = () => {
    const next = !remoteOnly;
    setRemoteOnly(next);
    runSearch(1, false, selectedSkills, next);
  };

  const handleUseProfile = () => {
    if (!isAuthenticated) {
      onRequireAuth();
      return;
    }
    runSearch(1, true);
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Tìm kiếm việc làm</h1>
          <p className="page-subtitle">
            Tra cứu theo vai trò và danh mục kỹ năng chuẩn hóa, đánh số thứ tự để tham chiếu nhanh với Chatbot AI.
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
          <span style={{ fontSize: 12, color: 'var(--color-text-muted)', marginRight: 2, display: 'inline-flex', alignItems: 'center', gap: 4 }}>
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
                runSearch(1, false, selectedSkills, remoteOnly, modeOpt.key);
              }}
            >
              {modeOpt.label}
            </button>
          ))}
        </div>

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
          {(query || location || selectedSkills.length > 0 || remoteOnly) && (
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              style={{ height: 26, fontSize: 12 }}
              onClick={() => {
                setQuery('');
                setLocation('');
                setSelectedSkills([]);
                setRemoteOnly(false);
                onSearch({
                  query: '',
                  location: '',
                  skills: [],
                  remote: null,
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
              onSearch({
                query: '',
                location: '',
                skills: [],
                remote: null,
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
                    className={`btn btn-sm ${job.is_saved ? 'btn-primary' : 'btn-secondary'}`}
                    onClick={() => onToggleSave(job.id, job.is_saved)}
                  >
                    {job.is_saved ? <BookmarkCheck size={13} /> : <Bookmark size={13} />}
                    {job.is_saved ? 'Đã lưu' : 'Lưu việc làm'}
                  </button>
                </div>

                <div className="job-meta-line">
                  <strong style={{ color: 'var(--color-text-primary)', fontWeight: 500 }}>
                    {job.company}
                  </strong>
                  {job.location && <span>• {job.location}</span>}
                  {job.employment_type && <span>• {job.employment_type}</span>}
                </div>

                {job.required_skills.length > 0 && (
                  <div className="job-skills-row">
                    {job.required_skills.slice(0, 6).map((skill) => (
                      <span key={skill} className="badge">
                        {skill}
                      </span>
                    ))}
                  </div>
                )}

                {job.description_snippet && (
                  <p className="job-snippet">{job.description_snippet}</p>
                )}

                <div className="job-action-pills">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => onOpenDetail(job.id)}
                  >
                    Xem chi tiết JD
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => onQuickAction('match', job, ordinal)}
                  >
                    Đánh giá độ phù hợp
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => onQuickAction('gap', job, ordinal)}
                  >
                    Phân tích khoảng cách kỹ năng
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => onQuickAction('cv', job, ordinal)}
                  >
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
