"""FastAPI Agent Pod: the patterns every pod follows, in one small app.

- routes written from "/": the IS launcher mounts the app under its base path (root_path);
- the page uses relative URLs, so it works under /api/plugins/<id>/ wherever the IS serves it;
- who is calling comes only from X-IS-Identity (infinitestack_app, shipped by the IS);
- errors are logged to stdout with context (lslog) and answered in the person's language.
"""

import asyncio
import logging
import sys

from fastapi import Depends, FastAPI, Request, WebSocket
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from infinitestack_app import Identity, IdentityError, identity_from_headers

from messages import message

logging.basicConfig(stream=sys.stdout, level=logging.INFO,
                    format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
log = logging.getLogger("fastapi_demo_pod")

app = FastAPI(title="FastAPI Demo Pod")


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


PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>FastAPI Demo Pod</title>
<style>body{font-family:system-ui,sans-serif;margin:24px;color:#1f2937}
section{margin:16px 0;padding:12px 16px;border:1px solid #e5e7eb;border-radius:8px}.error{color:#b91c1c}</style></head><body>
<h1>FastAPI Demo Pod</h1>
<section><h2>Who am I</h2><pre id="me">...</pre></section>
<section><h2>Server-sent events</h2><pre id="sse"></pre></section>
<section><h2>WebSocket echo</h2><input id="msg" value="hello"> <button id="send">Send</button><pre id="ws"></pre></section>
<section><h2>An error the app handles</h2><button id="fail">Call /fail</button> <span id="err" class="error"></span></section>
<script>
// The page is <base path>/: relative URLs resolve under the prefix the IS serves the app at.
async function call(path) {
  const r = await fetch(path, { headers: { "Accept": "application/json" } });
  const body = await r.json();
  if (!r.ok) throw new Error(body.message);   // already in the person's language
  return body;
}
call("me").then(j => me.textContent = JSON.stringify(j, null, 2)).catch(e => me.textContent = e.message);
const es = new EventSource("events");
es.onmessage = e => { sse.textContent += e.data + "\\n"; };
const wsUrl = new URL("ws", location.href);
wsUrl.protocol = location.protocol === "https:" ? "wss:" : "ws:";
const ws = new WebSocket(wsUrl);
ws.onmessage = e => { document.getElementById("ws").textContent += e.data + "\\n"; };
send.onclick = () => ws.send(msg.value);
fail.onclick = () => call("fail").catch(e => err.textContent = e.message);
</script></body></html>"""


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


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
