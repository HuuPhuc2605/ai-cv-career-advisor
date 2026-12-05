import { useSyncExternalStore } from 'react';
import { apiClient } from '../../shared/api/client';
export function useSession() {
  return useSyncExternalStore(apiClient.subscribe, apiClient.getSession);
}
