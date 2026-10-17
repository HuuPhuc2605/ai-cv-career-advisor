import http from 'node:http';
import { pathToFileURL } from 'node:url';
import { existsSync } from 'node:fs';
import { createVerifier, IdentityUnavailable } from './jwt.js';

const hopHeaders = new Set(['connection', 'keep-alive', 'proxy-authenticate',
  'proxy-authorization', 'te', 'trailer', 'transfer-encoding', 'upgrade']);

export function createGateway({ userPort = 3001, parserPort = 8001, workflowPort = 8002, matcherPort = 8005, advisorPort = 8003,
  userHost = '127.0.0.1', parserHost = '127.0.0.1', workflowHost = '127.0.0.1', matcherHost = '127.0.0.1', advisorHost = '127.0.0.1',
  origins = ['http://127.0.0.1:5173', 'http://localhost:5173'], verifyJwt } = {}) {
  return http.createServer(async (req, res) => {
    const fail = (status, message) => {
      if (res.headersSent) { res.destroy(); return; }
      res.writeHead(status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
      res.end(JSON.stringify({ error: message }));
    };
    const pathname = new URL(req.url, 'http://localhost').pathname;
    if (req.headers.origin && !origins.includes(req.headers.origin)) return fail(403, 'Origin không được phép.');
    if (pathname === '/health' && req.method === 'GET') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      return res.end(JSON.stringify({ status: 'ok', service: 'api-gateway' }));
    }
    let port, path, host;
    if (/^\/auth\/(?:login|logout|session|refresh|verify|register(?:\/(?:verify|resend))?|password\/(?:forgot|reset)|profile(?:\/(?:password|consent))?)$/.test(pathname)) { port = userPort; path = req.url; }
    else if (/^\/api\/documents(?:\/[A-Za-z0-9_-]+)?$/.test(pathname)
      && ((pathname === '/api/documents' && req.method === 'POST') || req.method === 'GET')) {
      port = parserPort; path = req.url.replace(/^\/api/, '');
    } else if (/^\/api\/workflows(?:\/[A-Za-z0-9_-]+(?:\/(?:history|retry|cancel))?)?$/.test(pathname)
      && ['GET', 'POST'].includes(req.method)) {
      port = workflowPort; path = req.url.replace(/^\/api/, '/internal');
    } else if (/^\/api\/documents\/(?:[A-Za-z0-9_-]+\/extractions(?:\/[A-Za-z0-9_-]+)?|revisions\/[A-Za-z0-9_-]+)$/.test(pathname) && req.method === 'GET') {
      port = parserPort; path = req.url.replace(/^\/api/, '');
    } else if (/^\/api\/documents\/(?:[A-Za-z0-9_-]+\/revisions|revisions\/[A-Za-z0-9_-]+\/confirm)$/.test(pathname)
      && req.method === 'POST') {
      port = parserPort; path = req.url.replace(/^\/api/, '');
    } else if ((pathname === '/api/careers' || /^\/api\/matches(?:\/[A-Za-z0-9_-]+(?:\/history)?)?$/.test(pathname)) && req.method === 'GET') {
      port = matcherPort; path = req.url.replace(/^\/api/, '');
    } else if ((pathname === '/api/chat/contexts' && req.method === 'GET')
      || (pathname === '/api/chat/sessions' && ['GET', 'POST'].includes(req.method))
      || (/^\/api\/chat\/sessions\/[0-9a-f-]{36}$/.test(pathname) && ['GET', 'DELETE'].includes(req.method))
      || (/^\/api\/chat\/sessions\/[0-9a-f-]{36}\/messages$/.test(pathname) && req.method === 'POST')) {
      port = advisorPort; path = req.url.replace(/^\/api/, '');
    } else if ((/^\/api\/github\/(?:status|repositories|jobs)$/.test(pathname) && req.method === 'GET')
      || (/^\/api\/github\/(?:link|callback|jobs)$/.test(pathname) && req.method === 'POST')
      || (pathname === '/api/github/connection' && req.method === 'DELETE')
      || (/^\/api\/github\/jobs\/[0-9a-f-]{36}$/.test(pathname) && ['GET', 'DELETE'].includes(req.method))
      || (/^\/api\/github\/jobs\/[0-9a-f-]{36}\/(?:retry|preview|generate)$/.test(pathname) && req.method === 'POST')) {
      port = advisorPort; path = req.url.replace(/^\/api/, '');
    } else return fail(404, 'API không tồn tại.');
    if (pathname.startsWith('/api/') && !/^Bearer \S+$/.test(req.headers.authorization || ''))
      return fail(401, 'Vui lòng đăng nhập.');
    if (pathname.startsWith('/api/')) {
      if (!verifyJwt) return fail(503, 'Xác thực Gateway chưa được cấu hình.');
      try { await verifyJwt(req.headers.authorization.slice(7)); }
      catch (error) { return error instanceof IdentityUnavailable ? fail(503, 'Dịch vụ xác thực chưa sẵn sàng.') : fail(401, 'Phiên không hợp lệ hoặc hết hạn.'); }
    }
    const limit = pathname === '/api/documents' ? 10 * 1024 * 1024
      : /^\/api\/documents\/[A-Za-z0-9_-]+\/revisions$/.test(pathname) ? 1024 * 1024 : 64 * 1024;
    if (Number(req.headers['content-length']) > limit) return fail(413, 'Tệp hoặc yêu cầu quá lớn.');
    const headers = Object.fromEntries(Object.entries(req.headers)
      .filter(([name]) => !hopHeaders.has(name) && !['host', 'forwarded', 'x-forwarded-for', 'x-forwarded-host', 'x-forwarded-proto'].includes(name)));
    host = port === advisorPort ? advisorHost : port === userPort ? userHost : port === parserPort ? parserHost : port === matcherPort ? matcherHost : workflowHost;
    headers.host = `${host}:${port}`;
    const upstream = http.request({ hostname: host, port, path, method: req.method, headers }, (reply) => {
      if (res.writableEnded) { reply.destroy(); return; }
      res.writeHead(reply.statusCode, { ...Object.fromEntries(Object.entries(reply.headers)
        .filter(([name]) => !hopHeaders.has(name))), 'cache-control': 'no-store' });
      reply.on('error', () => res.destroy());
      reply.pipe(res);
    });
    upstream.setTimeout(90000, () => { fail(504, 'Backend hết thời gian phản hồi.'); upstream.destroy(); });
    upstream.on('error', () => { if (!res.writableEnded) fail(502, 'Backend chưa sẵn sàng.'); });
    let size = 0;
    req.on('data', (chunk) => { size += chunk.length; if (size > limit) { fail(413, 'Tệp hoặc yêu cầu quá lớn.'); req.unpipe(upstream); upstream.destroy(); req.resume(); } });
    req.on('aborted', () => upstream.destroy());
    res.on('close', () => { if (!res.writableFinished) upstream.destroy(); });
    req.pipe(upstream);
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (existsSync('.env')) process.loadEnvFile('.env');
  const server = createGateway({
    verifyJwt: createVerifier(process.env.SUPABASE_URL),
    userPort: Number(process.env.USER_SERVICE_PORT || 3001),
    parserPort: Number(process.env.PARSER_SERVICE_PORT || 8001),
    workflowPort: Number(process.env.WORKFLOW_SERVICE_PORT || 8002),
    matcherPort: Number(process.env.MATCHER_SERVICE_PORT || 8005),
    advisorPort: Number(process.env.ADVISOR_SERVICE_PORT || 8003),
    userHost: process.env.USER_SERVICE_HOST || '127.0.0.1',
    parserHost: process.env.PARSER_SERVICE_HOST || '127.0.0.1',
    workflowHost: process.env.WORKFLOW_SERVICE_HOST || '127.0.0.1',
    matcherHost: process.env.MATCHER_SERVICE_HOST || '127.0.0.1',
    advisorHost: process.env.ADVISOR_SERVICE_HOST || '127.0.0.1',
    origins: (process.env.ALLOWED_ORIGINS || 'http://127.0.0.1:5173,http://localhost:5173').split(',').map((item) => item.trim()),
  });
  server.listen(Number(process.env.PORT || 3000), process.env.HOST || '127.0.0.1', () => console.log('API Gateway ready.'));
}
