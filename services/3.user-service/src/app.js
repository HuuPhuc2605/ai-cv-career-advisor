const express = require('express');
const cors = require('cors');
const { loadEnv } = require('./config/env');
const { createSupabase } = require('./config/supabase');
const { createVerifier } = require('./utils/jwt.utils');
const { createUserRepository } = require('./repositories/user.repository');
const { createAuthService } = require('./services/auth.service');
const { createAuthController } = require('./controllers/auth.controller');
const { createAuthRoutes } = require('./routes/auth.routes');
const errorHandler = require('./middlewares/errorHandler');
const { createAdminRepository } = require('./repositories/admin.repository');
const { createAdminRoutes } = require('./routes/admin.routes');
const requestId = require('./middlewares/requestId');

function createApp({ config = loadEnv(), supabase = createSupabase(config), verifyJwt = createVerifier(config) } = {}) {
  const users = createUserRepository(supabase);
  const admin = createAdminRepository(supabase);
  const auth = createAuthService(supabase, users, verifyJwt, admin.access);
  const app = express();
  app.disable('x-powered-by');
  app.use(requestId);
  app.use(cors({
    origin: (origin, callback) => callback(null, !origin || config.origins.includes(origin)),
    credentials: true, methods: ['GET', 'POST', 'PUT', 'OPTIONS'],
    allowedHeaders: ['Content-Type', 'Authorization', 'X-CSRF-Protection', 'X-Request-Id'],
  }));
  app.use(['/auth', '/admin'], (_req, res, next) => { res.set('Cache-Control', 'no-store'); next(); });
  app.use(['/auth', '/admin'], (req, res, next) => {
    if (req.headers.origin && !config.origins.includes(req.headers.origin)) return res.status(403).json({ error: 'Origin không được phép.' });
    if (!['GET', 'HEAD', 'OPTIONS'].includes(req.method) && req.get('X-CSRF-Protection') !== '1') {
      return res.status(403).json({ error: 'Thiếu header chống CSRF.' });
    }
    next();
  });
  app.use(express.json({ limit: '16kb', strict: true }));
  app.get('/health', (_req, res) => res.json({ status: 'ok', service: 'user-service' }));
  app.use('/auth', createAuthRoutes(createAuthController(auth, users, config), config));
  app.use('/admin', createAdminRoutes(auth, admin, verifyJwt));
  app.use((_req, res) => res.status(404).json({ error: 'API không tồn tại.' }));
  app.use(errorHandler);
  return app;
}
module.exports = { createApp };
