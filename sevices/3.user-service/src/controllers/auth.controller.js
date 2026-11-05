const { parse } = require('cookie');
const AppError = require('../utils/httpError');

function createAuthController(auth, users, config) {
  const wrap = (handler) => (req, res, next) => Promise.resolve(handler(req, res)).catch(next);
  const bearer = (req) => /^Bearer\s+(\S+)$/i.exec(req.headers.authorization || '')?.[1];
  const refreshCookie = (req) => parse(req.headers.cookie || '')[config.cookie.name];
  const setSession = (res, result) => {
    res.cookie(config.cookie.name, result.refreshToken, config.cookie);
    const { refreshToken, ...publicSession } = result;
    res.json(publicSession);
  };
  const clear = (res) => { const { maxAge, ...options } = config.cookie; res.clearCookie(config.cookie.name, options); };
  const protect = async (req) => {
    const token = bearer(req);
    if (!token) throw new AppError(401, 'Thiếu access token.');
    return { token, user: await auth.current(token) };
  };
  const action = (name) => wrap(async (req, res) => { res.json(await auth[name](req.body)); });
  return {
    register: action('register'), verifyRegister: action('verifyRegister'), resend: action('resend'),
    forgot: action('forgot'), reset: action('reset'),
    login: wrap(async (req, res) => setSession(res, await auth.login(req.body))),
    refresh: wrap(async (req, res) => {
      try { setSession(res, await auth.refresh(refreshCookie(req))); }
      catch (error) {
        if (error.nextRefreshToken) res.cookie(config.cookie.name, error.nextRefreshToken, config.cookie);
        if (error.statusCode === 400 || error.statusCode === 401) clear(res);
        throw error;
      }
    }),
    logout: wrap(async (req, res) => {
      try { const result = await auth.logout(refreshCookie(req), bearer(req)); clear(res); res.json(result); }
      catch (error) { clear(res); throw error; }
    }),
    profile: wrap(async (req, res) => { const { user, token } = await protect(req); res.json(await users.profile(user, token)); }),
    updateProfile: wrap(async (req, res) => { const { user, token } = await protect(req); res.json(await users.update(user, token, req.body.fullName)); }),
    updateAvatar: wrap(async (req, res) => { const { user, token } = await protect(req); res.json(await users.updateAvatar(user, token, req.body.avatarData)); }),
    consent: wrap(async (req, res) => { const { user, token } = await protect(req); res.json(await users.consent(user, token, req.method === 'PUT' ? req.body.granted : undefined)); }),
    changePassword: wrap(async (req, res) => { const { user, token } = await protect(req); res.json(await auth.changePassword(user, token, req.body)); }),
    verify: wrap(async (req, res) => { const { user } = await protect(req); res.json({ valid: true, userId: user.id }); }),
  };
}
module.exports = { createAuthController };
