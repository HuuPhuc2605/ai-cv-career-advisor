const { createApp } = require('./app');
const { loadEnv } = require('./config/env');
const logger = require('./utils/logger');
const config = loadEnv();
const server = createApp({ config }).listen(config.port, () => logger.info(`user-service listening on port ${config.port}`));
for (const signal of ['SIGINT', 'SIGTERM']) {
  process.once(signal, () => server.close(() => process.exit(0)));
}
