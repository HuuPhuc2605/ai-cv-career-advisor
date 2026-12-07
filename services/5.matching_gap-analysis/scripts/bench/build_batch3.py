"""Build dev batch 3 ("hard negatives") and its CLAUDE silver labels.

Targets the failure seen in a real run: retrieval citing contact/identity lines for vague or
truncated requirements. CVs carry realistic noise (icon-font glyphs, date of birth, phone,
email, links, an unlabeled address, a referee line); about 40% of requirements have nothing
in the CV. All people, companies and contacts are synthetic (.invalid domains).

Labels were written together with the cases, before any system was run on them, following
docs/benchmark-labeling-guideline.md. They are LLM silver labels, not gold: the same model
wrote the cases, the labels and the matching rules.

python scripts/bench/build_batch3.py
"""
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / 'benchmark' / 'drafts' / 'dev-batch3.cases.json'
LABELS = ROOT / 'benchmark' / 'drafts' / 'annotations' / 'dev-batch3.CLAUDE.jsonl'
CAL, PHONE, MAIL, PIN, USER, GITHUB, LINKEDIN, GLOBE = (chr(c) for c in (
    0xF073, 0xF095, 0xF0E0, 0xF041, 0xF007, 0xF09B, 0xF08C, 0xF0AC))

# (id, family, language, domain, parser name or None, CV lines, JD skills,
#  [(requirement, condition, outcome, [evidence substrings], basis, note)])
SPECS = [
    ('b3-be-vi-01', 'b3-backend-java-noisy', 'vi', 'backend', 'Nguyễn Minh Khoa', [
        'NGUYỄN MINH KHOA',
        f'{CAL} 12/03/2003  {PHONE} 0901 234 567  {MAIL} khoa.nm@example.invalid',
        f'{PIN} Quận Gò Vấp, TP. Hồ Chí Minh',
        'github.com/khoanm · linkedin.com/in/khoanm',
        'MỤC TIÊU NGHỀ NGHIỆP',
        'Trở thành lập trình viên Backend Java trong môi trường chuyên nghiệp.',
        'HỌC VẤN',
        'Đại học Công nghiệp TP.HCM — Kỹ thuật phần mềm (2021 – 2025), GPA 3.2/4',
        'KINH NGHIỆM',
        'Thực tập sinh Backend — Công ty Phần mềm An Phát (06/2024 – 09/2024)',
        '- Xây dựng REST API quản lý đơn hàng bằng Spring Boot và MySQL.',
        '- Viết unit test với JUnit 5 và Mockito.',
        '- Sửa lỗi do nhóm QA báo cáo trên Jira.',
        'KỸ NĂNG',
        'Java, Spring Boot, MySQL, Git, Postman',
        'SỞ THÍCH',
        'Đọc sách, bóng đá, du lịch.',
        'NGƯỜI THAM CHIẾU',
        'ThS. Trần Văn Bình — Giảng viên, 0912 000 111',
    ], ['Spring Boot', 'REST API', 'Docker', 'Kubernetes'], [
        ('Có kinh nghiệm phát triển REST API với Spring Boot', 'single', 'met', ['REST API quản lý đơn hàng'], 'explicit', ''),
        ('software anomalies required', 'other', 'partial', ['Sửa lỗi do nhóm QA'], None,
         'Yêu cầu bị cắt cụt; sửa lỗi do QA báo liên quan tới phát hiện lỗi phần mềm'),
        ('Kinh nghiệm với Docker và Kubernetes', 'and', 'not_evidenced', [], None, ''),
        ('Hiểu biết về hệ thống thanh toán điện tử', 'other', 'not_evidenced', [], None, 'Quản lý đơn hàng không phải thanh toán'),
        ('manage ICT legal compliance', 'other', 'not_evidenced', [], None, ''),
        ('Có khả năng giao tiếp tiếng Anh tốt', 'level', 'not_evidenced', [], None, ''),
    ]),
    ('b3-fe-en-01', 'b3-frontend-react-noisy', 'en', 'frontend', None, [
        'TRAN THI MAI',
        'Frontend Developer',
        f'{MAIL} mai.tran@example.invalid | {PHONE} +84 900 111 222 | Ho Chi Minh City',
        'Portfolio: maitran.example.invalid',
        'SUMMARY',
        'Frontend developer with 1 year of experience building responsive web apps.',
        'EXPERIENCE',
        'Junior Frontend Developer, Lotus Digital (03/2024 – present)',
        '• Built dashboard pages with React, TypeScript and Tailwind CSS.',
        '• Integrated REST APIs using Axios and React Query.',
        '• Improved Lighthouse performance score from 62 to 90 by lazy loading images.',
        'EDUCATION',
        'B.Sc. in Information Technology, Ton Duc Thang University, 2023',
        'SKILLS',
        'React, TypeScript, JavaScript, HTML, CSS, Tailwind CSS, Git, Figma',
        'INTERESTS',
        'Photography, hiking, board games',
    ], ['React', 'TypeScript', 'Vue.js', 'Angular', 'Cypress', 'Playwright', 'HTML'], [
        ('Experience with React and TypeScript', 'and', 'met', ['Built dashboard pages'], 'explicit', ''),
        ('Knowledge of web performance optimization', 'single', 'met', ['Lighthouse performance'], 'implied', ''),
        ('Experience with Vue.js or Angular', 'or', 'not_evidenced', [], None, ''),
        ('Experience writing end-to-end tests with Cypress or Playwright', 'or', 'not_evidenced', [], None, ''),
        ('use markup languages', 'other', 'met', ['React, TypeScript, JavaScript, HTML'], 'implied', 'HTML là ngôn ngữ đánh dấu'),
        ('manage software testing schedules', 'other', 'not_evidenced', [], None, ''),
    ]),
    ('b3-qa-vi-01', 'b3-qa-manual-noisy', 'vi', 'qa', 'Lê Hoàng Nam', [
        'LÊ HOÀNG NAM',
        'Tester / QA Engineer',
        f'{PHONE} 0933 222 444   {MAIL} nam.le@example.invalid   {CAL} 05/07/2002',
        'Địa chỉ: Thủ Đức, TP.HCM',
        'KINH NGHIỆM LÀM VIỆC',
        'Manual Tester — Công ty Giải pháp Số Sao Việt (01/2024 – 12/2024)',
        '- Viết và thực thi test case cho ứng dụng thương mại điện tử trên web và mobile.',
        '- Ghi nhận và theo dõi lỗi trên Jira, phối hợp với lập trình viên để xác nhận bản sửa.',
        '- Kiểm thử API bằng Postman.',
        'CHỨNG CHỈ',
        'ISTQB Foundation Level (2024)',
        'KỸ NĂNG',
        'Test case design, Jira, Postman, SQL cơ bản',
        'HOẠT ĐỘNG',
        'Thành viên CLB Tin học, tổ chức cuộc thi lập trình cấp khoa.',
    ], ['ISTQB', 'Selenium', 'SQL', 'JMeter', 'k6', 'CI/CD'], [
        ('identify software anomalies', 'other', 'met', ['Ghi nhận và theo dõi lỗi'], 'implied', ''),
        ('Có chứng chỉ ISTQB', 'single', 'met', ['ISTQB Foundation'], 'explicit', ''),
        ('Kinh nghiệm kiểm thử tự động với Selenium', 'single', 'not_evidenced', [], None, ''),
        ('Thành thạo SQL', 'level', 'partial', ['SQL cơ bản'], None, 'CV tự nêu mức cơ bản'),
        ('Kinh nghiệm kiểm thử hiệu năng với JMeter hoặc k6', 'or', 'not_evidenced', [], None, ''),
        ('Hiểu biết về CI/CD', 'single', 'not_evidenced', [], None, ''),
    ]),
    ('b3-data-en-01', 'b3-data-analyst-noisy', 'en', 'data', None, [
        'Pham Quoc Huy',
        f'{MAIL} huy.pham@example.invalid {PHONE} 0977 555 666 {LINKEDIN} linkedin.com/in/huypq',
        'Date of birth: 21/11/2001',
        'OBJECTIVE',
        'Seeking a Data Analyst internship to apply SQL and Python skills.',
        'PROJECTS',
        'Sales dashboard (2024): cleaned 50k rows with Pandas and built a Power BI report for monthly revenue.',
        'Customer churn analysis: logistic regression in scikit-learn, accuracy 0.81.',
        'EDUCATION',
        'Final-year student, B.Sc. Data Science, University of Economics HCMC (expected 2025)',
        'SKILLS',
        'SQL, Python, Pandas, Power BI, Excel',
        'LANGUAGES',
        'English – IELTS 6.5',
    ], ['SQL', 'Tableau', 'Power BI', 'Apache Spark'], [
        ('use query languages', 'other', 'met', ['SQL, Python, Pandas'], 'implied', 'SQL là ngôn ngữ truy vấn'),
        ('Experience with Tableau or Power BI', 'or', 'met', ['Power BI report'], 'explicit', ''),
        ("Bachelor's degree in Statistics, Mathematics or related field", 'degree', 'partial', ['Final-year student'], None,
         'Đang học, chưa tốt nghiệp'),
        ('Experience with Apache Spark', 'single', 'not_evidenced', [], None, ''),
        ('Knowledge of data warehousing concepts', 'single', 'not_evidenced', [], None, ''),
        ('perform ICT security testing', 'other', 'not_evidenced', [], None, ''),
    ]),
    ('b3-devops-mixed-01', 'b3-devops-noisy', 'mixed', 'devops', None, [
        'VÕ THANH TÙNG — DevOps Intern',
        f'{PHONE} (+84) 905 333 777 | {MAIL} tung.vo@example.invalid | github.com/tungvo',
        'Học vấn: Kỹ sư Mạng máy tính, ĐH Bách Khoa Đà Nẵng, tốt nghiệp 2024',
        'Experience',
        'DevOps Intern – Cloudy Co. (07/2024 – 12/2024)',
        '- Set up CI/CD pipelines with GitLab CI for 3 microservices.',
        '- Containerized services with Docker; deployed on a single-node k3s cluster.',
        '- Viết script Bash tự động backup cơ sở dữ liệu hằng ngày.',
        'Skills: Linux, Docker, GitLab CI, Bash, Nginx',
        'Sở thích: chơi guitar, chạy bộ',
    ], ['CI/CD', 'Kubernetes', 'Terraform', 'Ansible', 'Prometheus', 'Grafana'], [
        ('Experience with CI/CD pipelines', 'single', 'met', ['Set up CI/CD pipelines'], 'explicit', ''),
        ('Kinh nghiệm vận hành Kubernetes trong môi trường production', 'other', 'partial', ['single-node k3s'], None,
         'k3s một node, không phải production'),
        ('Familiar with Terraform or Ansible', 'or', 'not_evidenced', [], None, ''),
        ('Có kiến thức về giám sát hệ thống với Prometheus và Grafana', 'and', 'not_evidenced', [], None, ''),
        ('Tốt nghiệp ngành CNTT hoặc liên quan', 'degree', 'met', ['Kỹ sư Mạng máy tính'], 'implied', 'Mạng máy tính thuộc khối CNTT'),
        ('administer ICT system', 'other', 'partial', ['single-node k3s', 'script Bash tự động backup'], None,
         'Yêu cầu mơ hồ; có việc vận hành nhỏ'),
    ]),
    ('b3-mobile-vi-01', 'b3-mobile-flutter-noisy', 'vi', 'mobile', 'Đặng Ngọc Ánh', [
        'Đặng Ngọc Ánh',
        f'{PHONE} 0868 444 999',
        f'{MAIL} anh.dang@example.invalid',
        f'{CAL} Ngày sinh: 14/02/2003',
        'DỰ ÁN',
        'Ứng dụng đặt lịch khám (Flutter, Firebase) — đồ án tốt nghiệp, 4 thành viên, phụ trách màn hình đặt lịch và thông báo đẩy.',
        'Ứng dụng ghi chú offline dùng Flutter và SQLite (dự án cá nhân).',
        'KỸ NĂNG',
        'Flutter, Dart, Firebase, SQLite, Git',
        'Chưa có kinh nghiệm với Swift hoặc Kotlin.',
        'HỌC VẤN',
        'Sinh viên năm cuối ngành Công nghệ thông tin, ĐH Sư phạm Kỹ thuật TP.HCM',
    ], ['Flutter', 'Swift', 'Kotlin', 'App Store', 'Google Play'], [
        ('Kinh nghiệm phát triển ứng dụng với Flutter', 'single', 'met', ['Ứng dụng đặt lịch khám', 'Ứng dụng ghi chú offline'], 'explicit', ''),
        ('Biết Swift hoặc Kotlin', 'or', 'not_evidenced', [], None, 'CV phủ định'),
        ('Có kinh nghiệm làm việc nhóm', 'soft', 'met', ['4 thành viên'], 'implied', ''),
        ('Kinh nghiệm phát hành ứng dụng lên App Store hoặc Google Play', 'or', 'not_evidenced', [], None, ''),
        ('develop mobile applications', 'other', 'met', ['Ứng dụng đặt lịch khám', 'Ứng dụng ghi chú offline'], 'implied', ''),
        ('Hiểu biết về bảo mật ứng dụng di động', 'other', 'not_evidenced', [], None, ''),
    ]),
    ('b3-sec-en-01', 'b3-security-noisy', 'en', 'security', 'Bui Duc Long', [
        'BUI DUC LONG',
        'Cybersecurity student | long.bui@example.invalid | 0388 123 456',
        'EDUCATION',
        'B.Eng. Information Security, Posts and Telecommunications Institute of Technology, 2024',
        'PROJECTS',
        'Home lab: configured pfSense firewall and Suricata IDS, wrote detection rules for port scans.',
        'CTF player: top 20 at a national student CTF (web exploitation, forensics).',
        'CERTIFICATIONS',
        'CompTIA Security+ (2024)',
        'SKILLS',
        'Linux, Wireshark, Burp Suite, Python, Nmap',
    ], ['SIEM', 'Splunk', 'QRadar', 'Security+', 'CEH', 'AWS'], [
        ('perform ICT security testing', 'other', 'met', ['CTF player', 'Burp Suite'], 'implied', 'Khai thác web trong CTF, dùng Burp Suite'),
        ('Experience with SIEM tools such as Splunk or QRadar', 'or', 'partial', ['Suricata IDS'], None, 'IDS liên quan, không phải SIEM'),
        ('Security+ or CEH certification', 'or', 'met', ['CompTIA Security+'], 'explicit', ''),
        ('Knowledge of cloud security on AWS', 'single', 'not_evidenced', [], None, ''),
        ('software anomalies required', 'other', 'not_evidenced', [], None, 'Yêu cầu cắt cụt, CV không có nội dung sửa lỗi phần mềm'),
        ('Strong communication skills', 'soft', 'not_evidenced', [], None, ''),
    ]),
    ('b3-be-en-02', 'b3-backend-node-noisy', 'en', 'backend', None, [
        'Hoang Gia Bao',
        'Backend Developer (Node.js)',
        f'{PHONE} 0399 888 000 {MAIL} bao.hoang@example.invalid {GLOBE} baohoang.dev',
        'WORK EXPERIENCE',
        'Backend Developer, FastShip Logistics (09/2023 – 10/2025)',
        '• Designed REST and GraphQL APIs with Node.js (NestJS) and PostgreSQL.',
        '• Introduced Redis caching, cutting p95 latency from 800 ms to 180 ms.',
        '• Mentored 2 interns on code review practices.',
        '2 years of experience with Node.js.',
        'SKILLS',
        'Node.js, NestJS, TypeScript, PostgreSQL, Redis, Docker, AWS EC2',
        'REFERENCES',
        'Available upon request.',
    ], ['Node.js', 'GraphQL', 'Kafka', 'RabbitMQ', 'Go', 'Rust'], [
        ('At least 3 years of experience with Node.js', 'years', 'partial', ['2 years of experience'], None, '2 năm < 3 năm'),
        ('Experience with GraphQL', 'single', 'met', ['GraphQL APIs'], 'explicit', ''),
        ('Experience with message queues such as Kafka or RabbitMQ', 'or', 'not_evidenced', [], None, ''),
        ('Experience with caching strategies', 'single', 'met', ['Redis caching'], 'implied', ''),
        ('Experience with Go or Rust', 'or', 'not_evidenced', [], None, ''),
        ("Bachelor's degree in Computer Science", 'degree', 'not_evidenced', [], None, 'CV không có học vấn'),
    ]),
    ('b3-ba-vi-01', 'b3-business-analyst-noisy', 'vi', 'ba', 'Trịnh Thu Hà', [
        'Trịnh Thu Hà',
        'Business Analyst thực tập',
        f'{MAIL} ha.trinh@example.invalid  {PHONE} 0707 121 212',
        'KINH NGHIỆM',
        'Thực tập sinh BA — Ngân hàng số Mây Xanh (02/2025 – 06/2025)',
        '- Phỏng vấn người dùng, viết tài liệu đặc tả yêu cầu (BRD) cho tính năng mở tài khoản online.',
        '- Vẽ sơ đồ quy trình bằng BPMN trên draw.io.',
        '- Trình bày demo cho ban quản lý sản phẩm mỗi 2 tuần.',
        'KỸ NĂNG: SQL cơ bản, Excel, draw.io, Jira',
        'HỌC VẤN: Cử nhân Hệ thống thông tin quản lý, ĐH Kinh tế - Luật, 2025',
        'Sở thích: viết blog, cầu lông',
    ], ['SQL', 'Power BI', 'CBAP', 'PMI-PBA', 'BRD'], [
        ('Có kinh nghiệm viết tài liệu đặc tả yêu cầu', 'single', 'met', ['viết tài liệu đặc tả yêu cầu'], 'explicit', ''),
        ('Kỹ năng thuyết trình', 'soft', 'met', ['Trình bày demo'], 'implied', ''),
        ('Thành thạo SQL', 'level', 'partial', ['SQL cơ bản'], None, 'CV tự nêu mức cơ bản'),
        ('Có kinh nghiệm với Power BI', 'single', 'not_evidenced', [], None, ''),
        ('Hiểu biết nghiệp vụ ngân hàng', 'other', 'partial', ['Ngân hàng số Mây Xanh', 'mở tài khoản online'], None,
         'Có làm dự án ngân hàng nhưng chưa chứng minh hiểu nghiệp vụ'),
        ('Có chứng chỉ CBAP hoặc PMI-PBA', 'or', 'not_evidenced', [], None, ''),
    ]),
    ('b3-ml-en-01', 'b3-ml-nlp-noisy', 'en', 'ml', 'Nguyen Van An', [
        'NGUYEN VAN AN',
        'AI Engineer Intern',
        'an.nguyen@example.invalid',
        '+84 912 345 678',
        'github.com/annguyen-ai',
        'SUMMARY',
        'Final-year Computer Science student focused on NLP.',
        'PROJECTS',
        'Vietnamese sentiment classifier: fine-tuned PhoBERT with Hugging Face Transformers, F1 0.89.',
        'RAG chatbot prototype using LangChain and FAISS over university regulations.',
        'SKILLS',
        'Python, PyTorch, Hugging Face, LangChain, FAISS, SQL',
    ], ['Transformers', 'OpenCV', 'YOLO', 'MLflow', 'Kubeflow'], [
        ('Experience fine-tuning transformer models', 'single', 'met', ['fine-tuned PhoBERT'], 'explicit', ''),
        ('Experience deploying ML models to production', 'other', 'partial', ['RAG chatbot prototype'], None, 'Chỉ là prototype'),
        ('Experience with computer vision (OpenCV, YOLO)', 'or', 'not_evidenced', [], None, ''),
        ('utilise machine learning', 'other', 'met', ['fine-tuned PhoBERT'], 'implied', ''),
        ("Master's degree in AI or related field", 'degree', 'partial', ['Final-year Computer Science student'], None,
         'Bậc thấp hơn và chưa tốt nghiệp'),
        ('Experience with MLOps tools such as MLflow or Kubeflow', 'or', 'not_evidenced', [], None, ''),
    ]),
    ('b3-fullstack-vi-01', 'b3-fullstack-next-noisy', 'vi', 'fullstack', 'Phan Quang Minh', [
        'PHAN QUANG MINH',
        f'{USER} Full-stack Developer',
        f'{PHONE} 0345 678 901 | {MAIL} minh.phan@example.invalid | {PIN} Hà Nội',
        f'{GITHUB} github.com/pqminh | {LINKEDIN} linkedin.com/in/pqminh',
        'KINH NGHIỆM',
        'Lập trình viên Full-stack — Công ty TNHH Bếp Việt (2024 – nay)',
        '- Phát triển trang quản trị bằng Next.js và NestJS, cơ sở dữ liệu MongoDB.',
        '- Tích hợp cổng thanh toán VNPay và MoMo.',
        '- Triển khai ứng dụng lên Vercel và Render.',
        'KỸ NĂNG',
        'TypeScript, Next.js, NestJS, MongoDB, Tailwind CSS',
        'NGƯỜI THAM CHIẾU',
        'Anh Lê Văn Cường — Trưởng nhóm kỹ thuật — cuong.le@example.invalid',
    ], ['Next.js', 'PostgreSQL', 'MySQL', 'AWS'], [
        ('Kinh nghiệm với Next.js', 'single', 'met', ['trang quản trị bằng Next.js'], 'explicit', ''),
        ('Hiểu biết về hệ thống thanh toán điện tử', 'other', 'met', ['cổng thanh toán VNPay'], 'implied', ''),
        ('Kinh nghiệm với PostgreSQL hoặc MySQL', 'or', 'not_evidenced', [], None, ''),
        ('Có kinh nghiệm triển khai ứng dụng lên AWS', 'single', 'partial', ['Vercel và Render'], None, 'Triển khai nhưng không phải AWS'),
        ('software anomalies required', 'other', 'not_evidenced', [], None, ''),
        ('Có tinh thần trách nhiệm cao', 'soft', 'not_evidenced', [], None, 'Không có hành vi cụ thể'),
    ]),
    ('b3-embedded-en-01', 'b3-embedded-stm32-noisy', 'en', 'embedded', None, [
        'Do Minh Triet',
        'Embedded Software Engineer',
        'Tel: 0909 765 432 | Email: triet.do@example.invalid',
        'Address: Binh Thanh District, Ho Chi Minh City',
        'EXPERIENCE',
        'Firmware Intern, Sao Kim Electronics (06/2024 – 12/2024)',
        '- Wrote C drivers for I2C sensors on STM32 microcontrollers.',
        '- Used FreeRTOS tasks and queues for sensor data acquisition.',
        'EDUCATION',
        'B.Eng. Electronics and Telecommunications, HCMUT, 2025',
        'SKILLS',
        'C, C++, STM32, FreeRTOS, I2C, SPI, oscilloscope',
    ], ['C', 'C++', 'RTOS', 'Embedded Linux', 'Yocto', 'CAN', 'UART', 'Altium'], [
        ('Proficient in C/C++ for embedded systems', 'level', 'partial', ['Wrote C drivers', 'C, C++, STM32'], None, 'Không nêu mức'),
        ('Experience with RTOS', 'single', 'met', ['FreeRTOS tasks'], 'explicit', ''),
        ('Experience with Embedded Linux and Yocto', 'and', 'not_evidenced', [], None, ''),
        ('Knowledge of communication protocols such as CAN or UART', 'or', 'partial', ['C, C++, STM32, FreeRTOS, I2C'], None,
         'Có I2C/SPI, không có CAN/UART'),
        ('Degree in Electronics, Computer Engineering or related field', 'degree', 'met', ['B.Eng. Electronics'], 'explicit', ''),
        ('PCB design experience with Altium', 'single', 'not_evidenced', [], None, ''),
    ]),
]


def line_id(lines: list[str], fragment: str) -> str:
    hits = [n for n, line in enumerate(lines, 1) if fragment in line]
    if len(hits) != 1:
        raise ValueError(f'Evidence fragment must match exactly one line: {fragment!r} -> {hits}')
    return f'cv#L{hits[0]}'


def build():
    cases, labels = [], []
    stamp = datetime(2026, 12, 7, tzinfo=timezone.utc).isoformat()
    for case_id, family, language, domain, name, lines, skills, requirements in SPECS:
        cv = {'documentType': 'cv', 'skills': [], 'sourceSegments': [{'sourceId': 'cv', 'text': '\n'.join(lines)}]}
        if name:
            cv['name'] = name  # as the Parser would extract it from the header
        jd_text = '\n'.join(r[0] for r in requirements)
        cases.append({
            'id': case_id, 'family': family, 'language': language, 'domain': domain, 'origin': 'synthetic-llm',
            'conditions': [r[1] for r in requirements], 'cv': cv,
            'jd': {'documentType': 'jd', 'skills': skills, 'sourceSegments': [{'sourceId': 'jd', 'text': jd_text}],
                   'requirements': [{'description': r[0], 'evidence': [{'sourceId': 'jd', 'quote': r[0]}]}
                                    for r in requirements]},
        })
        for index, (description, _, outcome, fragments, basis, note) in enumerate(requirements):
            evidence = [line_id(lines, f) for f in fragments]
            if (outcome == 'not_evidenced') != (not evidence) or (outcome == 'met') != (basis is not None):
                raise ValueError(f'Label shape invalid: {case_id}:{index}')
            labels.append({'item': f'{case_id}:{index}', 'annotator': 'CLAUDE', 'requirement': description,
                           'outcome': outcome, 'evidence': evidence, 'basis': basis, 'note': note, 'labeledAt': stamp})
    CASES.write_text(json.dumps({'version': 'cvjd-bench-dev-batch3-v0.1', 'split': 'dev', 'cases': cases},
                                ensure_ascii=False, indent=1), encoding='utf-8')
    LABELS.parent.mkdir(parents=True, exist_ok=True)
    LABELS.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in labels), encoding='utf-8')
    return cases, labels


if __name__ == '__main__':
    cases, labels = build()
    from collections import Counter
    print(len(cases), 'CV,', len(labels), 'items', dict(Counter(r['outcome'] for r in labels)))
