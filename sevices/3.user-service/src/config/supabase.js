const AppError = require('../utils/httpError');

function createSupabase(config, fetchImpl = fetch) {
  async function request(path, { method = 'GET', body, token, headers = {} } = {}) {
    let response;
    try {
      response = await fetchImpl(`${config.supabaseUrl}${path}`, {
        method,
        headers: { apikey: config.publishableKey, 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...headers },
        body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(config.timeoutMs),
      });
    } catch {
      throw new AppError(503, 'Supabase tạm thời không phản hồi. Vui lòng thử lại.');
    }
    if (!response.ok) {
      if (path.startsWith('/rest/v1/rpc/')) {
        let code;
        try { code = (await response.json()).code; } catch { /* Never expose provider bodies. */ }
        if (code === '42501') throw new AppError(403, 'Bạn không có quyền thực hiện thao tác này.');
        if (code === 'P0002') throw new AppError(404, 'Không tìm thấy dữ liệu.');
        if (['23505', 'P0001'].includes(code)) throw new AppError(409, 'Trạng thái đã thay đổi hoặc thao tác không hợp lệ. Hãy tải lại; cần giữ ít nhất một Admin hoạt động.');
        if (code === '22023') throw new AppError(400, 'Dữ liệu thao tác không hợp lệ.');
      }
      if (response.status === 429) throw new AppError(429, 'Quá nhiều yêu cầu. Vui lòng thử lại sau.');
      if (response.status >= 500 || path.startsWith('/rest/')) throw new AppError(503, 'Không thể hoàn tất thao tác trên Supabase.');
      throw new AppError(response.status === 401 || response.status === 403 ? 401 : 400, 'Thông tin xác thực không hợp lệ hoặc đã hết hạn.');
    }
    try {
      if (response.status === 204) return null;
      const raw = await response.text();
      return raw ? JSON.parse(raw) : null;
    } catch { throw new AppError(502, 'Phản hồi Supabase không hợp lệ.'); }
  }
  return { request };
}
module.exports = { createSupabase };
