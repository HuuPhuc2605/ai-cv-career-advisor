const logger = require('../utils/logger');

function errorHandler(error, _req, res, _next) {
  const status = error.statusCode || error.status || 500;
  if (status >= 500) logger.error({ message: 'User service request failed', status });
  const message = status === 500 ? 'Lỗi máy chủ.' : error.type === 'entity.parse.failed' ? 'JSON không hợp lệ.' : error.type === 'entity.too.large' ? 'Yêu cầu quá lớn.' : error.message;
  res.status(status).json({ error: message });
}
module.exports = errorHandler;
