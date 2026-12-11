import type { ReactNode } from 'react';
import { CheckCircle2, Copy, XCircle } from 'lucide-react';
import type { AgentStep, ChatReply } from '../api/advisor.ts';

const stepText: Record<string, string> = { get_cv: 'Đã đọc CV', get_match_result: 'Đã xem kết quả đối chiếu', get_project_evidence: 'Đã tra bằng chứng repo' };
const tags: Record<string, string> = { cv_fact: 'Từ CV', match_fact: 'Từ đối chiếu', self_report: 'Thông tin bạn cung cấp', rewrite: 'Gợi ý diễn đạt' };

export function describeStep(step: AgentStep) {
  const action = stepText[step.tool] || 'Đã gọi công cụ';
  if (!step.ok) return `${action} ${step.source}: không đọc được nguồn này`;
  return `${action} ${step.label || step.source} · ${step.sources} đoạn dẫn chứng`;
}

/**
 * One advisor answer: agent steps, cited blocks and a copy button. Callers add mode-specific parts
 * (interview score, question number) through `header` and `blockTag`.
 */
export function AdvisorReply({ reply, header, blockTag, onCopy }: { reply: ChatReply; header?: ReactNode;
  blockTag?: (kind: string) => ReactNode; onCopy: (text: string) => void }) {
  return <div className="advisor-assistant-message"><span className="sr-only">CVision AI: </span>
    {reply.steps.length > 0 && <details className="advisor-agent-steps"><summary>Các bước agent đã làm ({reply.steps.length})</summary>
      <ol>{reply.steps.map((step, index) => <li key={index}>
        {step.ok ? <CheckCircle2 size={14} aria-hidden="true" /> : <XCircle size={14} aria-hidden="true" />} {describeStep(step)}</li>)}</ol>
    </details>}
    {header}
    {reply.superseded && <p className="caption">CV có phiên bản mới hơn. Tạo phiên mới để dùng bản mới.</p>}
    {reply.blocks.map((block, index) => <div className="advisor-answer-block" key={index}>
      {blockTag?.(block.kind)}
      {tags[block.kind] && <small className="advisor-source-tag">{tags[block.kind]}</small>}
      <p>{block.text}</p>
      {block.citations.length > 0 && <details className="advisor-citations"><summary>Xem dẫn chứng ({block.citations.length})</summary>
        {block.citations.map(id => <div key={id}><small>{id}</small><p>{reply.sources[id]?.text}</p></div>)}
      </details>}
    </div>)}
    <button className="icon-button advisor-copy" aria-label="Sao chép phản hồi" onClick={() => onCopy(reply.blocks.map(b => b.text).join('\n\n'))}><Copy size={16} /></button>
  </div>;
}
