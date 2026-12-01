// Node.js Agent Pod (NODE.md): an Express app the IS launcher imports ("server.js#app") and serves
// on IS_APP_PORT. Every route lives under the base path the IS serves the app at
// (IS_PLUGIN_BASE_PATH); the page uses relative URLs only.
import express from "express";
import { fileURLToPath } from "node:url";
import path from "node:path";

import { IdentityError, requireUser } from "./identity.js";
import { language, message } from "./messages.js";

const BASE = (process.env.IS_PLUGIN_BASE_PATH || "/api/plugins/node-demo-pod").replace(/\/+$/, "");
const STATIC_DIR = path.join(path.dirname(fileURLToPath(import.meta.url)), "static");

/** Errors to stdout (the pod log, `lslog -app <id>`), with context; never to the browser. */
const log = (level, text, err) => {
  const line = `${new Date().toISOString()} ${level} [node_demo_pod] ${text}`;
  if (err) console.error(line, err);   // err prints its type, message and stack
  else console.log(line);
};

/** A failure the person should see: a stable code, a message key, an HTTP status. */
class AppError extends Error {
  constructor(code, key, status) {
    super(code);
    Object.assign(this, { code, key, status });
  }
}

const escapeHtml = (s) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

const page = (req) => {
  const t = (key) => escapeHtml(message(req, key));
  return `<!doctype html>
<html lang="${language(req)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${t("title")}</title>
<style>
  :root { --bg: #0b1020; --text: #e5e7eb; --muted: #9ca3af; --card: #111827; --error: #f87171; }
  body { margin: 0; min-height: 100vh; background: var(--bg); color: var(--text);
         font-family: system-ui, sans-serif; display: flex; flex-direction: column; align-items: center; }
  header { padding: 40px 16px 8px; text-align: center; }
  header img { width: min(438px, 80vw); height: auto; }
  header p { color: var(--muted); margin: 12px 0 0; }
  main { padding: 24px 16px 48px; display: flex; flex-direction: column; align-items: center; gap: 24px; }
  main img { width: min(540px, 92vw); height: auto; border-radius: 12px; box-shadow: 0 10px 40px rgba(0,0,0,.5); }
  section { background: var(--card); border-radius: 8px; padding: 12px 16px; width: min(540px, 92vw); box-sizing: border-box; }
  section h2 { font-size: 14px; color: var(--muted); margin: 0 0 8px; }
  pre { margin: 0; white-space: pre-wrap; } .error { color: var(--error); }
</style>
</head>
<body>
<header>
  <img src="assets/infinitestack-logo.svg" alt="InfiniteStack">
  <p>${t("subtitle")}</p>
</header>
<main>
  <img src="assets/animation.gif" alt="${t("animation_alt")}">
  <section><h2>${t("who_am_i")}</h2><pre id="me">...</pre></section>
</main>
<script>
fetch("me", { headers: { "Accept": "application/json" } })
  .then(async r => { const body = await r.json(); if (!r.ok) throw new Error(body.message); return body; })
  .then(j => { document.getElementById("me").textContent = JSON.stringify(j, null, 2); })
  .catch(e => { const el = document.getElementById("me"); el.textContent = e.message; el.className = "error"; });
</script>
</body>
</html>`;
};

const router = express.Router({ strict: true });
router.use("/assets", express.static(STATIC_DIR, { maxAge: "1h", fallthrough: true }));
router.get("/", (req, res) => res.type("html").send(page(req)));
router.get("/status", (req, res) => res.type("html").send(`<p>Node Demo Pod is running.</p>`));
router.get("/me", requireUser, (req, res) => res.json(req.identity));

export const app = express();
app.disable("x-powered-by");
// Without strict routing Express takes "/x" and "/x/" as the same route, and the redirect below
// would answer the page itself (a redirect loop).
app.set("strict routing", true);
// The page is <base path>/, with the slash: relative URLs resolve under the prefix.
app.get(BASE, (req, res) => res.redirect(301, `${BASE}/`));
app.use(BASE, router);

app.use((req, res, next) => next(new AppError("NOT_FOUND", "not_found", 404)));

// Registered last: every error, logged with context and answered in the person's language.
app.use((err, req, res, next) => {
  if (err instanceof IdentityError) {
    log("WARN", `Request without a valid X-IS-Identity | path: ${req.originalUrl} | error: ${err.message}`);
    err = new AppError("UNAUTHORIZED", "unauthorized", 401);
  }
  if (!(err instanceof AppError)) {
    log("ERROR", `Unhandled error | method: ${req.method} | path: ${req.originalUrl}`, err);
    err = new AppError("INTERNAL_ERROR", "unexpected", 500);
  }
  res.status(err.status).json({ code: err.code, message: message(req, err.key) });
});
