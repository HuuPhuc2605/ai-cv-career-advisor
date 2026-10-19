import { useEffect, useState } from 'react';
import { ApiError } from '../../shared/api/client';
import { authApi } from './api';

type AccessState = { owner?: string; status: 'checking' | 'admin' | 'user' | 'error' | 'denied'; message?: string };

export function useAccountAccess(userId: string | undefined) {
  const [state, setState] = useState<AccessState>({ status: 'checking' });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    setState({ owner: userId, status: 'checking' });
    if (userId) void authApi.access().then(value => {
      if (active) setState({ owner: userId, status: value.blocked ? 'denied' : value.role });
    }).catch(error => {
      if (active) setState({ owner: userId, status: error instanceof ApiError && error.status === 403 ? 'denied' : 'error',
        message: error instanceof Error ? error.message : 'Không kiểm tra được quyền truy cập.' });
    });
    return () => { active = false; };
  }, [userId, attempt]);
  const current: AccessState = state.owner === userId ? state : { status: 'checking' };
  return { ...current, retry: () => setAttempt(value => value + 1), deny: () => setState({ owner: userId, status: 'denied' }) };
}
