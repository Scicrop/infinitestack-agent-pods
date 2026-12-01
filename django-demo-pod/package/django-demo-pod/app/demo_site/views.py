"""Pages and API of the demo pod."""

import html
import logging
import mimetypes
from pathlib import Path

from django.http import FileResponse, HttpResponse, JsonResponse
from infinitestack_app import IdentityError, identity_from_headers

from .messages import language, message

log = logging.getLogger("django_demo_pod")

# The logo and the animation. Django serves no static files with DEBUG off, and a pod has no web
# server in front of it: this view serves app/static/ and nothing outside it.
STATIC_DIR = (Path(__file__).resolve().parent.parent / "static").resolve()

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
  main > img { width: min(400px, 92vw); height: auto; border-radius: 12px; box-shadow: 0 10px 40px rgba(0,0,0,.5); margin-bottom: 8px; }
  section { background: var(--card); border-radius: 8px; padding: 12px 16px; width: min(560px, 92vw); box-sizing: border-box; }
  section h2 { font-size: 14px; color: var(--muted); margin: 0 0 8px; }
  pre { margin: 0; white-space: pre-wrap; } .error { color: var(--error); } button { font: inherit; }
</style></head><body>
<header>
  <img src="assets/infinitestack-logo.svg" alt="InfiniteStack">
  <p>{{subtitle}}</p>
</header>
<main>
  <img src="assets/animation.gif" alt="{{animation_alt}}">
  <section><h2>{{who_am_i}}</h2><pre id="me">...</pre></section>
  <section><h2>{{handled_error}}</h2><button id="fail">{{call_fail}}</button> <span id="err" class="error"></span></section>
</main>
<script>
// Relative URLs: the page is <base path>/, so "me" is <base path>/me, wherever the IS serves it.
async function call(path) {
  const r = await fetch(path, { headers: { "Accept": "application/json" } });
  const body = await r.json();
  if (!r.ok) throw new Error(body.message);   // already in the person's language
  return body;
}
call("me").then(j => me.textContent = JSON.stringify(j, null, 2)).catch(e => { me.textContent = e.message; me.className = "error"; });
fail.onclick = () => call("fail").catch(e => err.textContent = e.message);
</script></body></html>"""

PAGE_KEYS = ("title", "subtitle", "animation_alt", "who_am_i", "handled_error", "call_fail")


def index(request):
    text = PAGE.replace("{{lang}}", language(request))
    for key in PAGE_KEYS:
        text = text.replace("{{" + key + "}}", html.escape(message(request, key)))
    return HttpResponse(text)


def status(request):
    return HttpResponse("<p>Django Demo Pod is running.</p>")


def asset(request, name):
    path = (STATIC_DIR / name).resolve()
    if path.parent != STATIC_DIR or not path.is_file():
        return JsonResponse({"code": "NOT_FOUND", "message": message(request, "not_found")}, status=404)
    response = FileResponse(path.open("rb"), content_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream")
    response["Cache-Control"] = "max-age=3600"
    return response


def me(request):
    try:
        user = identity_from_headers(request.headers)
    except IdentityError as e:
        log.warning("Request without a valid X-IS-Identity | path: %s | error: %s", request.path, e)
        return JsonResponse({"code": "UNAUTHORIZED", "message": message(request, "unauthorized")}, status=401)
    return JsonResponse({"user_id": user.user_id, "username": user.username, "role": user.role,
                         "principal_type": user.principal_type})


def fail(request):
    """A failure handled the way every pod should: logged with context, answered in the user's language."""
    try:
        raise RuntimeError("upstream service did not answer")
    except RuntimeError:
        log.exception("Could not load the report | path: %s", request.path)
        return JsonResponse({"code": "REPORT_UNAVAILABLE", "message": message(request, "report_unavailable")},
                            status=503)
