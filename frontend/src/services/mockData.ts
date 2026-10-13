import { CV, CandidateProfile, Job, SavedJob, User } from '../types';

export const initialUser: User = {
  id: 'usr_88921a4f',
  email: 'hai.tran@example.com',
  full_name: 'Trần Hải',
  is_active: true,
  created_at: '2026-10-01T08:00:00Z',
};

export const initialProfile: CandidateProfile = {
  id: 'prof_99a82b1c',
  user_id: 'usr_88921a4f',
  summary: 'Lập trình viên Backend với 2.5 năm kinh nghiệm thực chiến phát triển các hệ thống microservices chịu tải cao bằng Python, FastAPI, Docker và PostgreSQL. Đam mê thiết kế hệ thống phân tán, xử lý bất đồng bộ và tối ưu hiệu năng cơ sở dữ liệu.',
  target_roles: ['Backend Developer', 'Python Engineer', 'Cloud / DevOps Junior'],
  skills: [
    { name: 'Python', level: 'ADVANCED', years: 3 },
    { name: 'FastAPI', level: 'ADVANCED', years: 2 },
    { name: 'PostgreSQL', level: 'INTERMEDIATE', years: 2 },
    { name: 'Docker', level: 'INTERMEDIATE', years: 2 },
    { name: 'Redis', level: 'INTERMEDIATE', years: 1 },
    { name: 'LangChain / AI Agents', level: 'BASIC', years: 1 },
    { name: 'Git & CI/CD', level: 'INTERMEDIATE', years: 3 },
  ],
  educations: [
    {
      school: 'Đại học Bách Khoa Hà Nội',
      degree: 'Kỹ sư Công nghệ Thông tin',
      field_of_study: 'Khoa học Máy tính',
      start_year: 2020,
      end_year: 2024,
      gpa: 3.52,
    },
  ],
  experiences: [
    {
      company: 'Công ty Cổ phần Công nghệ VNG',
      position: 'Junior Backend Software Engineer',
      start_date: '2023-03',
      end_date: '2024-09',
      description: 'Phát triển các RESTful APIs phục vụ hơn 200,000 người dùng hàng ngày. Tối ưu hóa các truy vấn SQL chậm, tích hợp Redis caching giảm thời gian phản hồi API từ 450ms xuống 85ms.',
    },
    {
      company: 'FPT Software',
      position: 'Backend Developer Intern',
      start_date: '2022-07',
      end_date: '2023-01',
      description: 'Xây dựng module xác thực phân quyền JWT, viết tài liệu Swagger OpenAPI và viết Unit Tests với Pytest đạt 85% coverage.',
    },
  ],
  projects: [
    {
      name: 'High-Concurrency E-Commerce Checkout',
      role: 'Backend Lead',
      technologies: ['FastAPI', 'RabbitMQ', 'PostgreSQL', 'Docker'],
      description: 'Hệ thống xử lý giao dịch mua sắm chống duplicate payment và race condition dưới tải 500 requests/giây.',
    },
  ],
  certifications: [
    { name: 'AWS Certified Solutions Architect Associate', year: 2024, issuer: 'Amazon Web Services' },
  ],
  languages: [
    { language: 'Tiếng Việt', proficiency: 'Bản ngữ' },
    { language: 'Tiếng Anh', proficiency: 'TOEIC 850 (Giao tiếp tốt)' },
  ],
  updated_at: '2026-10-12T10:30:00Z',
};

export const initialCVs: CV[] = [
  {
    id: 'cv_001_backend',
    user_id: 'usr_88921a4f',
    file_name: 'TranHai_CV_Backend_Python_2026.pdf',
    file_path: '/storage/cvs/TranHai_CV_Backend_Python_2026.pdf',
    file_type: 'pdf',
    file_size: 1845200,
    status: 'COMPLETED',
    created_at: '2026-10-10T09:15:00Z',
    updated_at: '2026-10-10T09:16:30Z',
  },
  {
    id: 'cv_002_devops',
    user_id: 'usr_88921a4f',
    file_name: 'TranHai_CV_DevOps_Cloud.docx',
    file_path: '/storage/cvs/TranHai_CV_DevOps_Cloud.docx',
    file_type: 'docx',
    file_size: 2140000,
    status: 'COMPLETED',
    created_at: '2026-10-05T14:20:00Z',
    updated_at: '2026-10-05T14:21:10Z',
  },
  {
    id: 'cv_003_draft',
    user_id: 'usr_88921a4f',
    file_name: 'TranHai_CV_AI_Engineer_Draft.pdf',
    file_path: '/storage/cvs/TranHai_CV_AI_Engineer_Draft.pdf',
    file_type: 'pdf',
    file_size: 1420500,
    status: 'COMPLETED',
    created_at: '2026-10-02T11:00:00Z',
    updated_at: '2026-10-02T11:01:00Z',
  },
];

export const initialJobs: Job[] = [
  {
    id: 'job_vnpt_01',
    title: 'Senior Python / FastAPI Developer',
    company: 'VNPT Technology',
    location: 'Hà Nội (Cầu Giấy)',
    job_type: 'FULL_TIME',
    workplace_type: 'HYBRID',
    experience_level: 'MID',
    min_salary: 25000000,
    max_salary: 42000000,
    salary_currency: 'VND',
    required_skills: ['Python', 'FastAPI', 'PostgreSQL', 'Docker'],
    preferred_skills: ['Kubernetes', 'Redis', 'Microservices'],
    description: `VNPT Technology tìm kiếm Senior Python / FastAPI Developer tham gia dự án chuyển đổi số viễn thông quốc gia.
- Thiết kế và phát triển các dịch vụ backend hiệu năng cao.
- Xây dựng giải pháp lưu trữ và truy vấn phân tán cho hàng triệu lượt tương tác mỗi ngày.
- Tối ưu hóa CI/CD pipelines và quản trị container trên Docker/K8s.
Quyền lợi:
- Lương tháng 13 + thưởng hiệu quả kinh doanh 2-4 tháng lương.
- Gói bảo hiểm sức khỏe PVI cao cấp dành riêng cho CBNV.`,
    is_active: true,
    posted_at: '2026-10-11T03:00:00Z',
    is_saved: true,
  },
  {
    id: 'job_momo_02',
    title: 'Backend Engineer (Python / Go)',
    company: 'MoMo (M_Service)',
    location: 'TP. Hồ Chí Minh / Hà Nội',
    job_type: 'FULL_TIME',
    workplace_type: 'REMOTE',
    experience_level: 'JUNIOR',
    min_salary: 20000000,
    max_salary: 32000000,
    salary_currency: 'VND',
    required_skills: ['Python', 'Docker', 'PostgreSQL', 'REST API'],
    preferred_skills: ['Kafka', 'Go', 'Redis', 'High-throughput'],
    description: `MoMo - Siêu ứng dụng thanh toán hàng đầu Việt Nam tuyển dụng Backend Engineer cho phân hệ thanh toán tức thời.
- Phát triển API giao dịch tài chính với độ trễ thấp (<50ms).
- Làm việc trực tiếp với Kafka message broker và phân tán tải.
- Tham gia trực tiếp quy trình kiểm thử tự động và release hàng tuần.
Quyền lợi:
- Làm việc Remote linh hoạt 100%, cấp Macbook Pro M3.
- Trợ cấp ăn trưa và gói bảo hiểm quốc tế Liberty.`,
    is_active: true,
    posted_at: '2026-10-12T05:30:00Z',
    is_saved: false,
  },
  {
    id: 'job_fpt_03',
    title: 'Cloud & DevOps Junior Engineer',
    company: 'FPT Smart Cloud',
    location: 'Hà Nội',
    job_type: 'FULL_TIME',
    workplace_type: 'ONSITE',
    experience_level: 'JUNIOR',
    min_salary: 16000000,
    max_salary: 24000000,
    salary_currency: 'VND',
    required_skills: ['Docker', 'Linux', 'Git', 'Python'],
    preferred_skills: ['AWS', 'Kubernetes', 'Terraform', 'Prometheus'],
    description: `FPT Smart Cloud đang mở rộng đội ngũ vận hành hạ tầng đám mây AI Cloud.
- Tự động hóa hạ tầng và giám sát uptime các cụm máy chủ.
- Viết automation scripts bằng Python / Bash shell.
- Phối hợp cùng các đội ngũ AI & Data để triển khai model serving.`,
    is_active: true,
    posted_at: '2026-10-09T08:00:00Z',
    is_saved: true,
  },
  {
    id: 'job_vng_04',
    title: 'AI Platform Backend Developer',
    company: 'VNG Corporation (Zalo AI)',
    location: 'TP. Hồ Chí Minh (Quận 7)',
    job_type: 'FULL_TIME',
    workplace_type: 'HYBRID',
    experience_level: 'MID',
    min_salary: 30000000,
    max_salary: 50000000,
    salary_currency: 'VND',
    required_skills: ['Python', 'FastAPI', 'Docker', 'LangChain / AI Agents'],
    preferred_skills: ['Vector DB', 'LLM Fine-tuning', 'Triton Server'],
    description: `Đội ngũ Zalo AI tìm kiếm lập trình viên Backend tích hợp các mô hình ngôn ngữ lớn (LLM) và hệ thống tác tử Agent vào sản phẩm thực tế.
- Tối ưu hóa pipeline streaming token và WebSocket.
- Tích hợp vector search (Qdrant/Milvus) phục vụ bài toán RAG.`,
    is_active: true,
    posted_at: '2026-10-10T12:00:00Z',
    is_saved: false,
  },
  {
    id: 'job_viettel_05',
    title: 'Python Software Engineer (Data Platform)',
    company: 'Viettel Telecom',
    location: 'Hà Nội',
    job_type: 'FULL_TIME',
    workplace_type: 'ONSITE',
    experience_level: 'FRESHER',
    min_salary: 15000000,
    max_salary: 22000000,
    salary_currency: 'VND',
    required_skills: ['Python', 'PostgreSQL', 'SQL', 'Git'],
    preferred_skills: ['FastAPI', 'Pandas', 'Airflow'],
    description: `Cơ hội tuyệt vời cho các bạn Fresher/Junior yêu thích Python và kỹ thuật xử lý dữ liệu quy mô lớn.
- Tham gia xây dựng các pipeline xử lý dữ liệu cước viễn thông.
- Được đào tạo bởi các chuyên gia công nghệ kỳ cựu.`,
    is_active: true,
    posted_at: '2026-10-08T09:00:00Z',
    is_saved: false,
  },
];

export const initialSavedJobs: SavedJob[] = [
  {
    id: 'saved_01',
    user_id: 'usr_88921a4f',
    job_id: 'job_vnpt_01',
    note: 'Đã chuẩn bị CV bản tiếng Anh, dự kiến nộp vào thứ Tư tuần này. Cần ôn lại kiến thức Kubernetes.',
    created_at: '2026-10-11T10:00:00Z',
    job: initialJobs[0],
  },
  {
    id: 'saved_02',
    user_id: 'usr_88921a4f',
    job_id: 'job_fpt_03',
    note: 'Cơ hội tốt để phát triển chuyên sâu về Cloud DevOps và chứng chỉ AWS.',
    created_at: '2026-10-10T14:30:00Z',
    job: initialJobs[2],
  },
];
