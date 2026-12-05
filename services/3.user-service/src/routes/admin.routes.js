const express = require('express');
const rateLimit = require('express-rate-limit');
const { body, param, query } = require('express-validator');
const validate = require('../middlewares/validateRequest');
const AppError = require('../utils/httpError');

function createAdminRoutes(auth, admin, verifyJwt) {
  const router = express.Router();
  // Bounded online gate: signed JWT + User-owner RPC, without another GoTrue round trip.
  router.get('/access', (req, res, next) => {
    const token = /^Bearer\s+(\S+)$/i.exec(req.headers.authorization || '')?.[1];
    if (!token) return next(new AppError(401, 'Vui lòng đăng nhập.'));
    Promise.resolve(verifyJwt(token)).then(claims => { req.adminSubject = claims.sub; req.adminToken = token; next(); }, next);
  }, rateLimit({ windowMs: 60000, limit: 600, keyGenerator: req => req.adminSubject, standardHeaders: true, legacyHeaders: false }),
  (req, res, next) => admin.access(req.adminToken).then(value => res.json(value), next));
  router.use(rateLimit({ windowMs: 60000, limit: 120, standardHeaders: true, legacyHeaders: false }));
  router.use((req, _res, next) => {
    req.adminToken = /^Bearer\s+(\S+)$/i.exec(req.headers.authorization || '')?.[1];
    if (!req.adminToken) return next(new AppError(401, 'Vui lòng đăng nhập.'));
    auth.current(req.adminToken).then(() => next(), next);
  });
  const run = (name, args) => (req, res, next) => admin.operation(req.adminToken, name, args(req)).then(value => res.json(value), next);
  router.get('/users', [query('q').optional().isString().isLength({ max: 120 }), query('page').optional().isInt({ min: 1, max: 10000 }),
    query('limit').optional().isInt({ min: 1, max: 50 })], validate, run('list', req => req.query));
  router.put('/users/:id', [param('id').isUUID(), body('role').isIn(['user', 'admin']), body('blocked').isBoolean({ strict: true }),
    body('expectedVersion').isInt({ min: 0 }), body('reason').isString().trim().isLength({ min: 1, max: 300 })], validate,
    run('update', req => ({ ...req.body, userId: req.params.id })));
  router.get('/user/stats', run('stats', () => ({})));
  router.get('/user/audit', [query('before').optional().matches(/^[0-9]{1,19}$/).bail().custom(value => BigInt(value) > 0n && BigInt(value) <= 9223372036854775807n), query('limit').optional().isInt({ min: 1, max: 50 })], validate,
    run('audit', req => req.query));
  return router;
}
module.exports = { createAdminRoutes };
