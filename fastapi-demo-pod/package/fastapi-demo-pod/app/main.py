"""FastAPI Agent Pod: the patterns every pod follows, in one small app.

- routes written from "/": the IS launcher mounts the app under its base path (root_path);
- the page uses relative URLs, so it works under /api/plugins/<id>/ wherever the IS serves it;
- who is calling comes only from X-IS-Identity (infinitestack_app, shipped by the IS);
- errors are logged to stdout with context (lslog) and answered in the person's language.
"""

import asyncio
import html
import logging
import sys
from pathlib import Path

from fastapi import Depends, FastAPI, Request, WebSocket
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from infinitestack_app import Identity, IdentityError, identity_from_headers

from messages import language, message

logging.basicConfig(stream=sys.stdout, level=logging.INFO,
                    format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
log = logging.getLogger("fastapi_demo_pod")

app = FastAPI(title="FastAPI Demo Pod")

# The logo and the animation, at <base path>/assets/ (everything the app serves lives in app/).
app.mount("/assets", StaticFiles(directory=Path(__file__).parent / "static"), name="assets")


class AppError(Exception):
    """A failure the person should see: a stable code, a message key and an HTTP status."""

    def __init__(self, code, key, status):
        super().__init__(code)
        self.code, self.key, self.status = code, key, status


@app.exception_handler(AppError)
async def app_error(request: Request, exc: AppError):
    return JSONResponse({"code": exc.code, "message": message(request.headers.get("accept-language"), exc.key)},
                        status_code=exc.status)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    # Never a stack trace or an internal message to the browser; all of it to the log.
    log.exception("Unhandled error | method: %s | path: %s", request.method, request.url.path)
    return JSONResponse({"code": "INTERNAL_ERROR",
                         "message": message(request.headers.get("accept-language"), "unexpected")},
                        status_code=500)


PAGE = """<!doctype html><html lang="{{lang}}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{{title}}</title>
<style>
  :root { --bg: #0b1020; --text: #e5e7eb; --muted: #9ca3af; --card: #111827; --error: #f87171; }
  body { margin: 0; min-height: 100vh; background: var(--bg); color: var(--text);
         font-family: system-ui, sans-serif; display: flex; flex-direction: column; align-items: center; }
  header { padding: 40px 16px 8px; text-align: center; }
  header img { width: min(438px, 80vw); height: auto; }
  header p { color: var(--muted); margin: 12px 0 0; }
  main { padding: 24px 16px 48px; display: flex; flex-direction: column; align-items: center; gap: 16px; }
  main > img { width: min(640px, 92vw); height: auto; border-radius: 12px; box-shadow: 0 10px 40px rgba(0,0,0,.5); margin-bottom: 8px; }
  section { background: var(--card); border-radius: 8px; padding: 12px 16px; width: min(640px, 92vw); box-sizing: border-box; }
  section h2 { font-size: 14px; color: var(--muted); margin: 0 0 8px; }
  pre { margin: 0; white-space: pre-wrap; } .error { color: var(--error); }
  input, button { font: inherit; }
</style></head><body>
<header>
  <img src="assets/infinitestack-logo.svg" alt="InfiniteStack">
  <p>{{subtitle}}</p>
</header>
<main>
  <img src="assets/animation.gif" alt="{{animation_alt}}">
  <section><h2>{{who_am_i}}</h2><pre id="me">...</pre></section>
  <section><h2>{{sse}}</h2><pre id="sse"></pre></section>
  <section><h2>{{ws_echo}}</h2><input id="msg" value="hello"> <button id="send">{{send}}</button><pre id="ws"></pre></section>
  <section><h2>{{handled_error}}</h2><button id="fail">{{call_fail}}</button> <span id="err" class="error"></span></section>
</main>
<script>
// The page is <base path>/: relative URLs resolve under the prefix the IS serves the app at.
async function call(path) {
  const r = await fetch(path, { headers: { "Accept": "application/json" } });
  const body = await r.json();
  if (!r.ok) throw new Error(body.message);   // already in the person's language
  return body;
}
call("me").then(j => me.textContent = JSON.stringify(j, null, 2)).catch(e => { me.textContent = e.message; me.className = "error"; });
const es = new EventSource("events");
es.onmessage = e => { sse.textContent += e.data + "\\n"; };
const wsUrl = new URL("ws", location.href);
wsUrl.protocol = location.protocol === "https:" ? "wss:" : "ws:";
const ws = new WebSocket(wsUrl);
ws.onmessage = e => { document.getElementById("ws").textContent += e.data + "\\n"; };
send.onclick = () => ws.send(msg.value);
fail.onclick = () => call("fail").catch(e => err.textContent = e.message);
</script></body></html>"""

PAGE_KEYS = ("title", "subtitle", "animation_alt", "who_am_i", "sse", "ws_echo", "send", "handled_error", "call_fail")


def page(accept_language):
    """The page with its text in the person's language."""
    text = PAGE.replace("{{lang}}", language(accept_language))
    for key in PAGE_KEYS:
        text = text.replace("{{" + key + "}}", html.escape(message(accept_language, key)))
    return text


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return page(request.headers.get("accept-language"))


@app.get("/status", response_class=HTMLResponse)
def status():
    return "<p>FastAPI Demo Pod is running.</p>"


def signed_in(request: Request) -> Identity:
    """The person or service calling, from X-IS-Identity; 401 in their language otherwise."""
    try:
        return identity_from_headers(request.headers)
    except IdentityError as e:
        log.warning("Request without a valid X-IS-Identity | path: %s | error: %s", request.url.path, e)
        raise AppError("UNAUTHORIZED", "unauthorized", 401)


@app.get("/me")
def me(user: Identity = Depends(signed_in)):
    return {"user_id": user.user_id, "username": user.username, "role": user.role,
            "principal_type": user.principal_type}


@app.get("/fail")
def fail(user: Identity = Depends(signed_in)):
    """A failure handled the way every pod should: logged with context, answered in the person's language."""
    try:
        raise TimeoutError("upstream service did not answer")
    except TimeoutError:
        log.exception("Could not load the report | user: %s", user.username)
        raise AppError("REPORT_UNAVAILABLE", "report_unavailable", 503)


@app.get("/events")
async def events(user: Identity = Depends(signed_in)):
    async def stream():
        for i in range(1, 6):
            yield f"data: tick {i}\n\n"
            await asyncio.sleep(1)
    return StreamingResponse(stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})


@app.websocket("/ws")
async def echo(websocket: WebSocket):
    try:
        name = identity_from_headers(websocket.headers).username
    except IdentityError as e:
        log.warning("WebSocket without a valid X-IS-Identity | error: %s", e)
        await websocket.close(code=1008)
        return
    await websocket.accept()
    try:
        while True:
            text = await websocket.receive_text()
            await websocket.send_text(f"{name}: {text}")
    except Exception:
        log.info("WebSocket closed | user: %s", name)
