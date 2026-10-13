import { useEffect, useState } from 'react';
import { Moon, Sun } from 'lucide-react';
type Theme = 'light' | 'dark';
function initialTheme(): Theme {
  try {
    const saved = localStorage.getItem('cviva-theme');
    if (saved === 'light' || saved === 'dark') return saved;
  } catch {
    /* Preference không bắt buộc lưu được. */
  }
  return window.matchMedia('(prefers-color-scheme: dark)').matches
    ? 'dark'
    : 'light';
}
export function ThemeToggle({ inline = false }: { inline?: boolean }) {
  const [theme, setTheme] = useState<Theme>(initialTheme);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = theme;
    try {
      localStorage.setItem('cviva-theme', theme);
    } catch {
      /* Không lưu dữ liệu cá nhân. */
    }
  }, [theme]);
  return (
    <button
      className={`theme-toggle ${inline ? 'theme-toggle-inline' : ''}`}
      type="button"
      aria-label="Chế độ tối"
      aria-pressed={theme === 'dark'}
      title={
        theme === 'dark'
          ? 'Chuyển sang giao diện sáng'
          : 'Chuyển sang giao diện tối'
      }
      onClick={() => setTheme((old) => (old === 'dark' ? 'light' : 'dark'))}
    >
      <span className="theme-icon">
        {theme === 'dark' ? (
          <Sun size={18} aria-hidden="true" />
        ) : (
          <Moon size={18} aria-hidden="true" />
        )}
      </span>
      <span>{theme === 'dark' ? 'Chế độ sáng' : 'Chế độ tối'}</span>
    </button>
  );
}
