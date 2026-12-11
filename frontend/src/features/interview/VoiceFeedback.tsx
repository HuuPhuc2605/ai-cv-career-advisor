import { AudioLines, Lightbulb } from 'lucide-react';
import type { VoiceAnswer } from './api';

const toneLabel = { confident: 'Tự tin', calm: 'Điềm tĩnh', hesitant: 'Ngập ngừng', rushed: 'Vội', monotone: 'Đều đều, thiếu nhấn nhá' } as const;
const structureLabel = { direct: 'Đi thẳng vào ý', star: 'Theo STAR (tình huống, nhiệm vụ, hành động, kết quả)', rambling: 'Lan man', unclear: 'Chưa rõ ý' } as const;
const paceLabel = { slow: 'Chậm', good: 'Vừa phải', fast: 'Hơi nhanh', too_fast: 'Quá nhanh' } as const;
const seconds = (value: number) => `${value.toLocaleString('vi-VN', { maximumFractionDigits: 1 })} giây`;
const clock = (value: number) => { const t = Math.round(value); return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`; };

/**
 * "Cách trình bày": how a spoken answer was delivered. Numbers come from the browser (timing) and the server
 * (words, fillers); tone, clarity, fluency, structure and tips are Gemini's coaching. Separate from the score.
 */
export function VoiceFeedback({ voice }: { voice: VoiceAnswer | null }) {
  if (!voice) return null;
  const { metrics, delivery } = voice;
  const fillers = Object.entries(metrics.fillers).map(([word, n]) => `"${word}" ×${n}`).join(', ');
  const pace = metrics.pace;
  return <section className="interview-delivery" aria-label="Cách trình bày">
    <h3><AudioLines size={15} aria-hidden="true" /> Cách trình bày</h3>
    <dl className="interview-delivery-metrics">
      {metrics.durationSeconds != null && <div><dt>Thời lượng</dt><dd>{clock(metrics.durationSeconds)}</dd></div>}
      {metrics.wordsPerMinute != null && <div className={pace && pace.label !== 'good' ? 'interview-pace-off' : undefined}><dt>Tốc độ nói</dt>
        <dd>{metrics.wordsPerMinute} từ/phút{pace && ` · ${paceLabel[pace.label]} (dễ nghe: ${pace.low}–${pace.high})`}</dd></div>}
      {metrics.pauseCount != null && <div><dt>Ngắt quãng</dt><dd>{metrics.pauseCount}
        {metrics.pauseCount > 0 && metrics.longestPauseSeconds != null && ` (dài nhất ${seconds(metrics.longestPauseSeconds)})`}</dd></div>}
      <div><dt>Từ đệm</dt><dd>{metrics.fillerCount}{fillers && ` (${fillers})`}</dd></div>
      {metrics.repeatCount > 0 && <div><dt>Lặp từ</dt><dd>{metrics.repeatCount}</dd></div>}
      {delivery && <div><dt>Độ rõ ràng</dt><dd>{delivery.clarity}/5</dd></div>}
      {delivery && <div><dt>Độ trôi chảy</dt><dd>{delivery.fluency}/5</dd></div>}
    </dl>
    {delivery ? <>
      <p><strong>Giọng điệu: {toneLabel[delivery.tone.label]}.</strong> {delivery.tone.reason}</p>
      <p><strong>Cấu trúc: {structureLabel[delivery.structure.label]}.</strong> {delivery.structure.note}</p>
      {delivery.vaguePhrases.length > 0 && <p><strong>Cụm từ mơ hồ:</strong> {delivery.vaguePhrases.map(p => `"${p}"`).join(', ')}</p>}
      <div className="interview-delivery-tips"><strong><Lightbulb size={14} aria-hidden="true" /> Cách cải thiện</strong>
        <ul>{delivery.tips.map(tip => <li key={tip}>{tip}</li>)}</ul></div>
      {delivery.rewrite && <details><summary>Bản nói gọn hơn (chỉ dùng ý bạn đã nói)</summary><p>{delivery.rewrite}</p></details>}
    </> : <p className="caption">Chưa có nhận xét giọng điệu cho câu này; các chỉ số trên vẫn được tính từ bản ghi.</p>}
    <p className="caption">Nhận xét do AI tạo từ bản ghi âm; chỉ số thời gian đo trên trình duyệt chỉ mang tính tham khảo. Không lưu file ghi âm.</p>
  </section>;
}
