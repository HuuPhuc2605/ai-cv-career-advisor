const AppError = require('../utils/httpError');

function createAdminRepository(supabase) {
  async function access(token) {
    const value = await supabase.request('/rest/v1/rpc/user_access', { method: 'POST', token, body: {} });
    if (!value || typeof value.blocked !== 'boolean' || !['user', 'admin'].includes(value.role)) throw new AppError(503, 'Trạng thái tài khoản chưa sẵn sàng.');
    if (value.blocked) throw new AppError(403, 'Tài khoản đã bị khóa.');
    return value;
  }
  async function operation(token, name, args = {}) {
    return supabase.request('/rest/v1/rpc/user_admin', { method: 'POST', token, body: { p_operation: name, p_args: args } });
  }
  return { access, operation };
}
module.exports = { createAdminRepository };
