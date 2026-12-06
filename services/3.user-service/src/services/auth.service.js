const AppError = require('../utils/httpError');
const { createHash } = require('node:crypto');

function createAuthService(supabase, users, verifyJwt, checkAccess) {
  const refreshing = new Map();
  async function current(token) {
    const claims = await verifyJwt(token);
    const user = await supabase.request('/auth/v1/user', { token });
    if (!user || user.id !== claims.sub || !user.email_confirmed_at || user.is_anonymous) throw new AppError(401, 'Phiên đăng nhập không hợp lệ.');
    if (checkAccess) await checkAccess(token);
    return user;
  }
  async function session(data) {
    if (!data?.access_token || !data.refresh_token || !Number.isFinite(data.expires_in)) throw new AppError(502, 'Supabase không trả phiên đăng nhập hợp lệ.');
    const user = await current(data.access_token);
    return { accessToken: data.access_token, refreshToken: data.refresh_token, expiresIn: data.expires_in, user: await users.profile(user, data.access_token) };
  }
  async function login(body) {
    let data;
    try {
      data = await supabase.request('/auth/v1/token?grant_type=password', { method: 'POST', body: { email: body.email, password: body.password } });
    } catch (error) {
      // Supabase returns this as a generic 400. Keep the public response
      // accurate without revealing whether an email is registered.
      if (error.statusCode === 400 || error.statusCode === 401) throw new AppError(401, 'Email hoặc mật khẩu không đúng.');
      throw error;
    }
    try { return await session(data); }
    catch (error) {
      if (data?.access_token) {
        try { await supabase.request('/auth/v1/logout?scope=local', { method: 'POST', token: data.access_token }); } catch { /* Report original failure. */ }
      }
      throw error;
    }
  }
  async function register(body) {
    const data = await supabase.request('/auth/v1/signup', { method: 'POST', body: { email: body.email, password: body.password, data: { full_name: body.fullName } } });
    if (data?.access_token) {
      await supabase.request('/auth/v1/logout?scope=local', { method: 'POST', token: data.access_token });
      throw new AppError(503, 'Cần bật xác nhận email trên Supabase trước khi đăng ký.');
    }
    return { message: 'Nếu đăng ký hợp lệ, hãy kiểm tra email để xác minh.', requiresVerification: true };
  }
  async function verifyRegister(body) {
    const data = await supabase.request('/auth/v1/verify', { method: 'POST', body: { email: body.email, token: body.otp, type: 'email' } });
    if (!data?.access_token) throw new AppError(502, 'Phản hồi xác minh không hợp lệ.');
    await supabase.request('/auth/v1/logout?scope=local', { method: 'POST', token: data.access_token });
    return { message: 'Email đã được xác minh. Vui lòng đăng nhập.' };
  }
  async function resend(body) {
    await supabase.request('/auth/v1/resend', { method: 'POST', body: { email: body.email, type: 'signup' } });
    return { message: 'Nếu tài khoản cần xác minh, email sẽ được gửi.' };
  }
  async function forgot(body) {
    await supabase.request('/auth/v1/recover', { method: 'POST', body: { email: body.email } });
    return { message: 'Nếu email hợp lệ, hướng dẫn khôi phục sẽ được gửi.' };
  }
  async function reset(body) {
    const data = await supabase.request('/auth/v1/verify', { method: 'POST', body: { email: body.email, token: body.otp, type: 'recovery' } });
    if (!data?.access_token) throw new AppError(401, 'Mã khôi phục không hợp lệ.');
    try {
      await supabase.request('/auth/v1/user', { method: 'PUT', token: data.access_token, body: { password: body.newPassword } });
    } finally {
      await supabase.request('/auth/v1/logout?scope=local', { method: 'POST', token: data.access_token });
    }
    return { message: 'Đã đặt mật khẩu mới. Vui lòng đăng nhập.' };
  }
  async function changePassword(user, token, body) {
    const data = await supabase.request('/auth/v1/token?grant_type=password', { method: 'POST', body: { email: user.email, password: body.currentPassword } });
    if (!data?.access_token) throw new AppError(401, 'Mật khẩu hiện tại không hợp lệ.');
    try {
      if (data.user?.id !== user.id) throw new AppError(401, 'Mật khẩu hiện tại không hợp lệ.');
      await supabase.request('/auth/v1/user', { method: 'PUT', token: data.access_token, body: { password: body.newPassword } });
    } finally {
      await supabase.request('/auth/v1/logout?scope=local', { method: 'POST', token: data.access_token });
    }
    return { message: 'Đã đổi mật khẩu.' };
  }
  function refresh(refreshToken) {
    if (!refreshToken) return Promise.reject(new AppError(401, 'Thiếu phiên đăng nhập.'));
    const key = createHash('sha256').update(refreshToken).digest('hex');
    if (refreshing.has(key)) return refreshing.get(key);
    const task = (async () => {
      const data = await supabase.request('/auth/v1/token?grant_type=refresh_token', { method: 'POST', body: { refresh_token: refreshToken } });
      try { return await session(data); }
      catch (error) {
        // Preserve a rotated refresh token during a transient profile/JWKS failure.
        if (error.statusCode >= 500 && data?.refresh_token) error.nextRefreshToken = data.refresh_token;
        throw error;
      }
    })();
    refreshing.set(key, task);
    task.then(() => { setTimeout(() => refreshing.delete(key), 2000).unref(); }, () => refreshing.delete(key));
    return task;
  }
  async function logout(refreshToken, token) {
    if (refreshToken) {
      const data = await supabase.request('/auth/v1/token?grant_type=refresh_token', { method: 'POST', body: { refresh_token: refreshToken } });
      token = data?.access_token;
      refreshing.delete(createHash('sha256').update(refreshToken).digest('hex'));
    }
    if (!token) throw new AppError(401, 'Thiếu phiên đăng nhập.');
    await supabase.request('/auth/v1/logout?scope=local', { method: 'POST', token });
    return { message: 'Đã đăng xuất phiên hiện tại.' };
  }
  return { current, login, register, verifyRegister, resend, forgot, reset, changePassword, refresh, logout };
}
module.exports = { createAuthService };
