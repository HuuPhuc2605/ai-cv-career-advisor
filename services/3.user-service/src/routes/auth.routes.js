const express = require('express');
const { body } = require('express-validator');
const rateLimit = require('express-rate-limit');
const validate = require('../middlewares/validateRequest');

function createAuthRoutes(controller, config) {
  const router = express.Router();
  const limiter = rateLimit({ windowMs: 60000, limit: config.rateLimit, standardHeaders: true, legacyHeaders: false, message: { error: 'Quá nhiều yêu cầu. Vui lòng thử lại sau.' } });
  const email = () => body('email').isString().trim().isEmail().isLength({ max: 254 });
  const password = (field) => body(field).isString().isLength({ min: 8, max: 128 });
  const otp = () => body('otp').isString().matches(/^[0-9]{6,10}$/);
  const fullName = () => body('fullName').isString().trim().isLength({ min: 1, max: 120 });
  const avatarData = () => body('avatarData').isString().isLength({ min: 1, max: 33000 }).matches(/^data:image\/(?:jpeg|png);base64,[A-Za-z0-9+/]+={0,2}$/);
  router.use(limiter);
  router.post('/register', [email(), password('password'), fullName()], validate, controller.register);
  router.post('/register/verify', [email(), otp()], validate, controller.verifyRegister);
  router.post('/register/resend', [email()], validate, controller.resend);
  router.post('/login', [email(), body('password').isString().isLength({ min: 1, max: 128 })], validate, controller.login);
  router.post('/password/forgot', [email()], validate, controller.forgot);
  router.post('/password/reset', [email(), otp(), password('newPassword')], validate, controller.reset);
  router.post('/refresh', controller.refresh);
  router.post('/session', controller.refresh);
  router.post('/logout', controller.logout);
  router.post('/verify', controller.verify);
  router.get('/profile', controller.profile);
  router.put('/profile', [fullName()], validate, controller.updateProfile);
  router.put('/profile/password', [body('currentPassword').isString().isLength({ min: 1, max: 128 }), password('newPassword')], validate, controller.changePassword);
  router.get('/profile/consent', controller.consent);
  router.put('/profile/consent', [body('granted').custom((value) => typeof value === 'boolean')], validate, controller.consent);
  router.put('/profile/avatar', [avatarData()], validate, controller.updateAvatar);
  return router;
}
module.exports = { createAuthRoutes };
