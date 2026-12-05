import { useState } from 'react';
import {
  ArrowUpRight,
  Check,
  Info,
  ChevronDown,
  Sparkles,
  ArrowRight,
} from 'lucide-react';
type Skill = {
  name: string;
  status: string;
  tone: string;
  fill: number;
  source: string;
  detail: string;
};
export function AnalysisPanel({
  skills,
  target,
  hasJd,
  onEdit,
}: {
  skills: Skill[];
  target: string;
  hasJd: boolean;
  onEdit: () => void;
}) {
  const [expanded, setExpanded] = useState<string | null>(null);
  return (
    <>
      <div className="result-summary">
        <section className="panel score-card">
          <div>
            <span className="eyebrow">MỨC ĐỘ PHÙ HỢP</span>
            <h2>{target}</h2>
            <p>
              {hasJd
                ? 'Đối chiếu JD mẫu'
                : 'Đối chiếu danh mục & JD tham chiếu mẫu'}
            </p>
            <span className="status-tag green">
              <Check size={13} /> Có nền tảng phù hợp
            </span>
          </div>
          <div className="score-circle">
            <strong>
              72<small>/100</small>
            </strong>
          </div>
          <p className="caption score-disclaimer">
            <Info size={13} /> Điểm minh họa theo tiêu chí hệ thống, không phải
            xác suất được tuyển.
          </p>
        </section>
        <section className="panel next-card">
          <span className="icon-tile">
            <Sparkles size={22} />
          </span>
          <h3>
            Câu chuyện của bạn
            <br />
            có thể rõ nét hơn.
          </h3>
          <p>
            2 đề xuất diễn đạt lại, giữ nguyên kinh nghiệm và kỹ năng trong CV
            mẫu.
          </p>
          <button className="link-button" onClick={onEdit}>
            Xem đề xuất chỉnh sửa <ArrowRight size={16} />
          </button>
        </section>
      </div>
      <section className="panel skills-panel">
        <div className="panel-title">
          <div>
            <h2>Khoảng cách kỹ năng</h2>
            <p>Hiểu yêu cầu. Nhìn rõ dẫn chứng.</p>
          </div>
          <span className="badge neutral">
            {hasJd ? 'CV ↔ JD MẪU' : 'CV ↔ THAM CHIẾU MẪU'}
          </span>
        </div>
        <div className="skill-table">
          <div className="skill-head">
            <span>KỸ NĂNG / YÊU CẦU</span>
            <span>MỨC ĐÁP ỨNG MẪU</span>
            <span>DẪN CHỨNG</span>
          </div>
          {skills.map((skill) => (
            <div className="skill-item" key={skill.name}>
              <button
                className="skill-main"
                aria-expanded={expanded === skill.name}
                onClick={() =>
                  setExpanded(expanded === skill.name ? null : skill.name)
                }
              >
                <strong>{skill.name}</strong>
                <span>
                  <span className={`status-tag ${skill.tone}`}>
                    {skill.status}
                  </span>
                </span>
                <span className="skill-source">
                  {skill.source}
                  <ChevronDown size={15} />
                </span>
              </button>
              {expanded === skill.name && (
                <p className="skill-detail">{skill.detail}</p>
              )}
            </div>
          ))}
        </div>
        <p className="caption">
          <ArrowUpRight size={13} /> “Chưa thấy bằng chứng” không đồng nghĩa bạn
          chưa có kỹ năng đó.
        </p>
      </section>
    </>
  );
}
