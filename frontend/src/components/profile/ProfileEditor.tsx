import React, { useState } from 'react';
import { useApp } from '../../context/AppContext';
import {
  Save,
  Plus,
  Trash2,
  CheckCircle2,
  UserCheck,
  Briefcase,
  GraduationCap,
  Code,
  Award,
  Globe,
  Sparkles,
} from 'lucide-react';
import { SkillItem, ExperienceItem, EducationItem, ProjectItem } from '../../types';

export const ProfileEditor: React.FC = () => {
  const { profile, updateProfile, openAIDrawerWithPrompt } = useApp();

  const [summary, setSummary] = useState(profile?.summary || '');
  const [targetRoles, setTargetRoles] = useState<string[]>(profile?.target_roles || []);
  const [newRole, setNewRole] = useState('');

  const [skills, setSkills] = useState<SkillItem[]>(profile?.skills || []);
  const [newSkillName, setNewSkillName] = useState('');
  const [newSkillLevel, setNewSkillLevel] = useState<'BASIC' | 'INTERMEDIATE' | 'ADVANCED'>('INTERMEDIATE');

  const [experiences, setExperiences] = useState<ExperienceItem[]>(profile?.experiences || []);
  const [educations, setEducations] = useState<EducationItem[]>(profile?.educations || []);
  const [projects, setProjects] = useState<ProjectItem[]>(profile?.projects || []);

  const [isSaving, setIsSaving] = useState(false);

  // Sync if profile changes from outside (e.g. CV extraction)
  React.useEffect(() => {
    if (profile) {
      setSummary(profile.summary);
      setTargetRoles(profile.target_roles);
      setSkills(profile.skills);
      setExperiences(profile.experiences);
      setEducations(profile.educations);
      setProjects(profile.projects);
    }
  }, [profile]);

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

  const handleSave = async () => {
    setIsSaving(true);
    await updateProfile({
      summary,
      target_roles: targetRoles,
      skills,
      experiences,
      educations,
      projects,
    });
    setIsSaving(false);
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

        {/* Section 4: Work Experience */}
        <div className="card">
          <h2 style={{ fontSize: '1.1rem', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Briefcase size={18} color="var(--warning)" />
            <span>4. Kinh nghiệm làm việc (Work Experiences)</span>
          </h2>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            {experiences.map((exp, idx) => (
              <div
                key={idx}
                style={{
                  background: 'var(--bg-surface-elevated)',
                  border: '1px solid var(--border-color)',
                  borderRadius: 'var(--radius-md)',
                  padding: 18,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                  <div>
                    <h3 style={{ fontSize: '1rem', color: 'var(--text-main)' }}>{exp.position}</h3>
                    <div style={{ fontSize: '0.85rem', color: 'var(--primary)', fontWeight: 600 }}>{exp.company}</div>
                  </div>
                  <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                    {exp.start_date} — {exp.end_date || 'Hiện tại'}
                  </span>
                </div>
                <p style={{ fontSize: '0.86rem', color: 'var(--text-muted)', lineHeight: 1.5 }}>
                  {exp.description}
                </p>
              </div>
            ))}
          </div>
        </div>

        {/* Section 5: Educations */}
        <div className="card">
          <h2 style={{ fontSize: '1.1rem', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
            <GraduationCap size={18} color="var(--info)" />
            <span>5. Học vấn (Educations)</span>
          </h2>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            {educations.map((edu, idx) => (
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
                  <h3 style={{ fontSize: '0.98rem', color: 'var(--text-main)', marginBottom: 2 }}>{edu.school}</h3>
                  <div style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                    {edu.degree} • Chuyên ngành: {edu.field_of_study} (GPA: {edu.gpa})
                  </div>
                </div>
                <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                  {edu.start_year} — {edu.end_year || 'Hiện tại'}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
