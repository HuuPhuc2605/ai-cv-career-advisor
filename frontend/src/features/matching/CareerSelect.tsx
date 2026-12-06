import { useId, useMemo, useState } from 'react';
import { Search } from 'lucide-react';
import type { Career } from './contracts';
import { careerLabel, careerSearchText } from './career-labels';

export function CareerSelect({ catalog, value, disabled, onChange }: {
  catalog: Career[]; value: string; disabled: boolean; onChange: (value: string) => void;
}) {
  const [query, setQuery] = useState('');
  const countId = useId();
  const sorted = useMemo(() => catalog.map(career => ({ career, label: careerLabel(career.title) }))
    .sort((a, b) => a.label.localeCompare(b.label, 'vi')), [catalog]);
  const words = careerSearchText(query).trim().split(/\s+/).filter(Boolean);
  const matches = sorted.filter(({ career, label }) => {
    const searchable = careerSearchText(`${label} ${career.title}`);
    return words.every(word => searchable.includes(word));
  });
  const selected = sorted.find(({ career }) => career.referenceId === value);
  const selectedOutsideSearch = selected && !matches.some(({ career }) => career.referenceId === value);
  return <div className="career-picker">
    <label className="match-field">Tìm nghề<span className="career-search"><Search size={16} aria-hidden="true" />
      <input type="search" aria-label="Tìm nghề" placeholder="Tên nghề Việt hoặc Anh" value={query} disabled={disabled}
        aria-describedby={countId} onChange={event => setQuery(event.target.value)} /></span></label>
    {query && matches.length > 0 && <div className="career-search-results" role="listbox" aria-label="Nghề phù hợp">
      {matches.map(({ career, label }) => <button key={career.referenceId} type="button" role="option"
        aria-selected={career.referenceId === value} className={career.referenceId === value ? 'selected' : ''}
        disabled={disabled} onClick={() => { onChange(career.referenceId); setQuery(''); }}>
        <span>{label}</span><small>{career.title}</small>
      </button>)}
    </div>}
    <label className="match-field">Nghề mục tiêu<select aria-label="Nghề mục tiêu" value={selected ? value : ''} disabled={disabled}
      onChange={event => { onChange(event.target.value); setQuery(''); }}>
      <option value="">Chọn nghề mục tiêu</option>
      {selectedOutsideSearch && <optgroup label="Đang chọn"><option value={value}>{selected.label}</option></optgroup>}
      {matches.map(({ career, label }) => <option key={career.referenceId} value={career.referenceId}>{label}</option>)}
    </select></label>
    <p id={countId} className="caption career-search-status" role="status" aria-live="polite">{query ? matches.length
      ? `${matches.length} nghề phù hợp` : 'Không tìm thấy nghề. Thử từ khóa khác.'
      : `${catalog.length} nghề · Sắp xếp theo tên`}</p>
  </div>;
}
