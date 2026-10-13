import React from 'react';
import { useApp } from '../../context/AppContext';
import { Search, MapPin, Sparkles, RotateCcw, Filter } from 'lucide-react';

export const JobSearchBar: React.FC = () => {
  const { jobFilter, setJobFilter, searchJobs, fillFilterFromProfile } = useApp();

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    searchJobs();
  };

  const handleReset = () => {
    const defaultFilter = {
      query: '',
      location: '',
      workplace_type: '',
      experience_level: '',
      page: 1,
      size: 10,
    };
    setJobFilter(defaultFilter);
    searchJobs(defaultFilter);
  };

  return (
    <div
      className="card"
      style={{
        padding: 24,
        marginBottom: 24,
        background: 'var(--bg-surface)',
      }}
    >
      <form onSubmit={handleSearch}>
        {/* Main Search Row */}
        <div style={{ display: 'flex', gap: 12, marginBottom: 16 }}>
          <div style={{ flex: 2, position: 'relative' }}>
            <Search size={18} className="header-search-icon" />
            <input
              type="text"
              className="form-input"
              style={{ paddingLeft: 38 }}
              placeholder="Chức danh, kỹ năng, công ty tuyển dụng (Python, Backend, MoMo...)"
              value={jobFilter.query || ''}
              onChange={e => setJobFilter(prev => ({ ...prev, query: e.target.value }))}
            />
          </div>

          <div style={{ flex: 1, position: 'relative' }}>
            <MapPin size={18} className="header-search-icon" />
            <select
              className="form-select"
              style={{ paddingLeft: 38 }}
              value={jobFilter.location || ''}
              onChange={e => {
                const updated = { ...jobFilter, location: e.target.value };
                setJobFilter(updated);
                searchJobs(updated);
              }}
            >
              <option value="">Tất cả địa điểm</option>
              <option value="Hà Nội">Hà Nội</option>
              <option value="Hồ Chí Minh">TP. Hồ Chí Minh</option>
              <option value="Đà Nẵng">Đà Nẵng</option>
              <option value="Remote">Làm việc từ xa (Remote)</option>
            </select>
          </div>

          <button type="submit" className="btn btn-primary" style={{ padding: '0 24px' }}>
            <Search size={18} />
            <span>Tìm kiếm</span>
          </button>
        </div>

        {/* Second Row: Specific Filters & 1-Click AI Fill */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.85rem', color: 'var(--text-muted)' }}>
              <Filter size={15} /> Bộ lọc:
            </div>

            <select
              className="form-select btn-sm"
              style={{ width: 'auto' }}
              value={jobFilter.workplace_type || ''}
              onChange={e => {
                const updated = { ...jobFilter, workplace_type: e.target.value };
                setJobFilter(updated);
                searchJobs(updated);
              }}
            >
              <option value="">Hình thức: Tất cả</option>
              <option value="REMOTE">Remote (100%)</option>
              <option value="HYBRID">Hybrid</option>
              <option value="ONSITE">On-site</option>
            </select>

            <select
              className="form-select btn-sm"
              style={{ width: 'auto' }}
              value={jobFilter.experience_level || ''}
              onChange={e => {
                const updated = { ...jobFilter, experience_level: e.target.value };
                setJobFilter(updated);
                searchJobs(updated);
              }}
            >
              <option value="">Cấp bậc: Tất cả</option>
              <option value="INTERN">Intern</option>
              <option value="FRESHER">Fresher</option>
              <option value="JUNIOR">Junior (1-2 năm)</option>
              <option value="MID">Mid-level (2-4 năm)</option>
              <option value="SENIOR">Senior (4+ năm)</option>
            </select>

            <button type="button" className="btn btn-outline btn-sm" onClick={handleReset} title="Xóa toàn bộ bộ lọc">
              <RotateCcw size={14} />
              <span>Xóa lọc</span>
            </button>
          </div>

          {/* 1-Click AI Fill From Profile Button */}
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={fillFilterFromProfile}
            style={{
              borderColor: 'rgba(99, 102, 241, 0.4)',
              background: 'var(--primary-light)',
              color: 'var(--primary)',
            }}
          >
            <Sparkles size={14} />
            <span>1-Click AI Điền từ Profile</span>
          </button>
        </div>
      </form>
    </div>
  );
};
