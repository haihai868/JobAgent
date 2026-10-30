import React, { useState } from 'react';
import { useApp } from '../../context/AppContext';
import { useAuth } from '../../context/AuthContext';
import {
  Save,
  Plus,
  Trash2,
  Edit2,
  Check,
  X,
  UserCheck,
  Briefcase,
  GraduationCap,
  Code,
  Sparkles,
  Calendar,
  Building2,
  School,
  FileText,
} from 'lucide-react';
import { SkillItem, ExperienceItem, EducationItem, ProjectItem } from '../../types';

export const ProfileEditor: React.FC = () => {
  const { profile, updateProfile, openAIDrawerWithPrompt, addToast } = useApp();
  const { isAuthenticated, openAuthModal } = useAuth();

  const [summary, setSummary] = useState(profile?.summary || '');
  const [targetRoles, setTargetRoles] = useState<string[]>(profile?.target_roles || []);
  const [newRole, setNewRole] = useState('');

  const [skills, setSkills] = useState<SkillItem[]>(profile?.skills || []);
  const [newSkillName, setNewSkillName] = useState('');
  const [newSkillLevel, setNewSkillLevel] = useState<'BASIC' | 'INTERMEDIATE' | 'ADVANCED'>('INTERMEDIATE');

  // Work Experiences state
  const [experiences, setExperiences] = useState<ExperienceItem[]>(profile?.experiences || []);
  const [isAddingExp, setIsAddingExp] = useState(false);
  const [newExpCompany, setNewExpCompany] = useState('');
  const [newExpPosition, setNewExpPosition] = useState('');
  const [newExpStartDate, setNewExpStartDate] = useState('');
  const [newExpEndDate, setNewExpEndDate] = useState('');
  const [newExpDescription, setNewExpDescription] = useState('');

  // Editing single experience inline
  const [editingExpIndex, setEditingExpIndex] = useState<number | null>(null);
  const [editExpCompany, setEditExpCompany] = useState('');
  const [editExpPosition, setEditExpPosition] = useState('');
  const [editExpStartDate, setEditExpStartDate] = useState('');
  const [editExpEndDate, setEditExpEndDate] = useState('');
  const [editExpDescription, setEditExpDescription] = useState('');

  // Educations state
  const [educations, setEducations] = useState<EducationItem[]>(profile?.educations || []);
  const [isAddingEdu, setIsAddingEdu] = useState(false);
  const [newEduSchool, setNewEduSchool] = useState('');
  const [newEduDegree, setNewEduDegree] = useState('');
  const [newEduFieldOfStudy, setNewEduFieldOfStudy] = useState('');
  const [newEduStartYear, setNewEduStartYear] = useState<string>('');
  const [newEduEndYear, setNewEduEndYear] = useState<string>('');
  const [newEduGpa, setNewEduGpa] = useState<string>('');

  // Editing single education inline
  const [editingEduIndex, setEditingEduIndex] = useState<number | null>(null);
  const [editEduSchool, setEditEduSchool] = useState('');
  const [editEduDegree, setEditEduDegree] = useState('');
  const [editEduFieldOfStudy, setEditEduFieldOfStudy] = useState('');
  const [editEduStartYear, setEditEduStartYear] = useState<string>('');
  const [editEduEndYear, setEditEduEndYear] = useState<string>('');
  const [editEduGpa, setEditEduGpa] = useState<string>('');

  const [projects, setProjects] = useState<ProjectItem[]>(profile?.projects || []);
  const [isSaving, setIsSaving] = useState(false);

  if (!isAuthenticated) {
    return (
      <div style={{ textAlign: 'center', padding: '64px 20px' }}>
        <div className="card" style={{ maxWidth: 520, margin: '0 auto', padding: '48px 32px', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 16 }}>
          <div style={{ width: 64, height: 64, borderRadius: '50%', background: 'rgba(16, 185, 129, 0.1)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--success)' }}>
            <UserCheck size={32} />
          </div>
          <h2 style={{ fontSize: '1.35rem', color: 'var(--text-main)', margin: 0 }}>
            Hồ Sơ Ứng Viên Cá Nhân
          </h2>
          <p style={{ fontSize: '0.9rem', color: 'var(--text-muted)', lineHeight: 1.6, margin: 0 }}>
            Hồ sơ năng lực (Candidate Profile) là thông tin cá nhân bảo mật để đánh giá mức độ tương thích công việc và tối ưu CV. Vui lòng đăng nhập để xem và cập nhật hồ sơ của bạn.
          </p>
          <button className="btn btn-primary" onClick={() => openAuthModal('login')} style={{ marginTop: 8 }}>
            Đăng nhập để xem Hồ sơ
          </button>
        </div>
      </div>
    );
  }

  // Sync if profile changes from outside (e.g. CV extraction)
  React.useEffect(() => {
    if (profile) {
      setSummary(profile.summary || '');
      setTargetRoles(profile.target_roles || []);
      setSkills(profile.skills || []);
      setExperiences(profile.experiences || []);
      setEducations(profile.educations || []);
      setProjects(profile.projects || []);
    }
  }, [profile]);

  // Target roles handlers
  const handleAddRole = (e: React.FormEvent) => {
    e.preventDefault();
    if (newRole.trim() && !targetRoles.includes(newRole.trim())) {
      setTargetRoles([...targetRoles, newRole.trim()]);
      setNewRole('');
    }
  };

  const handleRemoveRole = (role: string) => {
    setTargetRoles(targetRoles.filter(r => r !== role));
  };

  // Skills handlers
  const handleAddSkill = (e: React.FormEvent) => {
    e.preventDefault();
    if (newSkillName.trim()) {
      setSkills([...skills, { name: newSkillName.trim(), level: newSkillLevel, years: 1 }]);
      setNewSkillName('');
    }
  };

  const handleRemoveSkill = (name: string) => {
    setSkills(skills.filter(s => s.name !== name));
  };

  // Experiences handlers
  const handleAddExperienceSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newExpCompany.trim() || !newExpPosition.trim()) {
      addToast('Vui lòng nhập tên công ty và vị trí công việc.', 'error');
      return;
    }

    const item: ExperienceItem = {
      company: newExpCompany.trim(),
      position: newExpPosition.trim(),
      start_date: newExpStartDate.trim() || '2023',
      end_date: newExpEndDate.trim() || undefined,
      description: newExpDescription.trim(),
    };

    setExperiences([item, ...experiences]);
    setNewExpCompany('');
    setNewExpPosition('');
    setNewExpStartDate('');
    setNewExpEndDate('');
    setNewExpDescription('');
    setIsAddingExp(false);
    addToast('Đã thêm kinh nghiệm làm việc mới!', 'success');
  };

  const handleStartEditExp = (index: number) => {
    const exp = experiences[index];
    setEditingExpIndex(index);
    setEditExpCompany(exp.company || '');
    setEditExpPosition(exp.position || '');
    setEditExpStartDate(exp.start_date || '');
    setEditExpEndDate(exp.end_date || '');
    setEditExpDescription(exp.description || '');
  };

  const handleSaveEditExp = (index: number) => {
    if (!editExpCompany.trim() || !editExpPosition.trim()) {
      addToast('Tên công ty và vị trí không được để trống.', 'error');
      return;
    }

    const updated = [...experiences];
    updated[index] = {
      ...updated[index],
      company: editExpCompany.trim(),
      position: editExpPosition.trim(),
      start_date: editExpStartDate.trim(),
      end_date: editExpEndDate.trim() || undefined,
      description: editExpDescription.trim(),
    };
    setExperiences(updated);
    setEditingExpIndex(null);
    addToast('Đã cập nhật kinh nghiệm làm việc!', 'success');
  };

  const handleDeleteExp = (index: number) => {
    if (window.confirm('Bạn có chắc chắn muốn xóa kinh nghiệm làm việc này?')) {
      setExperiences(experiences.filter((_, i) => i !== index));
      if (editingExpIndex === index) setEditingExpIndex(null);
      addToast('Đã xóa kinh nghiệm làm việc.', 'info');
    }
  };

  // Educations handlers
  const handleAddEducationSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newEduSchool.trim()) {
      addToast('Vui lòng nhập tên trường / cơ sở đào tạo.', 'error');
      return;
    }

    const item: EducationItem = {
      school: newEduSchool.trim(),
      degree: newEduDegree.trim() || 'Cử nhân / Kỹ sư',
      field_of_study: newEduFieldOfStudy.trim() || 'Công nghệ thông tin',
      start_year: newEduStartYear ? parseInt(newEduStartYear, 10) : new Date().getFullYear() - 4,
      end_year: newEduEndYear ? parseInt(newEduEndYear, 10) : undefined,
      gpa: newEduGpa ? parseFloat(newEduGpa) : undefined,
    };

    setEducations([item, ...educations]);
    setNewEduSchool('');
    setNewEduDegree('');
    setNewEduFieldOfStudy('');
    setNewEduStartYear('');
    setNewEduEndYear('');
    setNewEduGpa('');
    setIsAddingEdu(false);
    addToast('Đã thêm thông tin học vấn mới!', 'success');
  };

  const handleStartEditEdu = (index: number) => {
    const edu = educations[index];
    setEditingEduIndex(index);
    setEditEduSchool(edu.school || '');
    setEditEduDegree(edu.degree || '');
    setEditEduFieldOfStudy(edu.field_of_study || '');
    setEditEduStartYear(edu.start_year ? String(edu.start_year) : '');
    setEditEduEndYear(edu.end_year ? String(edu.end_year) : '');
    setEditEduGpa(edu.gpa !== undefined ? String(edu.gpa) : '');
  };

  const handleSaveEditEdu = (index: number) => {
    if (!editEduSchool.trim()) {
      addToast('Tên trường không được để trống.', 'error');
      return;
    }

    const updated = [...educations];
    updated[index] = {
      ...updated[index],
      school: editEduSchool.trim(),
      degree: editEduDegree.trim(),
      field_of_study: editEduFieldOfStudy.trim(),
      start_year: editEduStartYear ? parseInt(editEduStartYear, 10) : updated[index].start_year,
      end_year: editEduEndYear ? parseInt(editEduEndYear, 10) : undefined,
      gpa: editEduGpa ? parseFloat(editEduGpa) : undefined,
    };
    setEducations(updated);
    setEditingEduIndex(null);
    addToast('Đã cập nhật thông tin học vấn!', 'success');
  };

  const handleDeleteEdu = (index: number) => {
    if (window.confirm('Bạn có chắc chắn muốn xóa thông tin học vấn này?')) {
      setEducations(educations.filter((_, i) => i !== index));
      if (editingEduIndex === index) setEditingEduIndex(null);
      addToast('Đã xóa học vấn.', 'info');
    }
  };

  // Top Master Save button
  const handleSave = async () => {
    setIsSaving(true);
    try {
      await updateProfile({
        summary,
        target_roles: targetRoles,
        skills,
        experiences,
        educations,
        projects,
      });
      addToast('Đã lưu tất cả thay đổi vào Hồ sơ ứng viên thành công!', 'success');
    } catch {
      addToast('Lỗi khi lưu hồ sơ. Vui lòng thử lại.', 'error');
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div>
      {/* Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 28 }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 6 }}>
            <h1 style={{ fontSize: '1.6rem', color: 'var(--text-main)' }}>
              Hồ Sơ Ứng Viên Chuẩn Hóa
            </h1>
            <span className="badge badge-success">Candidate Profile 1-to-1</span>
          </div>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            Hồ sơ chuẩn hóa duy nhất của tài khoản. Được dùng trực tiếp bởi Trợ lý AI để đối chiếu JD,
            tính điểm phù hợp (Fit Score) và phân tích lỗ hổng kỹ năng (Skill Gap).
          </p>
        </div>

        <div style={{ display: 'flex', gap: 12 }}>
          <button
            className="btn btn-hitl"
            onClick={() => openAIDrawerWithPrompt('Đề xuất cập nhật kỹ năng mới cho hồ sơ của tôi')}
          >
            <Sparkles size={16} />
            <span>AI Gợi ý cập nhật</span>
          </button>
          <button className="btn btn-primary" onClick={handleSave} disabled={isSaving}>
            <Save size={16} />
            <span>{isSaving ? 'Đang lưu...' : 'Lưu Thay Đổi'}</span>
          </button>
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
        {/* Section 1: Summary */}
        <div className="card">
          <h2 style={{ fontSize: '1.1rem', marginBottom: 12, display: 'flex', alignItems: 'center', gap: 8 }}>
            <UserCheck size={18} color="var(--primary)" />
            <span>1. Tóm tắt giới thiệu bản thân (Summary)</span>
          </h2>
          <textarea
            className="form-textarea"
            rows={4}
            value={summary}
            onChange={e => setSummary(e.target.value)}
            placeholder="Mô tả ngắn gọn kinh nghiệm, thế mạnh kỹ thuật và định hướng nghề nghiệp..."
          />
        </div>

        {/* Section 2: Target Roles */}
        <div className="card">
          <h2 style={{ fontSize: '1.1rem', marginBottom: 12, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Briefcase size={18} color="var(--info)" />
            <span>2. Vị trí công việc mục tiêu (Target Roles)</span>
          </h2>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 16 }}>
            {targetRoles.map(role => (
              <span
                key={role}
                className="badge badge-primary"
                style={{ fontSize: '0.85rem', padding: '6px 12px', display: 'flex', alignItems: 'center', gap: 8 }}
              >
                <span>{role}</span>
                <span
                  style={{ cursor: 'pointer', opacity: 0.7 }}
                  onClick={() => handleRemoveRole(role)}
                >
                  ×
                </span>
              </span>
            ))}
          </div>

          <form onSubmit={handleAddRole} style={{ display: 'flex', gap: 10, maxWidth: 460 }}>
            <input
              type="text"
              className="form-input"
              placeholder="Nhập vị trí mong muốn (vd: Data Engineer)..."
              value={newRole}
              onChange={e => setNewRole(e.target.value)}
            />
            <button type="submit" className="btn btn-secondary">
              <Plus size={16} /> Thêm
            </button>
          </form>
        </div>

        {/* Section 3: Skills Grid */}
        <div className="card">
          <h2 style={{ fontSize: '1.1rem', marginBottom: 12, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Code size={18} color="var(--hitl-accent)" />
            <span>3. Kỹ năng chuyên môn (Skills & Proficiency)</span>
          </h2>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, marginBottom: 18 }}>
            {skills.map(s => {
              let badgeColor = 'var(--text-muted)';
              if (s.level === 'ADVANCED') badgeColor = 'var(--success)';
              if (s.level === 'INTERMEDIATE') badgeColor = 'var(--primary)';

              return (
                <div
                  key={s.name}
                  style={{
                    background: 'var(--bg-surface-elevated)',
                    border: '1px solid var(--border-color)',
                    borderRadius: 'var(--radius-md)',
                    padding: '8px 14px',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 10,
                  }}
                >
                  <strong style={{ fontSize: '0.9rem', color: 'var(--text-main)' }}>{s.name}</strong>
                  <span style={{ fontSize: '0.75rem', fontWeight: 600, color: badgeColor }}>
                    {s.level}
                  </span>
                  <button
                    onClick={() => handleRemoveSkill(s.name)}
                    style={{ background: 'transparent', border: 'none', color: 'var(--text-dim)', cursor: 'pointer', display: 'flex' }}
                  >
                    ×
                  </button>
                </div>
              );
            })}
          </div>

          <form onSubmit={handleAddSkill} style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <input
              type="text"
              className="form-input"
              style={{ width: 240 }}
              placeholder="Tên kỹ năng (vd: Kafka, Docker)"
              value={newSkillName}
              onChange={e => setNewSkillName(e.target.value)}
            />
            <select
              className="form-select"
              style={{ width: 160 }}
              value={newSkillLevel}
              onChange={e => setNewSkillLevel(e.target.value as any)}
            >
              <option value="BASIC">BASIC</option>
              <option value="INTERMEDIATE">INTERMEDIATE</option>
              <option value="ADVANCED">ADVANCED</option>
            </select>
            <button type="submit" className="btn btn-secondary">
              <Plus size={16} /> Thêm kỹ năng
            </button>
          </form>
        </div>

        {/* Section 4: Work Experience with Full Manual Editing */}
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
            <h2 style={{ fontSize: '1.1rem', margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Briefcase size={18} color="var(--warning)" />
              <span>4. Kinh nghiệm làm việc (Work Experiences)</span>
            </h2>
            <button
              className="btn btn-secondary btn-sm"
              onClick={() => setIsAddingExp(!isAddingExp)}
              style={{ display: 'flex', alignItems: 'center', gap: 6 }}
            >
              {isAddingExp ? <X size={15} /> : <Plus size={15} />}
              <span>{isAddingExp ? 'Đóng form' : 'Thêm kinh nghiệm'}</span>
            </button>
          </div>

          {/* Add Experience Form */}
          {isAddingExp && (
            <form
              onSubmit={handleAddExperienceSubmit}
              style={{
                background: 'var(--bg-surface-elevated)',
                border: '1.5px dashed var(--primary)',
                borderRadius: 'var(--radius-md)',
                padding: 18,
                marginBottom: 18,
                display: 'flex',
                flexDirection: 'column',
                gap: 12,
              }}
            >
              <div style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--primary)', display: 'flex', alignItems: 'center', gap: 6 }}>
                <Plus size={16} /> Thêm vị trí kinh nghiệm mới
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                <div className="form-group">
                  <label className="form-label" style={{ fontSize: '0.8rem' }}>
                    Công ty / Doanh nghiệp *
                  </label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="VD: VNG Corporation, FPT Software..."
                    value={newExpCompany}
                    onChange={e => setNewExpCompany(e.target.value)}
                    required
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" style={{ fontSize: '0.8rem' }}>
                    Vị trí / Chức danh *
                  </label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="VD: Senior Backend Developer"
                    value={newExpPosition}
                    onChange={e => setNewExpPosition(e.target.value)}
                    required
                  />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                <div className="form-group">
                  <label className="form-label" style={{ fontSize: '0.8rem' }}>
                    Thời gian bắt đầu
                  </label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="VD: 2022-06 hoặc 2022"
                    value={newExpStartDate}
                    onChange={e => setNewExpStartDate(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" style={{ fontSize: '0.8rem' }}>
                    Thời gian kết thúc (để trống nếu Hiện tại)
                  </label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="VD: 2024-09 hoặc để trống"
                    value={newExpEndDate}
                    onChange={e => setNewExpEndDate(e.target.value)}
                  />
                </div>
              </div>

              <div className="form-group">
                <label className="form-label" style={{ fontSize: '0.8rem' }}>
                  Mô tả công việc & Thành tựu nổi bật
                </label>
                <textarea
                  className="form-textarea"
                  rows={3}
                  placeholder="Mô tả các dự án phụ trách, công nghệ sử dụng và kết quả đạt được..."
                  value={newExpDescription}
                  onChange={e => setNewExpDescription(e.target.value)}
                />
              </div>

              <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end', marginTop: 4 }}>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => setIsAddingExp(false)}
                >
                  Hủy
                </button>
                <button type="submit" className="btn btn-primary btn-sm">
                  <Plus size={15} /> Thêm vào danh sách
                </button>
              </div>
            </form>
          )}

          {/* Experience List */}
          {experiences.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '24px 16px', color: 'var(--text-dim)', fontSize: '0.88rem' }}>
              Chưa có thông tin kinh nghiệm làm việc. Nhấn <strong>"Thêm kinh nghiệm"</strong> để bổ sung.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              {experiences.map((exp, idx) => {
                const isEditing = editingExpIndex === idx;

                if (isEditing) {
                  return (
                    <div
                      key={idx}
                      style={{
                        background: 'var(--bg-surface-elevated)',
                        border: '1.5px solid var(--primary)',
                        borderRadius: 'var(--radius-md)',
                        padding: 18,
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 12,
                      }}
                    >
                      <div style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--primary)' }}>
                        Chỉnh sửa kinh nghiệm #{idx + 1}
                      </div>

                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                        <div className="form-group">
                          <label className="form-label" style={{ fontSize: '0.8rem' }}>Công ty</label>
                          <input
                            type="text"
                            className="form-input"
                            value={editExpCompany}
                            onChange={e => setEditExpCompany(e.target.value)}
                          />
                        </div>
                        <div className="form-group">
                          <label className="form-label" style={{ fontSize: '0.8rem' }}>Vị trí</label>
                          <input
                            type="text"
                            className="form-input"
                            value={editExpPosition}
                            onChange={e => setEditExpPosition(e.target.value)}
                          />
                        </div>
                      </div>

                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                        <div className="form-group">
                          <label className="form-label" style={{ fontSize: '0.8rem' }}>Bắt đầu</label>
                          <input
                            type="text"
                            className="form-input"
                            value={editExpStartDate}
                            onChange={e => setEditExpStartDate(e.target.value)}
                          />
                        </div>
                        <div className="form-group">
                          <label className="form-label" style={{ fontSize: '0.8rem' }}>Kết thúc</label>
                          <input
                            type="text"
                            className="form-input"
                            placeholder="Để trống nếu Hiện tại"
                            value={editExpEndDate}
                            onChange={e => setEditExpEndDate(e.target.value)}
                          />
                        </div>
                      </div>

                      <div className="form-group">
                        <label className="form-label" style={{ fontSize: '0.8rem' }}>Mô tả công việc</label>
                        <textarea
                          className="form-textarea"
                          rows={3}
                          value={editExpDescription}
                          onChange={e => setEditExpDescription(e.target.value)}
                        />
                      </div>

                      <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => setEditingExpIndex(null)}
                        >
                          Hủy
                        </button>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => handleSaveEditExp(idx)}
                        >
                          <Check size={15} /> Cập nhật
                        </button>
                      </div>
                    </div>
                  );
                }

                return (
                  <div
                    key={idx}
                    style={{
                      background: 'var(--bg-surface-elevated)',
                      border: '1px solid var(--border-color)',
                      borderRadius: 'var(--radius-md)',
                      padding: 18,
                      position: 'relative',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 8 }}>
                      <div>
                        <h3 style={{ fontSize: '1.02rem', color: 'var(--text-main)', margin: '0 0 3px 0' }}>
                          {exp.position}
                        </h3>
                        <div style={{ fontSize: '0.88rem', color: 'var(--primary)', fontWeight: 600 }}>
                          {exp.company}
                        </div>
                      </div>

                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginRight: 6 }}>
                          {exp.start_date} — {exp.end_date || 'Hiện tại'}
                        </span>
                        <button
                          className="btn btn-secondary btn-icon-only btn-sm"
                          onClick={() => handleStartEditExp(idx)}
                          title="Chỉnh sửa kinh nghiệm này"
                        >
                          <Edit2 size={14} />
                        </button>
                        <button
                          className="btn btn-secondary btn-icon-only btn-sm"
                          onClick={() => handleDeleteExp(idx)}
                          title="Xóa kinh nghiệm này"
                        >
                          <Trash2 size={14} color="var(--danger)" />
                        </button>
                      </div>
                    </div>

                    <p style={{ fontSize: '0.86rem', color: 'var(--text-muted)', lineHeight: 1.6, margin: 0 }}>
                      {exp.description || 'Chưa có mô tả chi tiết.'}
                    </p>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Section 5: Educations with Full Manual Editing */}
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
            <h2 style={{ fontSize: '1.1rem', margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
              <GraduationCap size={18} color="var(--info)" />
              <span>5. Học vấn (Educations)</span>
            </h2>
            <button
              className="btn btn-secondary btn-sm"
              onClick={() => setIsAddingEdu(!isAddingEdu)}
              style={{ display: 'flex', alignItems: 'center', gap: 6 }}
            >
              {isAddingEdu ? <X size={15} /> : <Plus size={15} />}
              <span>{isAddingEdu ? 'Đóng form' : 'Thêm học vấn'}</span>
            </button>
          </div>

          {/* Add Education Form */}
          {isAddingEdu && (
            <form
              onSubmit={handleAddEducationSubmit}
              style={{
                background: 'var(--bg-surface-elevated)',
                border: '1.5px dashed var(--info)',
                borderRadius: 'var(--radius-md)',
                padding: 18,
                marginBottom: 18,
                display: 'flex',
                flexDirection: 'column',
                gap: 12,
              }}
            >
              <div style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--info)', display: 'flex', alignItems: 'center', gap: 6 }}>
                <Plus size={16} /> Thêm thông tin học vấn mới
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                <div className="form-group">
                  <label className="form-label" style={{ fontSize: '0.8rem' }}>
                    Trường / Cơ sở đào tạo *
                  </label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="VD: Đại học Bách Khoa, Đại học FPT..."
                    value={newEduSchool}
                    onChange={e => setNewEduSchool(e.target.value)}
                    required
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" style={{ fontSize: '0.8rem' }}>
                    Bằng cấp / Trình độ
                  </label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="VD: Kỹ sư, Cử nhân, Thạc sĩ..."
                    value={newEduDegree}
                    onChange={e => setNewEduDegree(e.target.value)}
                  />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr 1fr', gap: 12 }}>
                <div className="form-group">
                  <label className="form-label" style={{ fontSize: '0.8rem' }}>
                    Chuyên ngành
                  </label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="VD: Công nghệ Thông tin"
                    value={newEduFieldOfStudy}
                    onChange={e => setNewEduFieldOfStudy(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" style={{ fontSize: '0.8rem' }}>Năm bắt đầu</label>
                  <input
                    type="number"
                    className="form-input"
                    placeholder="VD: 2020"
                    value={newEduStartYear}
                    onChange={e => setNewEduStartYear(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" style={{ fontSize: '0.8rem' }}>Năm kết thúc</label>
                  <input
                    type="number"
                    className="form-input"
                    placeholder="VD: 2024"
                    value={newEduEndYear}
                    onChange={e => setNewEduEndYear(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" style={{ fontSize: '0.8rem' }}>GPA (tùy chọn)</label>
                  <input
                    type="number"
                    step="0.01"
                    className="form-input"
                    placeholder="VD: 3.6"
                    value={newEduGpa}
                    onChange={e => setNewEduGpa(e.target.value)}
                  />
                </div>
              </div>

              <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end', marginTop: 4 }}>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => setIsAddingEdu(false)}
                >
                  Hủy
                </button>
                <button type="submit" className="btn btn-primary btn-sm">
                  <Plus size={15} /> Thêm vào danh sách
                </button>
              </div>
            </form>
          )}

          {/* Education List */}
          {educations.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '24px 16px', color: 'var(--text-dim)', fontSize: '0.88rem' }}>
              Chưa có thông tin học vấn. Nhấn <strong>"Thêm học vấn"</strong> để bổ sung.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
              {educations.map((edu, idx) => {
                const isEditing = editingEduIndex === idx;

                if (isEditing) {
                  return (
                    <div
                      key={idx}
                      style={{
                        background: 'var(--bg-surface-elevated)',
                        border: '1.5px solid var(--info)',
                        borderRadius: 'var(--radius-md)',
                        padding: 18,
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 12,
                      }}
                    >
                      <div style={{ fontSize: '0.85rem', fontWeight: 700, color: 'var(--info)' }}>
                        Chỉnh sửa học vấn #{idx + 1}
                      </div>

                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
                        <div className="form-group">
                          <label className="form-label" style={{ fontSize: '0.8rem' }}>Trường / Đơn vị đào tạo</label>
                          <input
                            type="text"
                            className="form-input"
                            value={editEduSchool}
                            onChange={e => setEditEduSchool(e.target.value)}
                          />
                        </div>
                        <div className="form-group">
                          <label className="form-label" style={{ fontSize: '0.8rem' }}>Bằng cấp</label>
                          <input
                            type="text"
                            className="form-input"
                            value={editEduDegree}
                            onChange={e => setEditEduDegree(e.target.value)}
                          />
                        </div>
                      </div>

                      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr 1fr', gap: 12 }}>
                        <div className="form-group">
                          <label className="form-label" style={{ fontSize: '0.8rem' }}>Chuyên ngành</label>
                          <input
                            type="text"
                            className="form-input"
                            value={editEduFieldOfStudy}
                            onChange={e => setEditEduFieldOfStudy(e.target.value)}
                          />
                        </div>
                        <div className="form-group">
                          <label className="form-label" style={{ fontSize: '0.8rem' }}>Năm bắt đầu</label>
                          <input
                            type="number"
                            className="form-input"
                            value={editEduStartYear}
                            onChange={e => setEditEduStartYear(e.target.value)}
                          />
                        </div>
                        <div className="form-group">
                          <label className="form-label" style={{ fontSize: '0.8rem' }}>Năm kết thúc</label>
                          <input
                            type="number"
                            className="form-input"
                            value={editEduEndYear}
                            onChange={e => setEditEduEndYear(e.target.value)}
                          />
                        </div>
                        <div className="form-group">
                          <label className="form-label" style={{ fontSize: '0.8rem' }}>GPA</label>
                          <input
                            type="number"
                            step="0.01"
                            className="form-input"
                            value={editEduGpa}
                            onChange={e => setEditEduGpa(e.target.value)}
                          />
                        </div>
                      </div>

                      <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => setEditingEduIndex(null)}
                        >
                          Hủy
                        </button>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => handleSaveEditEdu(idx)}
                        >
                          <Check size={15} /> Cập nhật
                        </button>
                      </div>
                    </div>
                  );
                }

                return (
                  <div
                    key={idx}
                    style={{
                      background: 'var(--bg-surface-elevated)',
                      border: '1px solid var(--border-color)',
                      borderRadius: 'var(--radius-md)',
                      padding: 16,
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                    }}
                  >
                    <div>
                      <h3 style={{ fontSize: '1rem', color: 'var(--text-main)', marginBottom: 2 }}>
                        {edu.school}
                      </h3>
                      <div style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                        {edu.degree || 'Trình độ'} • Chuyên ngành: {edu.field_of_study || 'Chưa cập nhật'}
                        {edu.gpa !== undefined && ` (GPA: ${edu.gpa})`}
                      </div>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginRight: 6 }}>
                        {edu.start_year || '—'} — {edu.end_year || 'Hiện tại'}
                      </span>
                      <button
                        className="btn btn-secondary btn-icon-only btn-sm"
                        onClick={() => handleStartEditEdu(idx)}
                        title="Chỉnh sửa học vấn này"
                      >
                        <Edit2 size={14} />
                      </button>
                      <button
                        className="btn btn-secondary btn-icon-only btn-sm"
                        onClick={() => handleDeleteEdu(idx)}
                        title="Xóa học vấn này"
                      >
                        <Trash2 size={14} color="var(--danger)" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
