import { useEffect, useRef } from 'react';
import { animate, stagger } from 'animejs';
import {
  ArrowRight,
  BadgeCheck,
  FileCheck2,
  FileOutput,
  Lightbulb,
  ShieldCheck,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import type { AccountUser } from '../../shared/api/client';

type DashboardHomeProps = {
  user: AccountUser;
  onUpload: () => void;
  onBuilder: () => void;
  onGithub: () => void;
};

const steps = [
  { number: '01', title: 'Đưa CV vào', detail: 'Tải lên hồ sơ hiện tại', icon: UploadCloud },
  { number: '02', title: 'Hiểu rõ điểm mạnh', detail: 'Đọc dữ liệu và bằng chứng', icon: FileCheck2 },
  { number: '03', title: 'Tạo bản CV mới', detail: 'Duyệt nội dung rồi xuất PDF', icon: FileOutput },
];

export function DashboardHome({ user, onUpload, onBuilder, onGithub }: DashboardHomeProps) {
  const root = useRef<HTMLDivElement>(null);
  const uploadRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!root.current) return;
    const animation = animate(root.current.querySelectorAll('[data-reveal]'), {
      translateY: [18, 0],
      opacity: [0, 1],
      delay: stagger(75),
      duration: 720,
      easing: 'cubicBezier(.22, 1, .36, 1)',
    });
    return () => { animation.pause(); };
  }, []);

  function jumpToUpload() {
    uploadRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    onUpload();
  }

  return (
    <div className="dashboard-home" ref={root}>
      <section className="dashboard-hero" data-reveal>
        <div className="dashboard-hero-copy">
          <span className="dashboard-kicker"><Sparkles size={14} /> WORKSPACE CỦA BẠN</span>
          <p className="dashboard-greeting">Xin chào, {user.fullName || 'bạn'} <span aria-hidden="true">✦</span></p>
          <h1>Biến kinh nghiệm<br /><em>thành cơ hội.</em></h1>
          <p className="dashboard-lead">Một không gian rõ ràng để đọc lại CV, nhìn thấy bằng chứng thật và tạo bản hồ sơ phù hợp với hướng đi tiếp theo.</p>
          <div className="dashboard-actions">
            <button className="button dashboard-primary" onClick={jumpToUpload}><UploadCloud size={17} /> Bắt đầu với CV <ArrowRight size={16} /></button>
            <button className="button secondary" onClick={onBuilder}><FileOutput size={17} /> Tạo CV từ GitHub</button>
          </div>
          <div className="dashboard-trust"><ShieldCheck size={16} /> CV gốc luôn được giữ nguyên · Bạn duyệt trước mọi thay đổi</div>
        </div>
        <div className="dashboard-hero-art" aria-hidden="true">
          <div className="orbit orbit-one" />
          <div className="orbit orbit-two" />
          <div className="document-stack">
            <div className="document-top"><span className="document-avatar">P</span><div><i /><i /><i /></div></div>
            <div className="document-line wide" /><div className="document-line" /><div className="document-line short" />
            <div className="document-grid"><span /><span /><span /><span /></div>
            <div className="document-caption">YOUR STORY<br /><strong>HAS VALUE</strong></div>
          </div>
          <div className="hero-float hero-float-check"><BadgeCheck size={18} /><span>Điểm mạnh<br /><strong>đã rõ hơn</strong></span></div>
          <div className="hero-float hero-float-spark"><Sparkles size={18} /></div>
        </div>
      </section>

      <section className="dashboard-rail" aria-label="Hành trình tạo CV" data-reveal>
        {steps.map(({ number, title, detail, icon: Icon }, index) => (
          <div className="dashboard-step" key={number}>
            <span className={`dashboard-step-number ${index === 0 ? 'is-active' : ''}`}>{number}</span>
            <div><strong>{title}</strong><small>{detail}</small></div>
            {index < steps.length - 1 && <ArrowRight className="dashboard-step-arrow" size={18} aria-hidden="true" />}
            <Icon className="dashboard-step-icon" size={17} aria-hidden="true" />
          </div>
        ))}
      </section>

      <section className="dashboard-lower-grid" data-reveal>
        <div className="dashboard-upload-teaser" ref={uploadRef}>
          <div className="dashboard-section-heading"><div><span className="dashboard-kicker">BƯỚC ĐẦU TIÊN</span><h2>Để CV kể đúng câu chuyện của bạn</h2></div><span className="dashboard-status"><span /> Sẵn sàng</span></div>
          <p>Tải CV lên để hệ thống trích xuất nội dung. Bạn sẽ xem và xác nhận thông tin trước khi bắt đầu đối chiếu.</p>
          <button className="button dashboard-primary" onClick={onUpload}><UploadCloud size={17} /> Tải CV lên <ArrowRight size={16} /></button>
        </div>
        <aside className="dashboard-side-card">
          <div className="side-card-icon"><Lightbulb size={18} /></div>
          <div><h3>Một gợi ý nhỏ</h3><p>CV tốt không cần nói nhiều hơn. Chỉ cần nói đúng điều bạn đã làm, bằng chứng và cách bạn tạo ra giá trị.</p></div>
        </aside>
      </section>

      <section className="dashboard-feature-strip" data-reveal>
        <div><span className="feature-index">01</span><strong>Phân tích có dẫn chứng</strong><p>Nhìn thấy nguồn thông tin trước khi quyết định.</p></div>
        <div><span className="feature-index">02</span><strong>GitHub thành câu chuyện</strong><p>Kết nối repo với CV bằng dữ liệu bạn duyệt.</p><button className="link-button" onClick={onGithub}>Khám phá GitHub <ArrowRight size={14} /></button></div>
        <div><span className="feature-index">03</span><strong>Xuất bản có kiểm soát</strong><p>Chỉ bản đã duyệt mới trở thành PDF cuối.</p></div>
      </section>
    </div>
  );
}
