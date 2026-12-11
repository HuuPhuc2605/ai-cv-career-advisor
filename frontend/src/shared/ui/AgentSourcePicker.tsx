import type { AgentChoices, PickKind } from '../api/advisor.ts';

// Same limits as the advisor binding (advisor_agent_binding).
export const agentLimits: Record<PickKind, number> = { cv: 3, matching: 3, github: 2 };
const groups: { kind: PickKind; title: string; empty: string }[] = [
  { kind: 'cv', title: 'CV đã xác nhận', empty: 'Chưa có CV đã xác nhận.' },
  { kind: 'matching', title: 'Kết quả đối chiếu', empty: 'Chưa có lượt đối chiếu hoàn tất.' },
  { kind: 'github', title: 'Phân tích GitHub', empty: 'Chưa có phân tích GitHub hoặc chưa kết nối GitHub.' }];
export const emptyPicked = (): Record<PickKind, string[]> => ({ cv: [], matching: [], github: [] });

/** Checkbox groups for the sources an agent or interview session may read. */
export function AgentSourcePicker({ data, picked, disabled, onToggle }: { data: AgentChoices; picked: Record<PickKind, string[]>;
  disabled: boolean; onToggle: (kind: PickKind, id: string) => void }) {
  return <>{groups.map(group => <fieldset key={group.kind}><legend>{group.title} (tối đa {agentLimits[group.kind]})</legend>
    {!data.choices[group.kind].length && <p className="caption">{group.empty}</p>}
    {group.kind === 'github' && data.githubUnusable > 0 && <p className="caption">{data.githubUnusable} phân tích GitHub bị ẩn vì kết nối GitHub đã hết hạn hoặc đã kết nối lại. Kết nối lại GitHub và phân tích lại để agent đọc được repo.</p>}
    {data.choices[group.kind].map(item => {
      const checked = picked[group.kind].includes(item.id);
      return <label key={item.id} className="advisor-agent-option"><input type="checkbox" checked={checked}
        disabled={disabled || (!checked && picked[group.kind].length >= agentLimits[group.kind])}
        onChange={() => onToggle(group.kind, item.id)} /> {item.label} · {new Date(item.time).toLocaleString('vi-VN')}</label>;
    })}
  </fieldset>)}</>;
}
