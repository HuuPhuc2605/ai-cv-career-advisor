const AppError = require('./httpError');

function createVerifier(config, suppliedJwks) {
  let setup;
  return async (token) => {
    if (!setup) setup = import('jose').then(({ createRemoteJWKSet, jwtVerify }) => ({
      jwtVerify, jwks: suppliedJwks || createRemoteJWKSet(new URL(config.jwksUrl), { timeoutDuration: config.timeoutMs }),
    }));
    const { jwtVerify, jwks } = await setup;
    try {
      const { payload } = await jwtVerify(token, jwks, { issuer: config.issuer, audience: 'authenticated', algorithms: ['ES256', 'RS256'], requiredClaims: ['exp', 'iat', 'sub', 'session_id'] });
      if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(payload.sub) || payload.role !== 'authenticated') throw new Error('Invalid subject');
      return payload;
    } catch (error) {
      if (error.code === 'ERR_JWKS_TIMEOUT' || error instanceof TypeError) throw new AppError(503, 'Không thể kiểm tra phiên lúc này.');
      throw new AppError(401, 'Access token không hợp lệ hoặc hết hạn.');
    }
  };
}
module.exports = { createVerifier };
