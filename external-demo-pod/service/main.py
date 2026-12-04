"""External app example (runtime "external", EXTERNAL.md): the customer deploys it with their own
pipeline, the IS reaches it at <url>/api/plugins/external-demo-pod/ and signs who is calling.

    uvicorn main:app --app-dir service --port 8000

- the prefix comes from IS_PLUGIN_BASE_PATH (root_path); pages use relative URLs;
- who is calling comes only from X-IS-Identity, checked by is_identity.py;
- /health stays open for the cluster's probes and says whether the identity is checked.
"""

import logging
import os

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse

from is_identity import IdentityMiddleware, identity, load_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("external-demo-pod")

PAGE = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>External Demo Pod</title></head>
<body>
<h1>External Demo Pod</h1>
<p>Signed in as: <strong id="who">...</strong></p>
<script>
fetch("api/me").then(r => r.json()).then(me => {
  document.getElementById("who").textContent = me.username || "(identity not checked)";
});
</script>
</body>
</html>
"""


def create_app(environ=None):
    """The app, configured from the environment; raises when IS_IDENTITY_REQUIRED has no key."""
    env = os.environ if environ is None else environ
    key, app_id = load_settings(env)
    if key is None:
        log.warning("Identity check OFF: IS_APP_IDENTITY_KEY is not set, whoever reaches the app gets in. "
                    "Set it (and IS_IDENTITY_REQUIRED=1) where the app is deployed.")
    prefix = (env.get("IS_PLUGIN_BASE_PATH") or "").strip().rstrip("/")
    # FastAPI's root_path, not uvicorn's --root-path: the IS forwards the path with the prefix, and
    # uvicorn's option expects a proxy that strips it (every route would answer 404). FastAPI warns
    # that the parameter is deprecated; it still routes by it (Starlette get_route_path).
    app = FastAPI(title="External Demo Pod", root_path=prefix)
    app.add_middleware(IdentityMiddleware, key=key, app_id=app_id)

    @app.get("/health")
    def health():
        return {"status": "ok", "identity": "on" if key is not None else "off"}

    @app.get("/", response_class=HTMLResponse)
    def index():
        return PAGE

    @app.get("/api/me")
    def me(request: Request):
        claims = identity(request) or {}
        return {"username": claims.get("username"), "role": claims.get("role"),
                "principal_type": claims.get("principal_type")}

    return app


app = create_app()
