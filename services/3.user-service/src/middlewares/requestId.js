const { randomUUID } = require('node:crypto');

function validUuid(value) {
  return typeof value === 'string'
    && /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value);
}

function requestId(req, res, next) {
  const value = validUuid(req.get('X-Request-Id')) ? req.get('X-Request-Id') : randomUUID();
  req.requestId = value;
  res.set('X-Request-Id', value);
  next();
}

module.exports = requestId;
