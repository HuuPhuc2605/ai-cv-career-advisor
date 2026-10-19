import { apiClient, record } from '../../shared/api/client';

import { ApiError } from '../../shared/api/client';

export const authApi = {
  login: apiClient.login,
  access: async (): Promise<{ role: 'admin' | 'user'; blocked: boolean }> => {
    const value = record(await apiClient.request('/admin/access', { authenticated: true, gateway: true }));
    if ((value.role !== 'admin' && value.role !== 'user') || typeof value.blocked !== 'boolean') throw new ApiError('Phản hồi quyền truy cập không hợp lệ.');
    return { role: value.role, blocked: value.blocked };
  },
  register: (email: string, password: string, fullName: string) => apiClient.request('/register', { method: 'POST', body: { email, password, fullName } }),
  verify: (email: string, otp: string) => apiClient.request('/register/verify', { method: 'POST', body: { email, otp } }),
  resend: (email: string) => apiClient.request('/register/resend', { method: 'POST', body: { email } }),
  forgot: (email: string) => apiClient.request('/password/forgot', { method: 'POST', body: { email } }),
  reset: (email: string, otp: string, newPassword: string) => apiClient.request('/password/reset', { method: 'POST', body: { email, otp, newPassword } }),
};
export function responseMessage(value: unknown): string {
  const data = record(value);
  if (typeof data.message !== 'string') throw new Error('Phản hồi máy chủ không hợp lệ.');
  return data.message;
}
