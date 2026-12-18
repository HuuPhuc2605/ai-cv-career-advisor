import type { WorkspaceView } from '../../pages/WorkspacePage';
import type { AuthScreen } from '../../features/auth/AuthPanel';

export const workspacePaths: Partial<Record<WorkspaceView, string>> = {
  home: '/dashboard',
  history: '/cv',
  builder: '/cv/builder',
  analysis: '/matching',
  chat: '/advisor',
  interview: '/interview',
  account: '/profile',
};

export const demoPaths: Partial<Record<WorkspaceView, string>> = {
  home: '/demo',
  analysis: '/demo/matching',
  versions: '/demo/versions',
  account: '/demo/profile',
};

export const authPaths: Record<AuthScreen, string> = {
  login: '/login',
  register: '/register',
  otp: '/verify-email',
  forgot: '/forgot-password',
  reset: '/reset-password',
};
