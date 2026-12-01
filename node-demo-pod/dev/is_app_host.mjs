// Reference launcher for the planned Node runtime of the IS (NODE.md). It does for a Node pod what
// is_app_host.py does for a Python one:
//  - imports the app named by node.entrypoint ("server.js#app": the file, relative to app/, and the
//    export, an Express or Fastify app or any (req, res) handler);
//  - serves it on IS_APP_BIND:IS_APP_PORT;
//  - answers <base path>/api/runtime-health and <base path>/_is/metrics itself, never the app;
//  - stops the process when its real memory (RSS) passes IS_APP_MAX_MEMORY_MB (checked every 5 s):
//    --max-old-space-size limits only the V8 heap, not the process.
import http from "node:http";
import path from "node:path";
import { pathToFileURL } from "node:url";

const env = process.env;
const installPath = env.IS_PLUGIN_INSTALL_PATH;
const base = (env.IS_PLUGIN_BASE_PATH || "").replace(/\/+$/, "");
const [file, exportName = "default"] = (env.IS_NODE_ENTRYPOINT || "server.js#app").split("#");
const capMb = Number(env.IS_APP_MAX_MEMORY_MB || 0);
const CHECK_MS = 5000;
const STOP_GRACE_MS = 15000;

const startedAt = Date.now();
let lastSample = { at: startedAt, cpu: process.cpuUsage() };
let millicores = null;

const mb = (bytes) => Math.round(bytes / 1048576 * 10) / 10;
const metrics = () => {
  const usage = process.memoryUsage();
  const cpu = process.cpuUsage();
  return {
    rss_mb: mb(usage.rss),
    heap_used_mb: mb(usage.heapUsed),
    cpu_millicores: millicores,
    cpu_seconds: Math.round((cpu.user + cpu.system) / 1e4) / 100,
    uptime_seconds: Math.floor((Date.now() - startedAt) / 1000),
    max_rss_mb: capMb > 0 ? capMb : null,
    pid: process.pid,
  };
};

setInterval(() => {
  const now = Date.now();
  const cpu = process.cpuUsage(lastSample.cpu);
  millicores = Math.round((cpu.user + cpu.system) / 1000 / (now - lastSample.at) * 1000 * 10) / 10;
  lastSample = { at: now, cpu: process.cpuUsage() };
  const rss = mb(process.memoryUsage().rss);
  if (capMb > 0 && rss > capMb) {
    console.log(`[is-app-host] memory ${rss} MB over the cap of ${capMb} MB: stopping the app`);
    process.kill(process.pid, "SIGTERM");
    setTimeout(() => process.exit(137), STOP_GRACE_MS).unref();
  }
}, CHECK_MS).unref();

const module = await import(pathToFileURL(path.join(installPath, "app", file)).href);
const app = module[exportName];
if (typeof app !== "function") {
  throw new Error(`node.entrypoint ${file}#${exportName} is not an app or a (req, res) handler`);
}

const json = (res, status, body) => {
  const payload = JSON.stringify(body);
  res.writeHead(status, { "Content-Type": "application/json", "Content-Length": Buffer.byteLength(payload) });
  res.end(payload);
};

const server = http.createServer((req, res) => {
  const pathname = new URL(req.url, "http://pod").pathname;
  if (req.method === "GET" && pathname === `${base}/api/runtime-health`) return json(res, 200, { status: "UP" });
  if (req.method === "GET" && pathname === `${base}/_is/metrics`) return json(res, 200, metrics());
  app(req, res);
});

server.listen(Number(env.IS_APP_PORT), env.IS_APP_BIND || "127.0.0.1", () => {
  console.log(`[is-app-host] ${file}#${exportName} on ${env.IS_APP_BIND || "127.0.0.1"}:${env.IS_APP_PORT}${base}/`);
});
process.on("SIGTERM", () => server.close(() => process.exit(0)));
