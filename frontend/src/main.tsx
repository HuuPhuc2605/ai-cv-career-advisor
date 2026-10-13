import { createRoot } from 'react-dom/client';
import { App } from './app/App';

import './shared/styles/app.css';
import './shared/styles/theme.css';
import './shared/styles/workspace.css';
import './shared/styles/stitch.css';

createRoot(document.getElementById('root')!).render(
  <>
    <App />
  </>,
);
