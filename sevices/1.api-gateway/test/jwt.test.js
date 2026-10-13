import { test } from 'node:test';
import assert from 'node:assert/strict';
import { generateKeyPairSync, sign } from 'node:crypto';
import { createVerifier } from '../src/jwt.js';

test('JWKS verification rejects expiry, wrong audience and signature tampering', async () => {
  const { privateKey, publicKey } = generateKeyPairSync('ec', { namedCurve: 'P-256' });
  const origin = 'https://synthetic.supabase.co';
  const encode = (value) => Buffer.from(JSON.stringify(value)).toString('base64url');
  const token = (claims) => {
    const content = encode({ alg: 'ES256', kid: 'fake' }) + '.' + encode(claims);
    return content + '.' + sign('sha256', Buffer.from(content), { key: privateKey, dsaEncoding: 'ieee-p1363' }).toString('base64url');
  };
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => new Response(JSON.stringify({ keys: [{ ...publicKey.export({ format: 'jwk' }), kid: 'fake', alg: 'ES256' }] }));
  try {
    const verifier = createVerifier(origin);
    const claims = { sub: 'c39959b2-29ea-4c50-b39e-2a8e9294d765', iss: origin + '/auth/v1', aud: 'authenticated', exp: Date.now() / 1000 + 300 };
    assert.equal((await verifier(token(claims))).sub, claims.sub);
    await assert.rejects(verifier(token({ ...claims, exp: 1 })));
    await assert.rejects(verifier(token({ ...claims, aud: 'other' })));
    const valid = token(claims);
    await assert.rejects(verifier(valid.slice(0, -5) + 'AAAAA'));
  } finally { globalThis.fetch = originalFetch; }
});
