import http from "node:http";
import { randomUUID } from "node:crypto";
import { performance } from "node:perf_hooks";
import { pathToFileURL } from "node:url";
import { existsSync } from "node:fs";
import { createVerifier, IdentityUnavailable } from "./jwt.js";

const hopHeaders = new Set(["connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer", "transfer-encoding", "upgrade"]);

export function createGateway({
  userPort = 3001,
  parserPort = 8001,
  workflowPort = 8002,
  matcherPort = 8005,
  advisorPort = 8003,
  builderPort = 8007,
  userHost = "127.0.0.1",
  parserHost = "127.0.0.1",
  workflowHost = "127.0.0.1",
  matcherHost = "127.0.0.1",
  advisorHost = "127.0.0.1",
  builderHost = "127.0.0.1",
  origins = ["http://127.0.0.1:5173", "http://localhost:5173"],
  verifyJwt,
  checkAccess,
} = {}) {
  const accessFor =
    checkAccess ||
    (async (token) => {
      const reply = await fetch(`http://${userHost}:${userPort}/admin/access`, {
        headers: { Authorization: `Bearer ${token}` },
        signal: AbortSignal.timeout(5000),
        redirect: "error",
      });
      if (reply.status === 403) return { blocked: true, role: "user" };
      if (reply.status === 401) return { invalid: true };
      if (!reply.ok) throw new Error("Account unavailable");
      const access = await reply.json();
      if (typeof access.blocked !== "boolean" || !["admin", "user"].includes(access.role)) throw new Error("Invalid account status");
      return access;
    });
  return http.createServer(async (req, res) => {
    const started = performance.now();
    let timingLogged = false;
    const requestId = typeof req.headers["x-request-id"] === "string" && /^[0-9a-f-]{36}$/i.test(req.headers["x-request-id"]) ? req.headers["x-request-id"] : randomUUID();
    const pathname = new URL(req.url, "http://localhost").pathname;
    const workflowId = typeof req.headers["x-cv-workflow-id"] === "string" && /^[0-9a-f-]{36}$/i.test(req.headers["x-cv-workflow-id"]) ? req.headers["x-cv-workflow-id"] : "";
    const logTiming = (status, upstreamDurationMs) => {
      if (timingLogged) return;
      timingLogged = true;
      const upstream = upstreamDurationMs === undefined ? "" : ` upstream_duration_ms=${upstreamDurationMs.toFixed(2)}`;
      console.info(
        `request_timing service=api-gateway route=${pathname} method=${req.method} status=${status}` +
          ` request_id=${requestId} workflow_id=${workflowId} duration_ms=${(performance.now() - started).toFixed(2)}${upstream}`,
      );
    };
    const contractGroup = (pathname) => pathname.startsWith("/api/") || pathname.startsWith("/auth/");
    const sendJson = (status, body, extraHeaders = {}) => {
      if (res.headersSent) {
        res.destroy();
        return;
      }
      logTiming(status);
      res.writeHead(status, { "Content-Type": "application/json", "Cache-Control": "no-store", "X-Request-Id": requestId, ...extraHeaders });
      res.end(JSON.stringify(body));
    };
    const fail = (status, message, code = status >= 500 ? "DEPENDENCY_UNAVAILABLE" : "REQUEST_REJECTED", details = {}) => {
      if (res.headersSent) {
        res.destroy();
        return;
      }
      sendJson(status, { success: false, error: { code, message, details }, meta: { requestId, timestamp: new Date().toISOString(), version: 1 } });
    };
    if (req.headers.origin && !origins.includes(req.headers.origin)) return fail(403, "Origin không được phép.", "AUTH_ORIGIN_FORBIDDEN");
    if (pathname === "/health" && req.method === "GET") {
      return sendJson(200, { status: "ok", service: "api-gateway" });
    }
    let port, path, host;
    if (
      /^\/api\/admin\/(?:access|users(?:\/[0-9a-f-]{36})?|user\/(?:stats|audit))$/.test(pathname) &&
      (req.method === "GET" || (req.method === "PUT" && /^\/api\/admin\/users\/[0-9a-f-]{36}$/.test(pathname)))
    ) {
      port = userPort;
      path = req.url.replace(/^\/api/, "");
    } else if (
      /^\/api\/admin\/(?:catalog(?:\/[A-Za-z0-9_-]+(?:\/(?:approve|publish|withdraw))?)?|skills(?:\/[A-Za-z0-9_-]+)?|matcher\/(?:stats|audit))$/.test(pathname) &&
      ((req.method === "GET" && /^\/api\/admin\/(?:catalog|skills|matcher\/(?:stats|audit))$/.test(pathname)) ||
        (req.method === "POST" && /^\/api\/admin\/(?:catalog(?:\/[A-Za-z0-9_-]+\/(?:approve|publish|withdraw))?|skills)$/.test(pathname)) ||
        (req.method === "PUT" && /^\/api\/admin\/(?:catalog|skills)\/[A-Za-z0-9_-]+$/.test(pathname)))
    ) {
      port = matcherPort;
      path = req.url.replace(/^\/api/, "");
    } else if (/^\/api\/admin\/(?:parser|workflow|advisor)\/stats$/.test(pathname) && req.method === "GET") {
      port = pathname.includes("/parser/") ? parserPort : pathname.includes("/advisor/") ? advisorPort : workflowPort;
      path = req.url.replace(/^\/api/, port === workflowPort ? "/internal" : "");
    } else if (pathname === "/api/admin/overview" && req.method === "GET") {
      port = userPort;
      path = "/admin/access";
    } else if (/^\/auth\/(?:login|logout|session|refresh|verify|register(?:\/(?:verify|resend))?|password\/(?:forgot|reset)|profile(?:\/(?:password|consent|avatar))?)$/.test(pathname)) {
      port = userPort;
      path = req.url;
    } else if (
      /^\/api\/documents(?:\/[A-Za-z0-9_-]+)?$/.test(pathname) &&
      ((pathname === "/api/documents" && req.method === "POST") || req.method === "GET" || (pathname !== "/api/documents" && req.method === "DELETE"))
    ) {
      port = parserPort;
      path = req.url.replace(/^\/api/, "");
    } else if (/^\/api\/workflows(?:\/[A-Za-z0-9_-]+(?:\/(?:history|retry|cancel))?)?$/.test(pathname) && ["GET", "POST"].includes(req.method)) {
      port = workflowPort;
      path = req.url.replace(/^\/api/, "/internal");
    } else if (/^\/api\/documents\/(?:[A-Za-z0-9_-]+\/extractions(?:\/[A-Za-z0-9_-]+)?|revisions\/[A-Za-z0-9_-]+)$/.test(pathname) && req.method === "GET") {
      port = parserPort;
      path = req.url.replace(/^\/api/, "");
    } else if (/^\/api\/documents\/(?:[A-Za-z0-9_-]+\/revisions|revisions\/[A-Za-z0-9_-]+\/confirm)$/.test(pathname) && req.method === "POST") {
      port = parserPort;
      path = req.url.replace(/^\/api/, "");
    } else if ((pathname === "/api/careers" || /^\/api\/matches(?:\/[A-Za-z0-9_-]+(?:\/history)?)?$/.test(pathname)) && req.method === "GET") {
      port = matcherPort;
      path = req.url.replace(/^\/api/, "");
    } else if (
      (pathname === "/api/chat/contexts" && req.method === "GET") ||
      (pathname === "/api/chat/sessions" && ["GET", "POST"].includes(req.method)) ||
      (/^\/api\/chat\/sessions\/[0-9a-f-]{36}$/.test(pathname) && ["GET", "DELETE"].includes(req.method)) ||
      (/^\/api\/chat\/sessions\/[0-9a-f-]{36}\/(?:messages|transcriptions|speech)$/.test(pathname) && req.method === "POST")
    ) {
      port = advisorPort;
      path = req.url.replace(/^\/api/, "");
    } else if (
      (pathname === "/api/cv-builder/bootstrap" && req.method === "GET") ||
      (pathname === "/api/cv-builder/github-jobs" && req.method === "DELETE") ||
      (pathname === "/api/cv-builder/drafts" && ["GET", "POST"].includes(req.method)) ||
      (/^\/api\/cv-builder\/drafts\/[0-9a-f-]{36}$/.test(pathname) && ["GET", "PUT", "DELETE"].includes(req.method)) ||
      (/^\/api\/cv-builder\/drafts\/[0-9a-f-]{36}\/(?:preview|pdf-preview|generate|approve|export)$/.test(pathname) && req.method === "POST") ||
      (/^\/api\/cv-builder\/jobs\/[0-9a-f-]{36}(?:\/(?:pdf|status))?$/.test(pathname) && req.method === "GET") ||
      (/^\/api\/cv-builder\/deletions\/[0-9a-f-]{36}$/.test(pathname) && req.method === "GET")
    ) {
      port = builderPort;
      path = req.url.replace(/^\/api/, "");
    } else if (
      (/^\/api\/github\/(?:status|repositories|jobs)$/.test(pathname) && req.method === "GET") ||
      (/^\/api\/github\/(?:link|callback|jobs)$/.test(pathname) && req.method === "POST") ||
      (pathname === "/api/github/connection" && req.method === "DELETE") ||
      (/^\/api\/github\/jobs\/[0-9a-f-]{36}$/.test(pathname) && ["GET", "DELETE"].includes(req.method)) ||
      (/^\/api\/github\/jobs\/[0-9a-f-]{36}\/status$/.test(pathname) && req.method === "GET") ||
      (/^\/api\/github\/jobs\/[0-9a-f-]{36}\/(?:retry|preview|generate)$/.test(pathname) && req.method === "POST")
    ) {
      port = advisorPort;
      path = req.url.replace(/^\/api/, "");
    } else return fail(404, "API không tồn tại.", "ROUTE_NOT_FOUND");
    if (pathname.startsWith("/api/") && !/^Bearer \S+$/.test(req.headers.authorization || "")) return fail(401, "Vui lòng đăng nhập.", "AUTH_UNAUTHORIZED");
    if (pathname.startsWith("/api/")) {
      if (!verifyJwt) return fail(503, "Xác thực Gateway chưa được cấu hình.", "DEPENDENCY_AUTH_UNAVAILABLE");
      try {
        await verifyJwt(req.headers.authorization.slice(7));
      } catch (error) {
        return error instanceof IdentityUnavailable ? fail(503, "Dịch vụ xác thực chưa sẵn sàng.", "DEPENDENCY_AUTH_UNAVAILABLE") : fail(401, "Phiên không hợp lệ hoặc hết hạn.", "AUTH_UNAUTHORIZED");
      }
      let access;
      try {
        access = await accessFor(req.headers.authorization.slice(7));
      } catch {
        return fail(503, "Không kiểm tra được trạng thái tài khoản. Vui lòng thử lại.", "DEPENDENCY_ACCOUNT_UNAVAILABLE");
      }
      if (access.invalid) return fail(401, "Phiên không hợp lệ.", "AUTH_UNAUTHORIZED");
      if (access.blocked) return fail(403, "Tài khoản đã bị khóa.", "AUTH_ACCOUNT_BLOCKED");
      if (pathname.startsWith("/api/admin/") && pathname !== "/api/admin/access" && access.role !== "admin") return fail(403, "Bạn không có quyền quản trị.", "AUTH_FORBIDDEN");
      if (pathname.startsWith("/api/admin/") && !["GET", "HEAD"].includes(req.method) && req.headers["x-csrf-protection"] !== "1") return fail(403, "Thiếu header chống CSRF.", "AUTH_CSRF_REQUIRED");
      if (pathname === "/api/admin/overview") {
        const services = [
          ["user", userHost, userPort, "/health"],
          ["parser", parserHost, parserPort, "/ready"],
          ["workflow", workflowHost, workflowPort, "/actuator/health"],
          ["matcher", matcherHost, matcherPort, "/ready"],
          ["advisor", advisorHost, advisorPort, "/ready"],
        ];
        const statuses = await Promise.all(
          services.map(async ([name, target, targetPort, endpoint]) => {
            try {
              const reply = await fetch(`http://${target}:${targetPort}${endpoint}`, { signal: AbortSignal.timeout(3000), redirect: "error" });
              return { service: name, available: reply.ok };
            } catch {
              return { service: name, available: false };
            }
          }),
        );
        return sendJson(200, { services: statuses, checkedAt: new Date().toISOString() });
      }
    }
    const limit =
      pathname === "/api/documents"
        ? 10 * 1024 * 1024
        : /^\/api\/documents\/[A-Za-z0-9_-]+\/revisions$/.test(pathname)
          ? 1024 * 1024
          : // Recorded interview answers (<= 120 s of opus audio) are streamed to the advisor for transcription.
            /^\/api\/chat\/sessions\/[0-9a-f-]{36}\/transcriptions$/.test(pathname)
            ? 2 * 1024 * 1024
            : 64 * 1024;
    if (Number(req.headers["content-length"]) > limit) return fail(413, "Tệp hoặc yêu cầu quá lớn.", "VALIDATION_BODY_TOO_LARGE");
    const jsonBody =
      contractGroup(pathname) &&
      req.method !== "GET" &&
      req.method !== "HEAD" &&
      String(req.headers["content-type"] || "")
        .toLowerCase()
        .includes("application/json");
    let bufferedBody;
    if (jsonBody) {
      bufferedBody = await new Promise((resolve, reject) => {
        const chunks = [];
        let size = 0;
        req.on("data", (chunk) => {
          size += chunk.length;
          chunks.push(chunk);
        });
        req.on("end", () => resolve(Buffer.concat(chunks, size)));
        req.on("error", reject);
        req.on("aborted", () => reject(new Error("request aborted")));
      }).catch(() => null);
      if (bufferedBody === null) return fail(400, "Không đọc được JSON request.", "VALIDATION_INVALID_JSON");
      if (bufferedBody.length > limit) return fail(413, "Tệp hoặc yêu cầu quá lớn.", "VALIDATION_BODY_TOO_LARGE");
      if (bufferedBody.length) {
        try {
          const parsed = JSON.parse(bufferedBody.toString("utf8"));
          if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error("object required");
        } catch {
          return fail(422, "JSON request không hợp lệ.", "VALIDATION_INVALID_JSON");
        }
      }
    }
    const headers = Object.fromEntries(
      Object.entries(req.headers).filter(([name]) => !hopHeaders.has(name) && !["host", "forwarded", "x-forwarded-for", "x-forwarded-host", "x-forwarded-proto"].includes(name)),
    );
    host =
      port === builderPort ? builderHost : port === advisorPort ? advisorHost : port === userPort ? userHost : port === parserPort ? parserHost : port === matcherPort ? matcherHost : workflowHost;
    headers.host = `${host}:${port}`;
    headers["x-request-id"] = requestId;
    const upstreamStarted = performance.now();
    const upstream = http.request({ hostname: host, port, path, method: req.method, headers }, (reply) => {
      if (res.writableEnded) {
        reply.destroy();
        return;
      }
      const responseHeaders = { ...Object.fromEntries(Object.entries(reply.headers).filter(([name]) => !hopHeaders.has(name))), "cache-control": "no-store", "x-request-id": requestId };
      const contentType = String(reply.headers["content-type"] || "");
      if (contractGroup(pathname) && reply.statusCode >= 400 && contentType.includes("application/json")) {
        const chunks = [];
        let size = 0;
        reply.on("data", (chunk) => {
          size += chunk.length;
          if (size <= 256 * 1024) chunks.push(chunk);
        });
        reply.on("error", () => res.destroy());
        reply.on("end", () => {
          let upstreamBody = {};
          try {
            upstreamBody = JSON.parse(Buffer.concat(chunks).toString("utf8"));
          } catch {
            upstreamBody = {};
          }
          const rawError = upstreamBody.error;
          const nested = rawError && typeof rawError === "object" && !Array.isArray(rawError) ? rawError : {};
          const message =
            typeof nested.message === "string"
              ? nested.message
              : typeof rawError === "string"
                ? rawError
                : typeof upstreamBody.detail === "string"
                  ? upstreamBody.detail
                  : typeof upstreamBody.message === "string"
                    ? upstreamBody.message
                    : "Backend không thể hoàn tất yêu cầu.";
          const code = typeof nested.code === "string" ? nested.code : reply.statusCode >= 500 ? "DEPENDENCY_UPSTREAM_ERROR" : reply.statusCode === 409 ? "CONFLICT_UPSTREAM" : "REQUEST_REJECTED";
          const jsonHeaders = Object.fromEntries(Object.entries(responseHeaders).filter(([name]) => name !== "content-length"));
          sendJson(reply.statusCode, { success: false, error: { code, message, details: nested.details || {} }, meta: { requestId, timestamp: new Date().toISOString(), version: 1 } }, jsonHeaders);
        });
      } else {
        res.writeHead(reply.statusCode, responseHeaders);
        reply.on("error", () => res.destroy());
        reply.on("end", () => logTiming(reply.statusCode, performance.now() - upstreamStarted));
        reply.pipe(res);
      }
    });
    upstream.setTimeout(90000, () => {
      logTiming(504, performance.now() - upstreamStarted);
      fail(504, "Backend hết thời gian phản hồi.", "DEPENDENCY_TIMEOUT");
      upstream.destroy();
    });
    upstream.on("error", () => {
      if (!res.writableEnded) {
        logTiming(502, performance.now() - upstreamStarted);
        fail(502, "Backend chưa sẵn sàng.", "DEPENDENCY_UNAVAILABLE");
      }
    });
    let size = 0;
    req.on("data", (chunk) => {
      size += chunk.length;
      if (size > limit) {
        fail(413, "Tệp hoặc yêu cầu quá lớn.");
        req.unpipe(upstream);
        upstream.destroy();
        req.resume();
      }
    });
    req.on("aborted", () => upstream.destroy());
    res.on("close", () => {
      if (!res.writableFinished) upstream.destroy();
    });
    if (jsonBody) upstream.end(bufferedBody);
    else req.pipe(upstream);
  });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  if (existsSync(".env")) process.loadEnvFile(".env");
  const server = createGateway({
    verifyJwt: createVerifier(process.env.SUPABASE_URL),
    userPort: Number(process.env.USER_SERVICE_PORT || 3001),
    parserPort: Number(process.env.PARSER_SERVICE_PORT || 8001),
    workflowPort: Number(process.env.WORKFLOW_SERVICE_PORT || 8002),
    matcherPort: Number(process.env.MATCHER_SERVICE_PORT || 8005),
    advisorPort: Number(process.env.ADVISOR_SERVICE_PORT || 8003),
    builderPort: Number(process.env.CV_BUILDER_SERVICE_PORT || 8007),
    userHost: process.env.USER_SERVICE_HOST || "127.0.0.1",
    parserHost: process.env.PARSER_SERVICE_HOST || "127.0.0.1",
    workflowHost: process.env.WORKFLOW_SERVICE_HOST || "127.0.0.1",
    matcherHost: process.env.MATCHER_SERVICE_HOST || "127.0.0.1",
    advisorHost: process.env.ADVISOR_SERVICE_HOST || "127.0.0.1",
    builderHost: process.env.CV_BUILDER_SERVICE_HOST || "127.0.0.1",
    origins: (process.env.ALLOWED_ORIGINS || "http://127.0.0.1:5173,http://localhost:5173").split(",").map((item) => item.trim()),
  });
  server.listen(Number(process.env.PORT || 3000), process.env.HOST || "127.0.0.1", () => console.log("API Gateway ready."));
}
