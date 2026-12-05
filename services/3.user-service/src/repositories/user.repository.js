const AppError = require('../utils/httpError');

function createUserRepository(supabase) {
  const check = (rows) => {
    if (!Array.isArray(rows)) throw new AppError(502, 'Phản hồi hồ sơ không hợp lệ.');
    return rows;
  };
  async function profile(user, token) {
    const path = `/rest/v1/profiles?id=eq.${encodeURIComponent(user.id)}&select=id,full_name,avatar_data`;
    let rows = check(await supabase.request(path, { token }));
    if (!rows.length) {
      await supabase.request('/rest/v1/profiles?on_conflict=id', {
        method: 'POST', token, headers: { Prefer: 'resolution=ignore-duplicates' },
        body: { id: user.id, full_name: String(user.user_metadata?.full_name || '').slice(0, 120), avatar_data: '' },
      });
      rows = check(await supabase.request(path, { token }));
    }
    if (rows.length !== 1 || rows[0].id !== user.id) throw new AppError(503, 'Hồ sơ chưa sẵn sàng. Vui lòng thử lại.');
    return { id: user.id, email: user.email, fullName: rows[0].full_name, ...(rows[0].avatar_data ? { avatarData: rows[0].avatar_data } : {}) };
  }
  async function update(user, token, fullName) {
    await profile(user, token);
    const rows = check(await supabase.request(`/rest/v1/profiles?id=eq.${encodeURIComponent(user.id)}`, {
      method: 'PATCH', token, headers: { Prefer: 'return=representation' }, body: { full_name: fullName },
    }));
    if (rows.length !== 1 || rows[0].id !== user.id) throw new AppError(503, 'Không thể lưu hồ sơ.');
    return { id: user.id, email: user.email, fullName: rows[0].full_name, ...(rows[0].avatar_data ? { avatarData: rows[0].avatar_data } : {}) };
  }
  async function updateAvatar(user, token, avatarData) {
    await profile(user, token);
    const rows = check(await supabase.request(`/rest/v1/profiles?id=eq.${encodeURIComponent(user.id)}`, {
      method: 'PATCH', token, headers: { Prefer: 'return=representation' }, body: { avatar_data: avatarData },
    }));
    if (rows.length !== 1 || rows[0].id !== user.id) throw new AppError(503, 'Không thể lưu ảnh đại diện.');
    return { id: user.id, email: user.email, fullName: rows[0].full_name, avatarData: rows[0].avatar_data };
  }
  async function consent(user, token, granted) {
    if (granted !== undefined) {
      const rows = check(await supabase.request('/rest/v1/training_consents?on_conflict=user_id', {
        method: 'POST', token, headers: { Prefer: 'resolution=merge-duplicates,return=representation' },
        body: { user_id: user.id, granted },
      }));
      if (rows.length !== 1 || rows[0].user_id !== user.id || rows[0].granted !== granted) throw new AppError(503, 'Không thể lưu consent.');
      return { granted: rows[0].granted, updatedAt: rows[0].updated_at };
    }
    const rows = check(await supabase.request(`/rest/v1/training_consents?user_id=eq.${encodeURIComponent(user.id)}&select=granted,updated_at`, { token }));
    return { granted: rows[0]?.granted ?? false, updatedAt: rows[0]?.updated_at ?? null };
  }
  return { profile, update, updateAvatar, consent };
}
module.exports = { createUserRepository };
