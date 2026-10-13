import React, { useState } from 'react';
import { useApp } from '../../context/AppContext';
import { JobSearchBar } from './JobSearchBar';
import { JobCard } from './JobCard';
import { JobDetailModal } from './JobDetailModal';
import { Job } from '../../types';
import { Briefcase, ArrowLeft, ArrowRight } from 'lucide-react';

export const JobsView: React.FC = () => {
  const { jobs, totalJobs, toggleSaveJob } = useApp();
  const [selectedJob, setSelectedJob] = useState<Job | null>(null);

  return (
    <div>
      {/* Page Header */}
      <div style={{ marginBottom: 20 }}>
        <h1 style={{ fontSize: '1.6rem', color: 'var(--text-main)', marginBottom: 6 }}>
          Tìm Kiếm & Khám Phá Việc Làm
        </h1>
        <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
          Khám phá các vị trí tuyển dụng công nghệ mới nhất. Các công việc được đánh số thứ tự (#1, #2, #3...)
          để bạn có thể dễ dàng yêu cầu Trợ lý AI thao tác hoặc đánh giá tương thích.
        </p>
      </div>

      {/* Search Bar & Multi-criteria Filters */}
      <JobSearchBar />

      {/* Search Results Summary */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
        <div style={{ fontSize: '0.92rem', color: 'var(--text-muted)' }}>
          Tìm thấy <strong style={{ color: 'var(--text-main)' }}>{jobs.length}</strong> cơ hội việc làm phù hợp
        </div>
      </div>

      {/* Jobs Cards Stream */}
      {jobs.length === 0 ? (
        <div
          className="card"
          style={{
            textAlign: 'center',
            padding: '54px 20px',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: 14,
          }}
        >
          <div
            style={{
              width: 54,
              height: 54,
              borderRadius: '50%',
              background: 'var(--bg-surface-elevated)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: 'var(--text-muted)',
            }}
          >
            <Briefcase size={28} />
          </div>
          <h3 style={{ fontSize: '1.05rem', color: 'var(--text-main)' }}>
            Không tìm thấy công việc nào khớp với tiêu chí lọc
          </h3>
          <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)', maxWidth: 440 }}>
            Gợi ý: Thử nới lỏng bộ lọc địa điểm, chuyển sang hình thức Remote hoặc bấm nút <em>"Xóa lọc"</em> để xem toàn bộ danh mục!
          </p>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {jobs.map((job, idx) => (
            <JobCard
              key={job.id}
              job={job}
              ordinalIndex={idx + 1}
              onViewDetails={j => setSelectedJob(j)}
            />
          ))}
        </div>
      )}

      {/* Pagination Footer */}
      {jobs.length > 0 && (
        <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: 16, marginTop: 32 }}>
          <button className="btn btn-secondary btn-sm" disabled>
            <ArrowLeft size={14} /> Trang trước
          </button>
          <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>
            Trang <strong>1</strong> / 1
          </span>
          <button className="btn btn-secondary btn-sm" disabled>
            Trang tiếp theo <ArrowRight size={14} />
          </button>
        </div>
      )}

      {/* Detail Slide-Over Modal */}
      {selectedJob && (
        <JobDetailModal
          job={selectedJob}
          isOpen={!!selectedJob}
          onClose={() => setSelectedJob(null)}
          onSaveToggle={() => toggleSaveJob(selectedJob.id)}
        />
      )}
    </div>
  );
};
