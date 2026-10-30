import React, { useState } from 'react';
import { CVDraftData } from '../../types';
import { FileText, Copy, Check, Download, Eye, EyeOff, Sparkles, CheckCircle2 } from 'lucide-react';

interface CVDraftCardProps {
  data: CVDraftData;
}

export const CVDraftCard: React.FC<CVDraftCardProps> = ({ data }) => {
  const [copied, setCopied] = useState(false);
  const [showPreview, setShowPreview] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(data.markdown_content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownload = () => {
    const blob = new Blob([data.markdown_content], { type: 'text/markdown;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    const sanitizedTitle = data.title.toLowerCase().replace(/[^a-z0-9]/g, '_');
    link.download = `${sanitizedTitle || 'cv_draft'}.md`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  return (
    <div
      style={{
        background: 'var(--bg-surface-elevated)',
        border: '1.5px solid var(--primary)',
        borderRadius: 'var(--radius-lg)',
        padding: '18px 20px',
        margin: '14px 0',
      }}
    >
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 12 }}>
        <div>
          <div style={{ fontSize: '0.78rem', color: 'var(--primary)', fontWeight: 700, textTransform: 'uppercase', display: 'flex', alignItems: 'center', gap: 5 }}>
            <Sparkles size={14} /> Bản thảo CV Chuẩn ATS
          </div>
          <h4 style={{ fontSize: '1.05rem', color: 'var(--text-main)', marginTop: 2 }}>{data.title}</h4>
          {(data.target_job_title || data.target_company) && (
            <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)' }}>
              May đo cho vị trí: <strong>{data.target_job_title || ''}</strong> {data.target_company ? `@ ${data.target_company}` : ''}
            </div>
          )}
        </div>
        <span className="badge badge-primary" style={{ fontSize: '0.7rem' }}>
          ĐÃ TỐI ƯU
        </span>
      </div>

      {/* Highlights */}
      {data.highlights && data.highlights.length > 0 && (
        <div style={{ marginBottom: 14 }}>
          <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-dim)', marginBottom: 6 }}>
            ĐIỂM NỔI BẬT TỐI ƯU ATS:
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
            {data.highlights.map((hl, idx) => (
              <div key={idx} style={{ fontSize: '0.8rem', color: 'var(--text-main)', display: 'flex', alignItems: 'center', gap: 6 }}>
                <CheckCircle2 size={13} color="var(--success)" style={{ flexShrink: 0 }} />
                <span>{hl}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Preview Section */}
      {showPreview && (
        <div
          style={{
            background: 'var(--bg-surface)',
            border: '1px solid var(--border-color)',
            borderRadius: 'var(--radius-md)',
            padding: '14px',
            marginBottom: 14,
            maxHeight: 260,
            overflowY: 'auto',
            fontFamily: 'monospace',
            fontSize: '0.78rem',
            lineHeight: 1.6,
            color: 'var(--text-muted)',
            whiteSpace: 'pre-wrap',
          }}
        >
          {data.markdown_content}
        </div>
      )}

      {/* Action Buttons */}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', paddingTop: 6 }}>
        <button
          onClick={() => setShowPreview(!showPreview)}
          className="btn btn-secondary"
          style={{ fontSize: '0.8rem', padding: '6px 12px', display: 'flex', alignItems: 'center', gap: 5 }}
        >
          {showPreview ? <EyeOff size={14} /> : <Eye size={14} />}
          {showPreview ? 'Ẩn xem trước' : 'Xem nội dung'}
        </button>

        <button
          onClick={handleCopy}
          className="btn btn-secondary"
          style={{ fontSize: '0.8rem', padding: '6px 12px', display: 'flex', alignItems: 'center', gap: 5 }}
        >
          {copied ? <Check size={14} color="var(--success)" /> : <Copy size={14} />}
          {copied ? 'Đã sao chép!' : 'Sao chép Markdown'}
        </button>

        <button
          onClick={handleDownload}
          className="btn btn-primary"
          style={{ fontSize: '0.8rem', padding: '6px 12px', display: 'flex', alignItems: 'center', gap: 5 }}
        >
          <Download size={14} /> Tải file .md
        </button>
      </div>
    </div>
  );
};

