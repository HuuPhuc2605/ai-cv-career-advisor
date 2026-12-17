import { FileText, Search } from 'lucide-react';
import { useMemo, useState } from 'react';
import type { AgentChoices, PickKind } from '../api/advisor.ts';

export const agentLimits: Record<PickKind, number> = { cv: 3, matching: 3, github: 2 };
const groups: { kind: PickKind; title: string; empty: string }[] = [
  { kind: 'cv', title: 'CV đã xác nhận', empty: 'Chưa có CV đã xác nhận.' },
  { kind: 'matching', title: 'Lịch sử đối chiếu', empty: 'Chưa có lượt đối chiếu hoàn tất.' },
  { kind: 'github', title: 'GitHub', empty: 'Chưa có phân tích GitHub hoặc chưa kết nối GitHub.' },
];

export const emptyPicked = (): Record<PickKind, string[]> => ({ cv: [], matching: [], github: [] });

/** Tabbed source picker shared by the advisor and interview practice flows. */
export function AgentSourcePicker({ data, picked, disabled, onToggle }: {
  data: AgentChoices;
  picked: Record<PickKind, string[]>;
  disabled: boolean;
  onToggle: (kind: PickKind, id: string) => void;
}) {
  const [active, setActive] = useState<PickKind>('cv');
  const [query, setQuery] = useState('');
  const group = groups.find(item => item.kind === active) ?? groups[0];
  const options = useMemo(() => {
    const normalized = query.trim().toLocaleLowerCase('vi-VN');
    return data.choices[group.kind].filter(item => !normalized || item.label.toLocaleLowerCase('vi-VN').includes(normalized));
  }, [data.choices, group.kind, query]);

  function switchTab(kind: PickKind) {
    setActive(kind);
    setQuery('');
  }

  return <div className="advisor-agent-picker">
    <div className="advisor-agent-tabs" role="tablist" aria-label="Nguồn dữ liệu cho buổi phỏng vấn">
      {groups.map(item => {
        const count = picked[item.kind].length;
        return <button key={item.kind} type="button" className={`advisor-agent-tab${active === item.kind ? ' is-active' : ''}`}
          role="tab" aria-selected={active === item.kind} aria-controls={`agent-source-panel-${item.kind}`} onClick={() => switchTab(item.kind)}>
          <span>{item.title}</span><small>{count}/{agentLimits[item.kind]}</small>
        </button>;
      })}
    </div>

    <fieldset id={`agent-source-panel-${group.kind}`} className="advisor-agent-panel" role="tabpanel" aria-label={group.title}>
      <legend className="sr-only">{group.title}</legend>
      {data.choices[group.kind].length > 0 && <label className="advisor-agent-search">
        <Search size={16} aria-hidden="true" /><span className="sr-only">Tìm trong {group.title}</span>
        <input value={query} onChange={event => setQuery(event.target.value)} placeholder={`Tìm ${group.title.toLocaleLowerCase('vi-VN')}...`} />
      </label>}
      {!data.choices[group.kind].length && <p className="caption">{group.empty}</p>}
      {group.kind === 'github' && data.githubUnusable > 0 && <p className="caption advisor-agent-notice">
        {data.githubUnusable} phân tích GitHub không còn khả dụng. Hãy kết nối lại GitHub và phân tích lại repo để agent có thể đọc.
      </p>}
      {data.choices[group.kind].length > 0 && !options.length && <p className="caption">Không tìm thấy nguồn phù hợp.</p>}
      {options.map(item => {
        const checked = picked[group.kind].includes(item.id);
        const atLimit = !checked && picked[group.kind].length >= agentLimits[group.kind];
        return <label key={item.id} className={`advisor-agent-option${checked ? ' is-checked' : ''}`}>
          <input type="checkbox" checked={checked} disabled={disabled || atLimit} onChange={() => onToggle(group.kind, item.id)} />
          {group.kind === 'cv' && <span className="advisor-source-pdf" aria-hidden="true"><FileText size={17} /><small>PDF</small></span>}
          <span className="advisor-agent-option-copy"><strong>{item.label}</strong><small>{new Date(item.time).toLocaleString('vi-VN')}</small></span>
          {checked && <span className="advisor-agent-option-state">Đã chọn</span>}
        </label>;
      })}
    </fieldset>
  </div>;
}
