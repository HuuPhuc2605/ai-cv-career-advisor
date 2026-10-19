import { createRoot } from 'react-dom/client';
import { App } from './app/App';

import './shared/styles/fonts.css';
import './shared/styles/app.css';
import './shared/styles/theme.css';
import './shared/styles/workspace.css';
import './shared/styles/stitch.css';
import './shared/styles/matching.css';
import './shared/styles/refinement.css';
import './shared/styles/history.css';
import './shared/styles/advisor.css';
import './shared/styles/github.css';
import './shared/styles/admin.css';

createRoot(document.getElementById('root')!).render(
  <>
    <App />
  </>,
);
