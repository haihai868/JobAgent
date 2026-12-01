import React from 'react';
import { AlertCircle, Check, Copy, Download, HelpCircle } from 'lucide-react';
import type {
  ClarifyPayload,
  CVDraftResponse,
  JobComparisonResponse,
  JobPickerPayload,
  MatchAnalysisResponse,
  PendingActionPayload,
  SkillGapAnalysisResponse,
} from '../../types/api';

export const FitAnalysisCard: React.FC<{ data: MatchAnalysisResponse }> = ({ data }) => (
  <div className="artifact-card">
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
      <strong style={{ fontSize: 13 }}>Đánh giá độ phù hợp • {data.job_title}</strong>
      <span className="badge badge-accent">
        {data.score}% • {data.fit_level}
      </span>
    </div>
    <div style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>
      {data.company}
      {data.location ? ` • ${data.location}` : ''}
    </div>

    <div className="progress-track">
      <div className="progress-fill" style={{ width: `${Math.min(100, Math.max(0, data.score))}%` }} />
    </div>

    {data.matched_skills.length > 0 && (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        <span style={{ fontSize: 11, fontWeight: 600, color: 'var(--color-brand-text)' }}>
          Kỹ năng đáp ứng tốt
        </span>
        <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
          {data.matched_skills.map((s) => (
            <span key={s} className="badge badge-accent">
              {s}
            </span>
          ))}
        </div>
      </div>
    )}

    {data.missing_skills.length > 0 && (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        <span style={{ fontSize: 11, fontWeight: 600, color: 'var(--color-text-secondary)' }}>
          Kỹ năng cần bổ sung
        </span>
        <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
          {data.missing_skills.map((s) => (
            <span key={s} className="badge">
              {s}
            </span>
          ))}
        </div>
      </div>
    )}

    {data.evidence_mappings && data.evidence_mappings.length > 0 && (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
        <span style={{ fontSize: 11, fontWeight: 600, color: 'var(--color-text-primary)' }}>
          Bằng chứng thực tế từ hồ sơ
        </span>
        {data.evidence_mappings.slice(0, 3).map((ev, idx) => (
          <div
            key={`${ev.source_name}-${idx}`}
            style={{
              padding: '7px 9px',
              borderRadius: 'var(--radius-sm)',
              backgroundColor: 'var(--color-bg-elevated)',
              border: '1px solid var(--color-border-subtle)',
              fontSize: 11.5,
            }}
          >
            <div style={{ fontWeight: 600, color: 'var(--color-text-primary)' }}>
              {ev.source_name}
              {ev.matched_skills.length > 0 ? ` • ${ev.matched_skills.slice(0, 3).join(', ')}` : ''}
            </div>
            <div style={{ color: 'var(--color-text-secondary)', marginTop: 2, lineHeight: 1.45 }}>
              {ev.alignment_explanation}
            </div>
          </div>
        ))}
      </div>
    )}

    {data.interview_talking_points && data.interview_talking_points.length > 0 && (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        <span style={{ fontSize: 11, fontWeight: 600, color: 'var(--color-text-primary)' }}>
          Gợi ý điểm nhấn phỏng vấn
        </span>
        <ul style={{ margin: 0, paddingLeft: 16, fontSize: 11.5, color: 'var(--color-text-secondary)' }}>
          {data.interview_talking_points.slice(0, 3).map((tp, i) => (
            <li key={i} style={{ marginBottom: 2 }}>
              {tp}
            </li>
          ))}
        </ul>
      </div>
    )}

    {data.advice && (
      <p style={{ margin: 0, fontSize: 12, color: 'var(--color-text-secondary)', lineHeight: 1.5 }}>
        {data.advice}
      </p>
    )}
  </div>
);

export const SkillGapCard: React.FC<{ data: SkillGapAnalysisResponse }> = ({ data }) => {
  const allGaps = [
    ...data.critical_gaps.map((g) => ({ ...g, group: 'Ưu tiên cao' })),
    ...data.important_gaps.map((g) => ({ ...g, group: 'Ưu tiên trung bình' })),
    ...data.nice_to_have_gaps.map((g) => ({ ...g, group: 'Bổ trợ / Tương đương' })),
  ];

  return (
    <div className="artifact-card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
        <strong style={{ fontSize: 13 }}>Phân tích khoảng cách kỹ năng</strong>
        <span className="badge badge-accent">{data.overall_score}% sẵn sàng</span>
      </div>
      <div style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>
        {data.job_title} • {data.company} • Dự kiến chuẩn bị: {data.readiness_timeline}
      </div>

      {allGaps.length === 0 ? (
        <div style={{ fontSize: 12, color: 'var(--color-brand-text)' }}>
          Hồ sơ của bạn đã đáp ứng đầy đủ các kỹ năng trọng tâm của vị trí này.
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {allGaps.slice(0, 5).map((g, idx) => (
            <div
              key={`${g.skill}-${idx}`}
              style={{
                padding: '8px 10px',
                borderRadius: 'var(--radius-sm)',
                backgroundColor: 'var(--color-bg-elevated)',
                border: '1px solid var(--color-border-subtle)',
                display: 'flex',
                flexDirection: 'column',
                gap: 4,
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
                <strong style={{ fontSize: 12 }}>{g.skill}</strong>
                <span className="badge" style={{ fontSize: 11, padding: '1px 6px' }}>
                  {g.group}
                </span>
              </div>
              {g.existing_foundation && g.existing_foundation.length > 0 && (
                <div style={{ fontSize: 11, color: 'var(--color-brand-text)' }}>
                  Nền tảng bắc cầu: {g.existing_foundation.join(', ')}
                </div>
              )}
              <div style={{ fontSize: 11, color: 'var(--color-text-secondary)', lineHeight: 1.45 }}>
                {g.bridge_strategy || g.recommendation || g.reason}
              </div>
              {g.project_upgrade_suggestion && (
                <div style={{ fontSize: 11, color: 'var(--color-text-muted)', lineHeight: 1.4 }}>
                  Nâng cấp dự án: {g.project_upgrade_suggestion}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {data.capstone_project_idea && (
        <div
          style={{
            padding: '8px 10px',
            borderRadius: 'var(--radius-sm)',
            backgroundColor: 'var(--color-bg-accent-subtle)',
            border: '1px solid var(--color-positive-border)',
            fontSize: 11.5,
            color: 'var(--color-text-secondary)',
            lineHeight: 1.45,
          }}
        >
          <strong style={{ color: 'var(--color-brand-text)' }}>Ý tưởng dự án thực hành: </strong>
          {data.capstone_project_idea}
        </div>
      )}

      {data.action_plan.length > 0 && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <span style={{ fontSize: 11, fontWeight: 600, color: 'var(--color-text-primary)' }}>
            Lộ trình đề xuất
          </span>
          <ul style={{ margin: 0, paddingLeft: 16, fontSize: 12, color: 'var(--color-text-secondary)' }}>
            {data.action_plan.slice(0, 4).map((step, i) => (
              <li key={i} style={{ marginBottom: 3 }}>
                {step}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};

export const JobComparisonMiniCard: React.FC<{ data: JobComparisonResponse }> = ({ data }) => (
  <div className="artifact-card">
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
      <strong style={{ fontSize: 13 }}>So sánh {data.total_jobs} công việc</strong>
      <span className="badge badge-accent">Ưu tiên: {data.best_choice.company}</span>
    </div>
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
      {data.ranking.map((item) => (
        <div
          key={item.job_id}
          style={{
            padding: '8px 10px',
            borderRadius: 'var(--radius-sm)',
            backgroundColor: 'var(--color-bg-elevated)',
            border: '1px solid var(--color-border-subtle)',
            display: 'flex',
            flexDirection: 'column',
            gap: 5,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
            <div style={{ minWidth: 0 }}>
              <div style={{ fontSize: 12, fontWeight: 600 }}>
                #{item.rank} {item.job_title}
              </div>
              <div style={{ fontSize: 11, color: 'var(--color-text-muted)' }}>
                {item.company} • {item.fit_level}
                {item.immediate_win_probability ? ` • Cơ hội: ${item.immediate_win_probability}` : ''}
              </div>
            </div>
            <span className="badge badge-accent">{item.score}%</span>
          </div>
          {item.growth_skills && item.growth_skills.length > 0 && (
            <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap', alignItems: 'center' }}>
              <span style={{ fontSize: 10.5, color: 'var(--color-text-muted)' }}>Mở rộng:</span>
              {item.growth_skills.slice(0, 4).map((gs) => (
                <span key={gs} className="badge" style={{ fontSize: 10.5, padding: '1px 6px' }}>
                  {gs}
                </span>
              ))}
            </div>
          )}
        </div>
      ))}
    </div>
    {data.tradeoff_analysis && (
      <div
        style={{
          padding: '8px 10px',
          borderRadius: 'var(--radius-sm)',
          backgroundColor: 'var(--color-bg-elevated)',
          border: '1px solid var(--color-border-subtle)',
          fontSize: 11.5,
          color: 'var(--color-text-secondary)',
          display: 'flex',
          flexDirection: 'column',
          gap: 3,
        }}
      >
        <div>
          <strong style={{ color: 'var(--color-text-primary)' }}>Phù hợp ngắn hạn: </strong>
          {data.tradeoff_analysis.best_immediate_fit_title}
        </div>
        <div>
          <strong style={{ color: 'var(--color-brand-text)' }}>Phát triển dài hạn: </strong>
          {data.tradeoff_analysis.best_long_term_growth_title}
        </div>
      </div>
    )}
    {data.summary_advice && (
      <p style={{ margin: 0, fontSize: 12, color: 'var(--color-text-secondary)' }}>{data.summary_advice}</p>
    )}
  </div>
);

export const CVDraftMiniCard: React.FC<{
  data: CVDraftResponse;
  onCopy: (content: string) => void;
  onDownload: (title: string, content: string) => void;
}> = ({ data, onCopy, onDownload }) => {
  const report = data.ats_compliance_report;
  const missingWarnings = data.missing_keywords_warnings ?? [];
  const atsPass = report
    ? report.format_safety_passed && report.zero_hallucination_passed
    : true;

  return (
    <div className="artifact-card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
        <strong style={{ fontSize: 13 }}>{data.title}</strong>
        <span className={`badge ${report ? (atsPass ? 'badge-emerald' : 'badge-amber') : 'badge-accent'}`}>
          {report ? `ATS ${report.overall_ats_score}/100` : 'Bản thảo ATS'}
        </span>
      </div>
      {data.target_job_title && (
        <div style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>
          Tối ưu cho vị trí: {data.target_job_title}
          {data.target_company ? ` • ${data.target_company}` : ''}
          {report ? ` • Phủ từ khóa ${report.keyword_coverage_pct}%` : ''}
        </div>
      )}
      {missingWarnings.length > 0 && (
        <div style={{ fontSize: 11.5, color: 'var(--color-amber-text)', lineHeight: 1.45 }}>
          Chưa đưa vào CV (chưa có trong hồ sơ): {missingWarnings.slice(0, 5).join(', ')}
        </div>
      )}
      <div
        style={{
          maxHeight: 170,
          overflowY: 'auto',
          padding: 10,
          borderRadius: 'var(--radius-sm)',
          backgroundColor: 'var(--color-bg-app)',
          border: '1px solid var(--color-border-subtle)',
          fontSize: 11.5,
          whiteSpace: 'pre-wrap',
          color: 'var(--color-text-secondary)',
        }}
      >
        {data.markdown_content}
      </div>
      <div style={{ display: 'flex', gap: 8 }}>
        <button
          type="button"
          className="btn btn-primary btn-sm"
          onClick={() => onCopy(data.markdown_content)}
        >
          <Copy size={12} />
          Sao chép Markdown
        </button>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => onDownload(data.title, data.markdown_content)}
        >
          <Download size={12} />
          Tải tệp .md
        </button>
      </div>
    </div>
  );
};

export const PendingActionCard: React.FC<{
  action: PendingActionPayload;
  resolvedState?: 'confirmed' | 'cancelled';
  loading?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}> = ({ action, resolvedState, loading, onConfirm, onCancel }) => {
  const actionTitle =
    action.tool_name === 'save_job'
      ? 'Xác nhận lưu việc làm'
      : action.tool_name === 'unsave_job'
        ? 'Xác nhận bỏ lưu việc làm'
        : 'Xác nhận cập nhật hồ sơ năng lực';

  return (
    <div className="hitl-card">
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13, fontWeight: 600 }}>
        <AlertCircle size={15} style={{ color: 'var(--color-brand-text)' }} />
        <span>{actionTitle}</span>
      </div>
      <p style={{ margin: 0, fontSize: 12.5, color: 'var(--color-text-secondary)', lineHeight: 1.5 }}>
        {action.description.replace(/\*\*/g, '')}
      </p>
      {resolvedState ? (
        <div style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 12, fontWeight: 600, color: 'var(--color-brand-text)' }}>
          <Check size={14} />
          {resolvedState === 'confirmed' ? 'Đã xác nhận thực hiện' : 'Đã hủy bỏ thao tác'}
        </div>
      ) : (
        <div style={{ display: 'flex', gap: 8 }}>
          <button type="button" className="btn btn-primary btn-sm" disabled={loading} onClick={onConfirm}>
            {loading ? 'Đang thực hiện...' : 'Xác nhận'}
          </button>
          <button type="button" className="btn btn-secondary btn-sm" disabled={loading} onClick={onCancel}>
            Hủy bỏ
          </button>
        </div>
      )}
    </div>
  );
};

export const ClarifyCard: React.FC<{
  data: ClarifyPayload;
  onQuickSelect: (text: string) => void;
}> = ({ data, onQuickSelect }) => {
  const quickSuggestions = ['Hà Nội', 'TP. Hồ Chí Minh', 'Làm việc từ xa (Remote)', 'Fresher', 'Junior', 'Senior'];

  return (
    <div className="artifact-card">
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13, fontWeight: 600 }}>
        <HelpCircle size={15} style={{ color: 'var(--color-brand-text)' }} />
        <span>Cần bổ sung tiêu chí tìm kiếm</span>
      </div>
      <p style={{ margin: 0, fontSize: 12, color: 'var(--color-text-secondary)' }}>{data.message}</p>
      {data.missing_fields.length > 0 && (
        <ul style={{ margin: 0, paddingLeft: 16, fontSize: 12, color: 'var(--color-text-secondary)' }}>
          {data.missing_fields.map((f, i) => (
            <li key={i}>{f}</li>
          ))}
        </ul>
      )}
      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
        {quickSuggestions.map((item) => (
          <button
            key={item}
            type="button"
            className="chip-btn"
            onClick={() => onQuickSelect(`Tìm việc làm ${item}`)}
          >
            {item}
          </button>
        ))}
      </div>
    </div>
  );
};

export const JobPickerCard: React.FC<{
  data: JobPickerPayload;
  disabled?: boolean;
  onSelectCommand: (cmdText: string) => void;
}> = ({ data, disabled, onSelectCommand }) => {
  const [selectedOrdinals, setSelectedOrdinals] = React.useState<number[]>([]);

  const sourceBadge =
    data.picker_source === 'saved'
      ? 'Việc làm đã lưu gần nhất'
      : data.picker_source === 'random'
        ? 'Gợi ý ngẫu nhiên'
        : 'Bối cảnh tìm kiếm hiện tại';

  const commandTitle =
    data.command === '/match'
      ? 'Chọn công việc để đánh giá độ phù hợp'
      : data.command === '/gap'
        ? 'Chọn công việc để phân tích khoảng cách kỹ năng'
        : 'Chọn công việc để so sánh đa chiều';

  const toggleOrdinal = (ordinal: number) => {
    setSelectedOrdinals((prev) => {
      if (prev.includes(ordinal)) {
        return prev.filter((item) => item !== ordinal);
      }
      if (prev.length >= data.max_select) {
        return prev;
      }
      return [...prev, ordinal];
    });
  };

  return (
    <div className="artifact-card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
        <strong style={{ fontSize: 13 }}>{commandTitle}</strong>
        <span className="badge badge-accent">{sourceBadge}</span>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
        {data.items.map((item) => {
          const isSelected = selectedOrdinals.includes(item.ordinal);
          return (
            <button
              key={item.id}
              type="button"
              disabled={disabled}
              onClick={() => {
                if (data.multi_select) {
                  toggleOrdinal(item.ordinal);
                } else {
                  onSelectCommand(`${data.command} ${item.ordinal}`);
                }
              }}
              style={{
                textAlign: 'left',
                padding: '8px 10px',
                borderRadius: 'var(--radius-sm)',
                backgroundColor: isSelected ? 'var(--color-bg-app)' : 'var(--color-bg-elevated)',
                border: isSelected
                  ? '1px solid var(--color-brand-text)'
                  : '1px solid var(--color-border-subtle)',
                cursor: disabled ? 'not-allowed' : 'pointer',
                display: 'flex',
                flexDirection: 'column',
                gap: 4,
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                <span style={{ fontSize: 12.5, fontWeight: 600, color: 'var(--color-text-primary)' }}>
                  #{item.ordinal} {item.title}
                </span>
                <span className="badge" style={{ fontSize: 10.5 }}>
                  {data.multi_select ? (isSelected ? 'Đã chọn' : 'Chọn') : `${data.command} ${item.ordinal}`}
                </span>
              </div>
              <div style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>
                {item.company}
                {item.salary_range ? ` • ${item.salary_range}` : ' • Thỏa thuận'}
                {item.location ? ` • ${item.location}` : ''}
                {item.is_remote ? ' • Remote' : ''}
                {item.is_saved ? ' • Đã lưu' : ''}
              </div>
              {item.required_skills.length > 0 && (
                <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
                  {item.required_skills.slice(0, 3).map((sk) => (
                    <span key={sk} className="badge" style={{ fontSize: 10.5, padding: '1px 6px' }}>
                      {sk}
                    </span>
                  ))}
                </div>
              )}
            </button>
          );
        })}
      </div>

      {data.multi_select && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            disabled={disabled || selectedOrdinals.length < data.min_select}
            onClick={() => onSelectCommand(`/compare ${selectedOrdinals.join(', ')}`)}
          >
            So sánh {selectedOrdinals.length} công việc đã chọn
          </button>
          {data.items.length >= 2 && (
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={disabled}
              onClick={() => onSelectCommand('/compare 1, 2')}
            >
              So sánh Top 2
            </button>
          )}
        </div>
      )}
    </div>
  );
};
