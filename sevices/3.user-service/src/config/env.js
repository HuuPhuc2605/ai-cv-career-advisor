require('dotenv').config();

function loadEnv(source = process.env) {
  const production = source.NODE_ENV === 'production';
  if (!source.SUPABASE_URL || !source.SUPABASE_PUBLISHABLE_KEY) {
    throw new Error('SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY are required');
  }
  const base = new URL(source.SUPABASE_URL);
  if (base.protocol !== 'https:' || base.pathname !== '/') throw new Error('SUPABASE_URL must be an HTTPS origin');
  const integer = (name, fallback) => {
    const value = Number(source[name] || fallback);
    if (!Number.isSafeInteger(value) || value < 1) throw new Error(`Invalid ${name}`);
    return value;
  };
  const secure = source.COOKIE_SECURE === undefined ? production : source.COOKIE_SECURE === 'true';
  const sameSite = source.COOKIE_SAME_SITE || 'lax';
  if (!['lax', 'strict', 'none'].includes(sameSite) || (sameSite === 'none' && !secure) || (production && !secure)) {
    throw new Error('Invalid cookie security configuration');
  }
  const origins = (source.ALLOWED_ORIGINS || (production ? '' : 'http://localhost:5173,http://127.0.0.1:5173')).split(',').filter(Boolean);
  if (!origins.length || origins.some((origin) => new URL(origin).origin !== origin)) throw new Error('ALLOWED_ORIGINS must contain explicit origins');
  const jwksUrl = source.SUPABASE_JWKS_URL || `${base.origin}/auth/v1/.well-known/jwks.json`;
  if (new URL(jwksUrl).origin !== base.origin) throw new Error('JWKS must belong to SUPABASE_URL');
  return {
    port: integer('PORT', 3001), supabaseUrl: base.origin, publishableKey: source.SUPABASE_PUBLISHABLE_KEY,
    jwksUrl, issuer: `${base.origin}/auth/v1`, origins, timeoutMs: integer('SUPABASE_TIMEOUT_MS', 10000),
    cookie: { name: 'cviva_refresh', secure, sameSite, path: '/auth', httpOnly: true, maxAge: integer('REFRESH_COOKIE_DAYS', 7) * 86400000 },
    rateLimit: integer('RATE_LIMIT_MAX', 20),
  };
}
module.exports = { loadEnv };
