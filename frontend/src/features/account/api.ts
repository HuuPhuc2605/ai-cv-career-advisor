import { apiClient, parseUser, record } from '../../shared/api/client';
export type Consent = { granted: boolean; updatedAt: string | null };
function parseConsent(value: unknown): Consent {
  const data = record(value);
  if (typeof data.granted !== 'boolean' || (data.updatedAt !== null && typeof data.updatedAt !== 'string')) throw new Error('Phản hồi consent không hợp lệ.');
  return { granted: data.granted, updatedAt: data.updatedAt };
}
export const accountApi = {
  profile: async () => parseUser(await apiClient.request('/profile', { authenticated: true })),
  update: async (fullName: string) => parseUser(await apiClient.request('/profile', { method: 'PUT', body: { fullName }, authenticated: true })),
  updateAvatar: async (avatarData: string) => parseUser(await apiClient.request('/profile/avatar', { method: 'PUT', body: { avatarData }, authenticated: true })),
  consent: async () => parseConsent(await apiClient.request('/profile/consent', { authenticated: true })),
  saveConsent: async (granted: boolean) => parseConsent(await apiClient.request('/profile/consent', { method: 'PUT', body: { granted }, authenticated: true })),
  password: (currentPassword: string, newPassword: string) => apiClient.request('/profile/password', { method: 'PUT', body: { currentPassword, newPassword }, authenticated: true, retry: false }),
};
