"""Pages and API of the demo pod."""

import logging

from django.http import HttpResponse, JsonResponse
from infinitestack_app import IdentityError, identity_from_headers

from .messages import message

log = logging.getLogger("django_demo_pod")

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Django Demo Pod</title>
<style>body{font-family:system-ui,sans-serif;margin:24px;color:#1f2937}
section{margin:16px 0;padding:12px 16px;border:1px solid #e5e7eb;border-radius:8px}
.error{color:#b91c1c}</style></head><body>
<h1>Django Demo Pod</h1>
<section><h2>Who am I</h2><pre id="me">...</pre></section>
<section><h2>An error the app handles</h2><button id="fail">Call /fail</button> <span id="err" class="error"></span></section>
<script>
// Relative URLs: the page is <base path>/, so "me" is <base path>/me, wherever the IS serves it.
async function call(path) {
  const r = await fetch(path, { headers: { "Accept": "application/json" } });
  const body = await r.json();
  if (!r.ok) throw new Error(body.message);   // already in the user's language
  return body;
}
call("me").then(j => me.textContent = JSON.stringify(j, null, 2)).catch(e => me.textContent = e.message);
fail.onclick = () => call("fail").catch(e => err.textContent = e.message);
</script></body></html>"""


def index(request):
    return HttpResponse(PAGE)


def status(request):
    return HttpResponse("<p>Django Demo Pod is running.</p>")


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
