export type AccountUser = { id: string; email: string; fullName: string };
export type AuthSession = { accessToken: string; expiresIn: number; user: AccountUser };
export class ApiError extends Error {
  status: number;
  constructor(message: string, status = 0) { super(message); this.status = status; }
}
export function record(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new ApiError('Phản hồi máy chủ không hợp lệ.');
  return value as Record<string, unknown>;
}
export function parseUser(value: unknown): AccountUser {
  const data = record(value);
  if (typeof data.id !== 'string' || typeof data.email !== 'string' || typeof data.fullName !== 'string') throw new ApiError('Hồ sơ máy chủ không hợp lệ.');
  return { id: data.id, email: data.email, fullName: data.fullName };
}
function parseSession(value: unknown): AuthSession {
  const data = record(value);
  if (typeof data.accessToken !== 'string' || !data.accessToken || typeof data.expiresIn !== 'number' || !Number.isFinite(data.expiresIn) || data.expiresIn <= 0) throw new ApiError('Phiên máy chủ không hợp lệ.');
  return { accessToken: data.accessToken, expiresIn: data.expiresIn, user: parseUser(data.user) };
}
export function createApiClient(fetchImpl: typeof fetch = fetch) {
  let session: AuthSession | null = null;
  let generation = 0;
  let refreshing: Promise<AuthSession> | null = null;
  const listeners = new Set<() => void>();
  const publish = (next: AuthSession | null) => { session = next; listeners.forEach((listener) => listener()); };
  const clear = () => { generation++; refreshing = null; publish(null); };
  async function raw(path: string, method: string, body?: unknown, token?: string, gateway = false, idempotencyKey?: string, binary = false, extraHeaders?: Record<string,string>): Promise<unknown> {
    let response: Response;
    try {
      response = await fetchImpl(gateway ? `/api${path}` : `/auth${path}`, {
        method, credentials: 'include', signal: AbortSignal.timeout(body instanceof Blob ? 90000 : 20000),
        headers: { 'Content-Type': body instanceof Blob ? 'application/octet-stream' : 'application/json', 'X-CSRF-Protection': '1', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : {}), ...(body instanceof File ? { 'X-Document-Name': encodeURIComponent(body.name) } : {}), ...(extraHeaders || {}) },
        ...(body === undefined ? {} : { body: body instanceof Blob ? body : JSON.stringify(body) }),
      });
    } catch { throw new ApiError('Không kết nối được máy chủ. Kiểm tra kết nối và thử lại.'); }
    let value: unknown;
    if (binary && response.ok) {
      if (!response.headers.get('content-type')?.startsWith('application/pdf')) throw new ApiError('Máy chủ không trả tệp PDF.', response.status);
      return response.blob();
    }
    try { value = await response.json(); } catch { throw new ApiError('Máy chủ không trả JSON hợp lệ.', response.status); }
    if (!response.ok) {
      const error = record(value);
      const nested = error.error && typeof error.error === 'object' ? record(error.error) : null;
      throw new ApiError(typeof error.error === 'string' ? error.error : typeof error.detail === 'string' ? error.detail : typeof nested?.message === 'string' ? nested.message : typeof error.message === 'string' ? error.message : 'Không thể hoàn tất yêu cầu.', response.status);
    }
    return value;
  }
  function refresh(): Promise<AuthSession> {
    if (refreshing) return refreshing;
    const started = generation;
    const task = (async () => {
      try {
        const next = parseSession(await raw('/session', 'POST'));
        if (started !== generation) throw new ApiError('Phiên đã thay đổi. Vui lòng đăng nhập lại.', 401);
        publish(next);
        return next;
      } catch (error) {
        if (started === generation && error instanceof ApiError && (error.status === 400 || error.status === 401)) clear();
        throw error;
      }
    })();
    refreshing = task;
    task.then(() => { if (refreshing === task) refreshing = null; }, () => { if (refreshing === task) refreshing = null; });
    return task;
  }
  async function request(path: string, { method = 'GET', body, authenticated = false, retry = true, gateway = false, idempotencyKey, binary = false, headers }: { method?: string; body?: unknown; authenticated?: boolean; retry?: boolean; gateway?: boolean; idempotencyKey?: string; binary?: boolean; headers?: Record<string,string> } = {}): Promise<unknown> {
    const announceMutation=()=>{if(method!=='GET'&&typeof window!=='undefined')window.dispatchEvent(new Event('cvision:api-mutation'));};
    if (!authenticated) return raw(path, method, body, undefined, gateway, idempotencyKey, binary, headers);
    const before = session || await refresh();
    const started = generation;
    try {
      const value = await raw(path, method, body, before.accessToken, gateway, idempotencyKey, binary, headers);
      if (started !== generation) throw new ApiError('Phiên đã thay đổi.', 401);
      announceMutation();
      return value;
    } catch (error) {
      if (started !== generation || !(error instanceof ApiError) || error.status !== 401) throw error;
      if (!retry) { clear(); throw error; }
      const next = session?.accessToken !== before.accessToken && session ? session : await refresh();
      if (next.user.id !== before.user.id || started !== generation) throw new ApiError('Tài khoản đã thay đổi.', 401);
      try {
        const value = await raw(path, method, body, next.accessToken, gateway, idempotencyKey, binary, headers);
        if (started !== generation) throw new ApiError('Phiên đã thay đổi.', 401);
        announceMutation();
        return value;
      }
      catch (second) { if (second instanceof ApiError && second.status === 401) clear(); throw second; }
    }
  }
  return {
    request, refresh, clear,
    download: async (path: string, headers?: Record<string,string>): Promise<Blob> => {
      const value = await request(path, { authenticated: true, gateway: true, binary: true, headers });
      if (!(value instanceof Blob)) throw new ApiError('Tệp tải xuống không hợp lệ.');
      return value;
    },
    getSession: () => session,
    subscribe: (listener: () => void) => { listeners.add(listener); return () => { listeners.delete(listener); }; },
    updateUser: (user: AccountUser) => { if (session?.user.id === user.id) publish({ ...session, user }); },
    login: async (email: string, password: string) => {
      const started = ++generation;
      refreshing = null;
      publish(null);
      const next = parseSession(await raw('/login', 'POST', { email, password }));
      if (started !== generation) throw new ApiError('Phiên đã thay đổi.', 401);
      publish(next);
      return next;
    },
    logout: async () => { const token = session?.accessToken; clear(); await raw('/logout', 'POST', undefined, token); },
  };
}
export const apiClient = createApiClient();
