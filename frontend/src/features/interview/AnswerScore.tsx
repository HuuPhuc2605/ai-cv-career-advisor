import { CheckCircle2 } from 'lucide-react';

// Words for the server's 1-5 rubric (1 wrong/empty, 3 acceptable, 5 excellent); the number stays the source of truth.
const verdict = ['Chưa đạt', 'Cần cải thiện', 'Đạt', 'Tốt', 'Xuất sắc'] as const;

/** The score the server gave one answer, shown right under that answer. */
export function AnswerScore({ question, score }: { question: number; score: number }) {
  return <div className="interview-answer-score" role="note" aria-label={`Điểm câu trả lời câu ${question}: ${score} trên 5, ${verdict[score - 1]}`}>
    <CheckCircle2 size={15} aria-hidden="true" />
    <span>Điểm câu {question}</span>
    <span className="interview-score-meter" aria-hidden="true">{[1, 2, 3, 4, 5].map(n => <span key={n} className={n <= score ? 'on' : ''} />)}</span>
    <strong>{score}/5</strong>
    <span className="interview-score-verdict">{verdict[score - 1]}</span>
  </div>;
}
