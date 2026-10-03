import { createRoot } from 'react-dom/client';
import { App } from './app/App';
import { ThemeToggle } from './shared/ui/ThemeToggle';

import './shared/styles/app.css';
import './shared/styles/theme.css';

createRoot(document.getElementById('root')!).render(
  <>
    <App />
    <ThemeToggle />
  </>,
);
