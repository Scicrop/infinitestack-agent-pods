"""X-IS-Identity for an app the customer deploys (runtime "external", EXTERNAL.md section 5).

The IS signs every request it forwards with a key of this app: a JWT HS256 that lives 60 seconds,
issued by "infinitestack" for this app (aud = plugin_id). Whoever reaches the app's own URL without
going through the IS has no valid token and gets 401.

Standard library only: copy this file into the app. Environment:

    IS_APP_IDENTITY_KEY    the key the IS showed at install (base64url); without it nothing is checked
    IS_PLUGIN_ID           the plugin_id, the token's audience; required with the key
    IS_IDENTITY_REQUIRED   "1" in the production image: without the key the app does not start,
                           instead of going live open
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import time

HEADER = b"x-is-identity"
ISSUER = "infinitestack"
LEEWAY_SECONDS = 5
OPEN_PATHS = ("/health",)

log = logging.getLogger("is_identity")

MESSAGES = {
    "pt": "Abra este app pelo InfiniteStack.",
    "en": "Open this app through InfiniteStack.",
}


class IdentityError(Exception):
    """The token is missing or does not hold."""


def _b64decode(segment):
    return base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4))


def verify(token, key, app_id, now=None):
    """Checks signature, issuer, audience and expiry; returns the claims.

    :param key: the raw key (bytes), IS_APP_IDENTITY_KEY decoded
    :param app_id: the expected audience, the plugin_id
    :raises IdentityError: on any failure
    """
    if not token:
        raise IdentityError("missing X-IS-Identity")
    parts = token.split(".")
    if len(parts) != 3:
        raise IdentityError("malformed token")
    header_b64, payload_b64, signature_b64 = parts
    try:
        header = json.loads(_b64decode(header_b64))
        claims = json.loads(_b64decode(payload_b64))
        signature = _b64decode(signature_b64)
    except (ValueError, TypeError):
        raise IdentityError("malformed token")
    if not isinstance(header, dict) or header.get("alg") != "HS256" or not isinstance(claims, dict):
        raise IdentityError("unexpected algorithm")
    expected = hmac.new(key, (header_b64 + "." + payload_b64).encode("ascii"), hashlib.sha256).digest()
    if not hmac.compare_digest(expected, signature):
        raise IdentityError("bad signature")
    if claims.get("iss") != ISSUER:
        raise IdentityError("unexpected issuer")
    if claims.get("aud") != app_id:
        raise IdentityError("token issued for another app")
    current = time.time() if now is None else now
    expires = claims.get("exp")
    if not isinstance(expires, (int, float)) or current > expires + LEEWAY_SECONDS:
        raise IdentityError("token expired")
    return claims


def load_settings(environ=None):
    """(key, app_id) from the environment; key is None when nothing is checked.

    :raises RuntimeError: IS_IDENTITY_REQUIRED without the key, or the key without IS_PLUGIN_ID
    """
    env = os.environ if environ is None else environ
    encoded = (env.get("IS_APP_IDENTITY_KEY") or "").strip()
    app_id = (env.get("IS_PLUGIN_ID") or "").strip()
    required = (env.get("IS_IDENTITY_REQUIRED") or "").strip().lower() in ("1", "true", "yes")
    if not encoded:
        if required:
            raise RuntimeError("IS_IDENTITY_REQUIRED is set and IS_APP_IDENTITY_KEY is missing: "
                               "the app does not start without checking who is calling")
        return None, app_id
    if not app_id:
        raise RuntimeError("IS_PLUGIN_ID is required with IS_APP_IDENTITY_KEY: it is the token's audience")
    try:
        key = _b64decode(encoded)
    except ValueError:
        raise RuntimeError("IS_APP_IDENTITY_KEY is not base64url")
    if len(key) < 32:
        raise RuntimeError("IS_APP_IDENTITY_KEY is shorter than 32 bytes: use the key the IS showed at install")
    return key, app_id


def identity(request):
    """The claims of the caller (sub, username, role, principal_type), or None when nothing is checked."""
    return request.scope.get("is_identity")


def _language(headers):
    accept = dict(headers).get(b"accept-language", b"").decode("latin-1").lower()
    return "pt" if accept.startswith("pt") else "en"


class IdentityMiddleware:
    """ASGI middleware: 401 (HTTP) or close 1008 (WebSocket) without a valid X-IS-Identity.

    With key None it lets everything through: the developer's machine without the key. Paths in
    open_paths (relative to the prefix) are not checked, for the cluster's probes.
    """

    def __init__(self, app, key, app_id, open_paths=OPEN_PATHS):
        self.app = app
        self.key = key
        self.app_id = app_id
        self.open_paths = tuple(open_paths)

    async def __call__(self, scope, receive, send):
        if self.key is None or scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        root = scope.get("root_path", "")
        if root and path.startswith(root):
            path = path[len(root):] or "/"
        if path in self.open_paths:
            await self.app(scope, receive, send)
            return
        token = dict(scope.get("headers") or []).get(HEADER, b"").decode("latin-1")
        try:
            claims = verify(token, self.key, self.app_id)
        except IdentityError as e:
            log.warning("Request without a valid X-IS-Identity | path: %s | error: %s", path, e)
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008})
                return
            body = json.dumps({"code": "IDENTITY_REQUIRED",
                               "message": MESSAGES[_language(scope.get("headers") or [])]}).encode("utf-8")
            await send({"type": "http.response.start", "status": 401,
                        "headers": [(b"content-type", b"application/json"),
                                    (b"content-length", str(len(body)).encode("ascii"))]})
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(dict(scope, is_identity=claims), receive, send)
