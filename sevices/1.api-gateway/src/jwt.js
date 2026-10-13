import { createPublicKey, verify } from 'node:crypto';

export class IdentityUnavailable extends Error {}

export function createVerifier(origin) {
  const url = new URL(origin);
  if (url.protocol !== 'https:' || url.pathname !== '/' || url.username || url.password || url.search || url.hash)
    throw new Error('SUPABASE_URL must be an HTTPS origin');
  let keys = [], loadedAt = 0, pending;
  async function load() {
    if (!pending) {
      pending = (async () => {
        const reply = await fetch(`${url.origin}/auth/v1/.well-known/jwks.json`, { signal: AbortSignal.timeout(5000), redirect: 'error' });
        if (!reply.ok) throw new Error('Identity provider unavailable');
        const body = await reply.json();
        if (!Array.isArray(body.keys)) throw new Error('Invalid key set');
        keys = body.keys; loadedAt = Date.now();
      })().catch(() => { throw new IdentityUnavailable('Identity provider unavailable'); })
        .finally(() => { pending = undefined; });
    }
    await pending;
  }
  return async (token) => {
    if (token.length > 8192) throw new Error('Invalid token');
    const parts = token.split('.');
    if (parts.length !== 3) throw new Error('Invalid token');
    const header = JSON.parse(Buffer.from(parts[0], 'base64url'));
    const claims = JSON.parse(Buffer.from(parts[1], 'base64url'));
    if (!['ES256', 'RS256'].includes(header.alg) || typeof header.kid !== 'string') throw new Error('Invalid token');
    if (Date.now() - loadedAt > 600000 || (!keys.some((key) => key.kid === header.kid) && Date.now() - loadedAt > 30000)) await load();
    const jwk = keys.find((key) => key.kid === header.kid && (!key.alg || key.alg === header.alg)
      && (header.alg === 'ES256' ? key.kty === 'EC' && key.crv === 'P-256' : key.kty === 'RSA'));
    if (!jwk || !verify('sha256', Buffer.from(parts[0] + '.' + parts[1]),
      { key: createPublicKey({ key: jwk, format: 'jwk' }), dsaEncoding: 'ieee-p1363' }, Buffer.from(parts[2], 'base64url')))
      throw new Error('Invalid token');
    const now = Date.now() / 1000;
    if (claims.iss !== `${url.origin}/auth/v1` || ![claims.aud].flat().includes('authenticated')
      || typeof claims.exp !== 'number' || claims.exp <= now
      || (claims.nbf !== undefined && (typeof claims.nbf !== 'number' || claims.nbf > now))
      || typeof claims.sub !== 'string' || !/^[0-9a-f-]{36}$/i.test(claims.sub)) throw new Error('Invalid token');
    return claims;
  };
}
