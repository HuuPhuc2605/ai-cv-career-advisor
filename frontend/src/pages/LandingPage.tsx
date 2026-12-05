import {
  ArrowRight,
  ArrowUpRight,
  FileText,
  Sparkles,
  ScanLine,
  ChartNoAxesCombined,
  LayoutTemplate,
  Check,
  ShieldCheck,
} from 'lucide-react';
import { Brand } from '../shared/ui/Brand';
import { ThemeToggle } from '../shared/ui/ThemeToggle';
export function LandingPage({
  onStart,
  onDemo,
}: {
  onStart: () => void;
  onDemo: () => void;
}) {
  return (
    <>
      <header className="landing-header container">
        <ThemeToggle inline />
        <a href="#" aria-label="CVision AI trang chủ">
          <Brand />
        </a>
        <nav aria-label="Điều hướng landing">
          <a href="#features">Tính năng</a>
          <a href="#journey">Cách hoạt động</a>
          <button className="link-button" onClick={onStart}>
            Đăng nhập
          </button>
        </nav>
        <button className="button" onClick={onStart}>
          Bắt đầu miễn phí <ArrowUpRight size={16} />
        </button>
      </header>
      <main id="main">
        <section className="landing-hero container">
          <div>
            <span className="eyebrow">
              <span className="live-dot" />
              TRỢ LÝ AI CHO BƯỚC TIẾN SỰ NGHIỆP
            </span>
            <h1>
              Tiềm năng của bạn.
              <br />
              Một CV <em>xứng tầm.</em>
            </h1>
            <p>
              Biến kinh nghiệm thành câu chuyện thuyết phục. Phân tích CV, đối
              chiếu JD và hoàn thiện từng dòng — cùng trợ lý AI.
            </p>
            <div className="row hero-cta">
              <button className="button" onClick={onStart}>
                Tối ưu CV ngay <ArrowUpRight size={18} />
              </button>
              <button className="button plain" onClick={onDemo}>
                Khám phá bản demo <ArrowRight size={17} />
              </button>
            </div>
            <div className="hero-checks">
              <span>
                <Check size={14} /> Hỗ trợ tiếng Việt & Anh
              </span>
              <span>
                <Check size={14} /> Bạn duyệt mọi chỉnh sửa
              </span>
            </div>
            <p className="landing-scope-note">Tài khoản thật hỗ trợ tải CV và xem dữ liệu trích xuất. Khám phá đối chiếu JD, chấm điểm và chỉnh sửa trong bản demo dùng dữ liệu mẫu.</p>
            <div className="hero-footnote">
              <div className="avatar-stack">
                <span>IT</span>
                <span>FE</span>
                <span>QA</span>
              </div>
              <p>
                Dành cho sinh viên IT & fresher.
                <br />
                <strong>Một khởi đầu tự tin hơn.</strong>
              </p>
            </div>
          </div>
          <div className="hero-preview">
            <div className="preview-top">
              <span className="icon-tile">
                <Sparkles size={24} />
              </span>
              <span className="badge">BƯỚC TIẾN TIẾP THEO</span>
            </div>
            <h2>
              Cơ hội mới bắt đầu
              <br />
              từ CV của bạn.
            </h2>
            <p>Tải CV, thêm JD nếu bạn đã có vị trí hướng đến.</p>
            <div className="hero-docs">
              <div>
                <FileText size={30} />
                <strong>CV của bạn</strong>
                <small>Bắt buộc</small>
              </div>
              <span>+</span>
              <div>
                <FileText size={30} />
                <strong>JD mục tiêu</strong>
                <small>Tùy chọn</small>
              </div>
            </div>
            <div className="mini-analysis">
              <span className="check-circle">
                <Check size={14} />
              </span>
              <div>
                <strong>Chỉ cần CV để bắt đầu</strong>
                <p>Có JD? AI sẽ đối chiếu với cơ hội cụ thể.</p>
              </div>
            </div>
            <button className="button full" onClick={onStart}>
              Tải lên CV & JD <ArrowRight size={18} />
            </button>
            <p className="caption hero-privacy">
              <ShieldCheck size={14} /> Đăng nhập để quản lý hồ sơ của bạn.
            </p>
          </div>
        </section>
        <section className="platform-strip container">
          <span className="eyebrow">SẴN SÀNG CHO CƠ HỘI TRÊN</span>
          <div>
            <span>LinkedIn</span>
            <span>indeed</span>
            <span>TopCV</span>
            <span>VietnamWorks</span>
            <span>glints</span>
          </div>
          <small>
            Tên nền tảng minh họa · Chưa kết nối tài khoản tuyển dụng
          </small>
        </section>
        <section id="features" className="landing-features container">
          <span className="eyebrow">MỘT TRỢ LÝ. NHIỀU KHẢ NĂNG.</span>
          <h2>Từng chi tiết nhỏ. Một lợi thế lớn.</h2>
          <p>Tập trung vào điều bạn làm tốt. Để AI hỗ trợ phần trình bày.</p>
          <div className="feature-grid">
            {[
              {
                icon: ScanLine,
                title: 'Tối ưu từ khóa ATS',
                text: 'Từ khóa phù hợp với JD, gắn với kinh nghiệm có thật.',
              },
              {
                icon: ChartNoAxesCombined,
                title: 'Chấm điểm CV',
                text: 'Tiêu chí rõ ràng, dẫn chứng cụ thể cho từng nhận xét.',
              },
              {
                icon: LayoutTemplate,
                title: 'Định dạng chuẩn công ty',
                text: 'Bố cục gọn gàng để điểm sáng của bạn dễ được tìm thấy.',
              },
              {
                icon: Sparkles,
                title: 'Gợi ý chỉnh sửa',
                text: 'Đề xuất có lý do. Bạn duyệt trước khi áp dụng.',
              },
            ].map((item) => (
              <article className="panel" key={item.title}>
                <span className="icon-tile">
                  <item.icon size={24} />
                </span>
                <h3>{item.title}</h3>
                <p>{item.text}</p>
              </article>
            ))}
          </div>
        </section>
        <section className="landing-journey container" id="journey">
          <div>
            <span className="eyebrow">HIỂU CV. HIỂU CƠ HỘI.</span>
            <h2>
              Từ hồ sơ hiện tại
              <br />
              đến bước tiến tiếp theo.
            </h2>
            <p>
              Không tự thêm kinh nghiệm. Không ghi đè bản gốc.
              <br />
              Bạn luôn kiểm soát câu chuyện của mình.
            </p>
            <button className="button" onClick={onDemo}>
              Thử trọn luồng với dữ liệu mẫu <ArrowRight size={17} />
            </button>
          </div>
          <div className="journey-list">
            {[
              'Tải CV, thêm JD nếu có',
              'Kiểm tra nội dung & xác nhận mục tiêu',
              'Xem phân tích và trò chuyện với AI',
              'Duyệt chỉnh sửa & tạo phiên bản',
            ].map((text, i) => (
              <div key={text}>
                <span>0{i + 1}</span>
                <strong>{text}</strong>
                <Check size={17} />
              </div>
            ))}
          </div>
        </section>
        <section className="faq-section container" aria-labelledby="faq-title">
          <div>
            <span className="eyebrow">MỘT CHÚT GIẢI ĐÁP</span>
            <h2 id="faq-title">
              Trước khi bắt đầu,
              <br />
              có thể bạn muốn biết.
            </h2>
            <p>Hiểu cách CVision AI hỗ trợ để bạn tự tin hơn với từng lựa chọn.</p>
          </div>
          <div className="faq-list">
            <details>
              <summary>Chưa có JD, mình có phân tích CV được không?</summary>
              <p>
                Có. Bạn xác nhận vị trí mục tiêu trước khi đối chiếu danh mục kỹ
                năng và JD mẫu đã duyệt. Khi thêm JD, hệ thống tự đối chiếu công
                việc cụ thể.
              </p>
            </details>
            <details>
              <summary>AI có tự thêm kinh nghiệm vào CV không?</summary>
              <p>
                Không. Mỗi đề xuất cần lý do và dẫn chứng. Bạn duyệt từng mục
                trước khi áp dụng; bản gốc được giữ nguyên.
              </p>
            </details>
            <details>
              <summary>Điểm CV có phải xác suất được tuyển không?</summary>
              <p>
                Điểm phản ánh các tiêu chí đối chiếu, không đại diện cho quyết
                định của nhà tuyển dụng.
              </p>
            </details>
            <details>
              <summary>Tài liệu được xử lý thế nào trong demo?</summary>
              <p>
                Demo kiểm tra tên và dung lượng tệp, không gửi lên máy chủ. Nội
                dung và kết quả từ hồ sơ giả lập; tải lại trang sẽ đặt lại dữ
                liệu mẫu.
              </p>
            </details>
          </div>
        </section>
        <section className="landing-end container">
          <Sparkles size={32} />
          <h2>
            Một CV tốt hơn.
            <br />
            Một khởi đầu tự tin hơn.
          </h2>
          <p>Cùng AI hoàn thiện hồ sơ cho cơ hội bạn hướng đến.</p>
          <button className="button" onClick={onStart}>
            Tối ưu CV ngay <ArrowUpRight size={18} />
          </button>
        </section>
      </main>
      <footer className="container landing-footer">
        <Brand />
        <span>Viết rõ hơn. Tiến xa hơn.</span>
        <small>© 2026 CVision AI · Bản UI tương tác</small>
      </footer>
    </>
  );
}
