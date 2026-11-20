import React, { useEffect, useMemo, useState } from 'react';
import { Plus, RefreshCw, Save, Trash2, User } from 'lucide-react';
import type {
  CandidateProfileResponse,
  CandidateProfileUpdate,
  CVResponse,
  EducationItem,
  ExperienceItem,
  ProjectItem,
  SkillItem,
} from '../../types/api';

interface ProfileViewProps {
  isAuthenticated: boolean;
  profile: CandidateProfileResponse | null;
  cvs: CVResponse[];
  loading: boolean;
  onSaveProfile: (payload: CandidateProfileUpdate) => Promise<void>;
  onExtractFromLatestCv: (cvId: string) => Promise<void>;
  onRequireAuth: () => void;
}

export const ProfileView: React.FC<ProfileViewProps> = ({
  isAuthenticated,
  profile,
  cvs,
  loading,
  onSaveProfile,
  onExtractFromLatestCv,
  onRequireAuth,
}) => {
  const [summary, setSummary] = useState('');
  const [targetRoles, setTargetRoles] = useState<string[]>([]);
  const [skills, setSkills] = useState<SkillItem[]>([]);
  const [experiences, setExperiences] = useState<ExperienceItem[]>([]);
  const [projects, setProjects] = useState<ProjectItem[]>([]);
  const [educations, setEducations] = useState<EducationItem[]>([]);

  const [newRole, setNewRole] = useState('');
  const [newSkillName, setNewSkillName] = useState('');
  const [newSkillLevel, setNewSkillLevel] = useState('intermediate');
  const [saving, setSaving] = useState(false);
  const [extracting, setExtracting] = useState(false);

  const [showAddExp, setShowAddExp] = useState(false);
  const [expForm, setExpForm] = useState<ExperienceItem>({
    company: '',
    role: '',
    start_date: '',
    end_date: '',
    description: '',
  });

  const [showAddProj, setShowAddProj] = useState(false);
  const [projForm, setProjForm] = useState<ProjectItem>({
    name: '',
    role: '',
    description: '',
    technologies: [],
  });
  const [projTechInput, setProjTechInput] = useState('');

  const [showAddEdu, setShowAddEdu] = useState(false);
  const [eduForm, setEduForm] = useState<EducationItem>({
    school: '',
    degree: '',
    field_of_study: '',
    start_year: undefined,
    end_year: undefined,
    gpa: undefined,
  });

  useEffect(() => {
    if (!profile) return;
    setSummary(profile.summary || '');
    setTargetRoles(profile.target_roles || []);
    setSkills(profile.skills || []);
    setExperiences(profile.experiences || []);
    setProjects(profile.projects || []);
    setEducations(profile.educations || []);
  }, [profile]);

  const groupedSkills = useMemo(() => {
    const groups: Record<string, Array<{ skill: SkillItem; index: number }>> = {};
    skills.forEach((skill, index) => {
      const cat = skill.category_title || 'Kỹ năng chuyên môn khác';
      if (!groups[cat]) groups[cat] = [];
      groups[cat].push({ skill, index });
    });
    return Object.entries(groups);
  }, [skills]);

  if (!isAuthenticated) {
    return (
      <div className="card empty-state">
        <User size={28} />
        <h2 style={{ margin: 0, fontSize: 17, color: 'var(--color-text-primary)' }}>
          Đăng nhập để chỉnh sửa hồ sơ năng lực cá nhân
        </h2>
        <p style={{ margin: 0, maxWidth: 440, fontSize: 13 }}>
          Hồ sơ năng lực cá nhân là nguồn dữ liệu chuẩn duy nhất dùng để so khớp việc làm, phân tích kỹ năng và tạo bản thảo CV.
        </p>
        <button type="button" className="btn btn-primary" onClick={onRequireAuth}>
          Đăng nhập ngay
        </button>
      </div>
    );
  }

  const handleSave = async () => {
    setSaving(true);
    try {
      await onSaveProfile({
        summary,
        target_roles: targetRoles,
        skills,
        experiences,
        projects,
        educations,
      });
    } finally {
      setSaving(false);
    }
  };

  const handleExtractLatest = async () => {
    const latest = cvs[0];
    if (!latest) return;
    setExtracting(true);
    try {
      await onExtractFromLatestCv(latest.id);
    } finally {
      setExtracting(false);
    }
  };

  const addRole = () => {
    const val = newRole.trim();
    if (!val || targetRoles.includes(val)) return;
    setTargetRoles([...targetRoles, val]);
    setNewRole('');
  };

  const addSkill = () => {
    const name = newSkillName.trim();
    if (!name) return;
    setSkills([...skills, { name, level: newSkillLevel }]);
    setNewSkillName('');
  };

  const addExperience = () => {
    if (!expForm.company.trim()) return;
    setExperiences([...experiences, { ...expForm }]);
    setExpForm({ company: '', role: '', start_date: '', end_date: '', description: '' });
    setShowAddExp(false);
  };

  const addProject = () => {
    if (!projForm.name.trim()) return;
    const techs = projTechInput
      .split(',')
      .map((t) => t.trim())
      .filter(Boolean);
    setProjects([...projects, { ...projForm, technologies: techs }]);
    setProjForm({ name: '', role: '', description: '', technologies: [] });
    setProjTechInput('');
    setShowAddProj(false);
  };

  const addEducation = () => {
    if (!eduForm.school.trim()) return;
    setEducations([...educations, { ...eduForm }]);
    setEduForm({ school: '', degree: '', field_of_study: '' });
    setShowAddEdu(false);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <h1 className="page-title">Hồ sơ năng lực cá nhân</h1>
            <span className="badge badge-accent">Độc lập với file CV</span>
          </div>
          <p className="page-subtitle">
            Nguồn dữ liệu chuẩn duy nhất phục vụ tìm kiếm việc làm, phân tích độ phù hợp và may đo CV chuẩn ATS.
          </p>
        </div>
        <div className="header-actions">
          {cvs.length > 0 && (
            <button
              type="button"
              className="btn btn-secondary"
              disabled={extracting}
              onClick={handleExtractLatest}
            >
              <RefreshCw size={14} />
              {extracting ? 'Đang trích xuất...' : 'Nạp từ CV gần nhất'}
            </button>
          )}
          <button
            type="button"
            className="btn btn-primary"
            disabled={saving || loading}
            onClick={handleSave}
          >
            <Save size={14} />
            {saving ? 'Đang lưu...' : 'Lưu thay đổi'}
          </button>
        </div>
      </div>

      {/* Row 1: Summary & Target Roles */}
      <div className="two-col-layout">
        <div className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 10 }}>
          <strong style={{ fontSize: 14 }}>1. Tóm tắt giới thiệu bản thân</strong>
          <textarea
            className="textarea"
            rows={4}
            placeholder="Mô tả ngắn gọn số năm kinh nghiệm, thế mạnh chuyên môn và mục tiêu nghề nghiệp của bạn..."
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
          />
        </div>

        <div className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 10 }}>
          <strong style={{ fontSize: 14 }}>2. Vị trí mục tiêu</strong>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {targetRoles.length === 0 ? (
              <span style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>
                Chưa có vị trí mục tiêu.
              </span>
            ) : (
              targetRoles.map((role) => (
                <span key={role} className="badge badge-accent">
                  {role}
                  <button
                    type="button"
                    onClick={() => setTargetRoles(targetRoles.filter((r) => r !== role))}
                    style={{
                      border: 'none',
                      background: 'transparent',
                      padding: 0,
                      marginLeft: 2,
                      color: 'inherit',
                      fontSize: 12,
                    }}
                    aria-label={`Xóa ${role}`}
                  >
                    ×
                  </button>
                </span>
              ))
            )}
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <input
              className="input"
              placeholder="Thêm vị trí (vd: Backend Developer)..."
              value={newRole}
              onChange={(e) => setNewRole(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addRole())}
            />
            <button type="button" className="btn btn-secondary" onClick={addRole}>
              <Plus size={14} />
              Thêm
            </button>
          </div>
          <div style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>
            Gợi ý tìm kiếm và chấm điểm phù hợp sẽ ưu tiên các nhóm vai trò này.
          </div>
        </div>
      </div>

      {/* Row 2: Categorized Normalized Skills */}
      <div className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 14 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <strong style={{ fontSize: 14 }}>
            3. Kỹ năng chuyên môn (Phân loại theo danh mục chuẩn hóa)
          </strong>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <input
              className="input"
              style={{ width: 200 }}
              placeholder="Tên kỹ năng (vd: FastAPI, K8s)..."
              value={newSkillName}
              onChange={(e) => setNewSkillName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addSkill())}
            />
            <select
              className="select"
              style={{ width: 135 }}
              value={newSkillLevel}
              onChange={(e) => setNewSkillLevel(e.target.value)}
            >
              <option value="basic">Cơ bản</option>
              <option value="intermediate">Trung bình</option>
              <option value="advanced">Nâng cao</option>
              <option value="senior">Chuyên sâu</option>
            </select>
            <button type="button" className="btn btn-secondary" onClick={addSkill}>
              <Plus size={14} />
              Thêm kỹ năng
            </button>
          </div>
        </div>

        {groupedSkills.length === 0 ? (
          <div style={{ fontSize: 12.5, color: 'var(--color-text-muted)' }}>
            Chưa có kỹ năng nào. Hãy thêm kỹ năng và bấm <strong>Lưu thay đổi</strong> để hệ thống tự động phân nhóm chuẩn hóa.
          </div>
        ) : (
          <div className="skill-cat-grid">
            {groupedSkills.map(([catTitle, items]) => (
              <div
                key={catTitle}
                className="card-elevated"
                style={{ padding: '12px 14px', display: 'flex', flexDirection: 'column', gap: 10 }}
              >
                <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--color-text-secondary)' }}>
                  {catTitle}
                </span>
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                  {items.map(({ skill, index }) => (
                    <span
                      key={`${skill.name}-${index}`}
                      className={`badge ${skill.is_hot_tech ? 'badge-accent' : ''}`}
                      title={
                        skill.canonical_name
                          ? `Tên chuẩn hóa: ${skill.canonical_name}`
                          : undefined
                      }
                    >
                      {skill.name}
                      {skill.level ? ` • ${skill.level}` : ''}
                      <button
                        type="button"
                        onClick={() => setSkills(skills.filter((_, i) => i !== index))}
                        style={{
                          border: 'none',
                          background: 'transparent',
                          padding: 0,
                          marginLeft: 2,
                          color: 'inherit',
                        }}
                        aria-label={`Xóa ${skill.name}`}
                      >
                        ×
                      </button>
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}

        <div style={{ fontSize: 12, color: 'var(--color-text-muted)' }}>
          Tên hiển thị gốc của bạn luôn được giữ nguyên; khi lưu, hệ thống tự động liên kết tên chuẩn hóa để đối chiếu đồng nghĩa chính xác với JD.
        </div>
      </div>

      {/* Row 3: Experiences + Projects & Educations */}
      <div className="two-col-layout">
        {/* Experiences */}
        <div className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <strong style={{ fontSize: 14 }}>4. Kinh nghiệm làm việc</strong>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setShowAddExp((v) => !v)}
            >
              <Plus size={12} />
              Thêm kinh nghiệm
            </button>
          </div>

          {showAddExp && (
            <div className="card-elevated" style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 8 }}>
              <input
                className="input"
                placeholder="Tên công ty *"
                value={expForm.company}
                onChange={(e) => setExpForm({ ...expForm, company: e.target.value })}
              />
              <input
                className="input"
                placeholder="Chức danh / Vai trò"
                value={expForm.role || ''}
                onChange={(e) => setExpForm({ ...expForm, role: e.target.value })}
              />
              <div style={{ display: 'flex', gap: 8 }}>
                <input
                  className="input"
                  placeholder="Từ (vd: 01/2023)"
                  value={expForm.start_date || ''}
                  onChange={(e) => setExpForm({ ...expForm, start_date: e.target.value })}
                />
                <input
                  className="input"
                  placeholder="Đến (vd: Hiện tại)"
                  value={expForm.end_date || ''}
                  onChange={(e) => setExpForm({ ...expForm, end_date: e.target.value })}
                />
              </div>
              <textarea
                className="textarea"
                placeholder="Mô tả thành tựu và công việc chính..."
                value={expForm.description || ''}
                onChange={(e) => setExpForm({ ...expForm, description: e.target.value })}
              />
              <div style={{ display: 'flex', gap: 8 }}>
                <button type="button" className="btn btn-primary btn-sm" onClick={addExperience}>
                  Thêm vào danh sách
                </button>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => setShowAddExp(false)}
                >
                  Hủy
                </button>
              </div>
            </div>
          )}

          {experiences.length === 0 ? (
            <div style={{ fontSize: 12.5, color: 'var(--color-text-muted)' }}>
              Chưa có kinh nghiệm làm việc nào.
            </div>
          ) : (
            experiences.map((exp, idx) => (
              <div
                key={`${exp.company}-${idx}`}
                className="card-elevated"
                style={{ padding: '12px 14px', display: 'flex', flexDirection: 'column', gap: 4 }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <strong style={{ fontSize: 13 }}>
                    {exp.role || exp.position || 'Vị trí'} • {exp.company}
                  </strong>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    style={{ height: 24, padding: '0 6px' }}
                    onClick={() => setExperiences(experiences.filter((_, i) => i !== idx))}
                    aria-label="Xóa kinh nghiệm"
                  >
                    <Trash2 size={12} />
                  </button>
                </div>
                {(exp.start_date || exp.end_date) && (
                  <div style={{ fontSize: 11.5, color: 'var(--color-text-muted)' }}>
                    {exp.start_date || ''} {exp.end_date ? `– ${exp.end_date}` : ''}
                  </div>
                )}
                {exp.description && (
                  <p style={{ margin: '4px 0 0', fontSize: 12.5, color: 'var(--color-text-secondary)' }}>
                    {exp.description}
                  </p>
                )}
              </div>
            ))
          )}
        </div>

        {/* Projects & Education */}
        <div className="card" style={{ padding: 18, display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            <strong style={{ fontSize: 14 }}>5. Dự án nổi bật & Học vấn</strong>
            <div style={{ display: 'flex', gap: 6 }}>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setShowAddProj((v) => !v)}
              >
                <Plus size={12} />
                Dự án
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setShowAddEdu((v) => !v)}
              >
                <Plus size={12} />
                Học vấn
              </button>
            </div>
          </div>

          {showAddProj && (
            <div className="card-elevated" style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 8 }}>
              <input
                className="input"
                placeholder="Tên dự án *"
                value={projForm.name}
                onChange={(e) => setProjForm({ ...projForm, name: e.target.value })}
              />
              <input
                className="input"
                placeholder="Công nghệ (phân cách bởi dấu phẩy)"
                value={projTechInput}
                onChange={(e) => setProjTechInput(e.target.value)}
              />
              <textarea
                className="textarea"
                placeholder="Mô tả dự án và đóng góp của bạn..."
                value={projForm.description || ''}
                onChange={(e) => setProjForm({ ...projForm, description: e.target.value })}
              />
              <div style={{ display: 'flex', gap: 8 }}>
                <button type="button" className="btn btn-primary btn-sm" onClick={addProject}>
                  Thêm dự án
                </button>
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => setShowAddProj(false)}>
                  Hủy
                </button>
              </div>
            </div>
          )}

          {showAddEdu && (
            <div className="card-elevated" style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 8 }}>
              <input
                className="input"
                placeholder="Tên trường *"
                value={eduForm.school}
                onChange={(e) => setEduForm({ ...eduForm, school: e.target.value })}
              />
              <input
                className="input"
                placeholder="Bằng cấp / Chuyên ngành"
                value={eduForm.degree || ''}
                onChange={(e) => setEduForm({ ...eduForm, degree: e.target.value })}
              />
              <div style={{ display: 'flex', gap: 8 }}>
                <input
                  className="input"
                  type="number"
                  placeholder="Năm bắt đầu"
                  value={eduForm.start_year || ''}
                  onChange={(e) =>
                    setEduForm({ ...eduForm, start_year: e.target.value ? Number(e.target.value) : undefined })
                  }
                />
                <input
                  className="input"
                  type="number"
                  placeholder="Năm tốt nghiệp"
                  value={eduForm.end_year || ''}
                  onChange={(e) =>
                    setEduForm({ ...eduForm, end_year: e.target.value ? Number(e.target.value) : undefined })
                  }
                />
              </div>
              <div style={{ display: 'flex', gap: 8 }}>
                <button type="button" className="btn btn-primary btn-sm" onClick={addEducation}>
                  Thêm học vấn
                </button>
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => setShowAddEdu(false)}>
                  Hủy
                </button>
              </div>
            </div>
          )}

          {projects.map((p, idx) => (
            <div
              key={`${p.name}-${idx}`}
              className="card-elevated"
              style={{ padding: '12px 14px', display: 'flex', flexDirection: 'column', gap: 4 }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <strong style={{ fontSize: 13 }}>{p.name}</strong>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  style={{ height: 24, padding: '0 6px' }}
                  onClick={() => setProjects(projects.filter((_, i) => i !== idx))}
                >
                  <Trash2 size={12} />
                </button>
              </div>
              {p.technologies && p.technologies.length > 0 && (
                <div style={{ fontSize: 11.5, fontWeight: 500, color: 'var(--color-brand-text)' }}>
                  {p.technologies.join(' • ')}
                </div>
              )}
              {p.description && (
                <p style={{ margin: '2px 0 0', fontSize: 12.5, color: 'var(--color-text-secondary)' }}>
                  {p.description}
                </p>
              )}
            </div>
          ))}

          {educations.map((ed, idx) => (
            <div
              key={`${ed.school}-${idx}`}
              className="card-elevated"
              style={{ padding: '12px 14px', display: 'flex', flexDirection: 'column', gap: 3 }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <strong style={{ fontSize: 13 }}>{ed.school}</strong>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  style={{ height: 24, padding: '0 6px' }}
                  onClick={() => setEducations(educations.filter((_, i) => i !== idx))}
                >
                  <Trash2 size={12} />
                </button>
              </div>
              <div style={{ fontSize: 12, color: 'var(--color-brand-text)' }}>
                {[ed.degree, ed.field_of_study, ed.start_year && ed.end_year ? `${ed.start_year} – ${ed.end_year}` : null, ed.gpa ? `GPA ${ed.gpa}` : null]
                  .filter(Boolean)
                  .join(' • ')}
              </div>
            </div>
          ))}

          {projects.length === 0 && educations.length === 0 && (
            <div style={{ fontSize: 12.5, color: 'var(--color-text-muted)' }}>
              Chưa có dự án hoặc học vấn nào được lưu.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
