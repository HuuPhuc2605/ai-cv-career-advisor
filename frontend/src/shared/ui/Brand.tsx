import { Sparkles } from 'lucide-react';
export function Brand() {
  return (
    <span className="brand">
      <span className="brand-symbol">
        <Sparkles size={22} aria-hidden="true" />
      </span>
      cviva<span className="brand-ai">AI</span>
    </span>
  );
}
