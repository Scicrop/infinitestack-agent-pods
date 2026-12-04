"""Makes an X-IS-Identity token like the IS does, to test the app on the developer's machine.

    python tools/token_dev.py --new-key                      # a test key, for IS_APP_IDENTITY_KEY
    python tools/token_dev.py --user maria --role USER       # a token with IS_APP_IDENTITY_KEY
    python tools/token_dev.py --user maria --ttl 28800       # 8 h, for a header extension in the browser

Only for local tests, with a test key. The production key comes from the IS, goes straight to
where the app runs and is never used here.
"""

import argparse
import base64
import hashlib
import hmac
import json
import os
import secrets
import sys
import time
import uuid


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def sign(key, app_id, user=None, role="USER", principal_type="user", ttl=60, now=None):
    """A token with the claims the IS puts in X-IS-Identity."""
    issued = int(time.time() if now is None else now)
    claims = {"iss": "infinitestack", "aud": app_id}
    if user:
        claims["sub"] = user
        claims["username"] = user
    claims.update({"role": role, "principal_type": principal_type, "iat": issued, "exp": issued + ttl,
                   "jti": str(uuid.uuid4())})
    header = b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload = b64(json.dumps(claims, separators=(",", ":")).encode("utf-8"))
    signature = hmac.new(key, (header + "." + payload).encode("ascii"), hashlib.sha256).digest()
    return header + "." + payload + "." + b64(signature)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--new-key", action="store_true", help="print a new test key and exit")
    parser.add_argument("--key", help="base64url key (default: IS_APP_IDENTITY_KEY)")
    parser.add_argument("--app", help="plugin_id, the audience (default: IS_PLUGIN_ID)")
    parser.add_argument("--user", default="dev@example.local")
    parser.add_argument("--role", default="USER", choices=["ADMIN", "SCICROP", "USER", "SERVICE", "ANONYMOUS"])
    parser.add_argument("--ttl", type=int, default=60, help="seconds of life (the IS uses 60)")
    args = parser.parse_args(argv)

    if args.new_key:
        print(b64(secrets.token_bytes(32)))
        return 0
    encoded = args.key or os.environ.get("IS_APP_IDENTITY_KEY")
    app_id = args.app or os.environ.get("IS_PLUGIN_ID")
    if not encoded or not app_id:
        print("error: set IS_APP_IDENTITY_KEY and IS_PLUGIN_ID, or pass --key and --app", file=sys.stderr)
        return 2
    key = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
    principal = "anonymous" if args.role == "ANONYMOUS" else "service" if args.role == "SERVICE" else "user"
    print(sign(key, app_id, None if principal == "anonymous" else args.user, args.role, principal, args.ttl))
    return 0


if __name__ == "__main__":
    sys.exit(main())
