"""Settings of an Agent Pod in Django: no database, no admin, no sessions.

The IS authenticates every request and signs who is calling (X-IS-Identity), so the app keeps no
users of its own. Everything secret comes from the environment the IS sets; nothing is written to
disk (on an app host the root file system is read-only, except /tmp).
"""

import os
import secrets

# No session or signed cookie outlives a restart, so a key per start is enough when none is set.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(50)
DEBUG = False

# Reachable only through the IS proxy: from 127.0.0.1 on the IS itself, from the runner (the
# cluster Service name) on an app host. The IS checks the browser's Host.
ALLOWED_HOSTS = ["*"]

ROOT_URLCONF = "demo_site.urls"
INSTALLED_APPS = []
MIDDLEWARE = ["django.middleware.common.CommonMiddleware"]
DATABASES = {}
USE_TZ = True

# Errors go to stdout, which is what `iscli -c "lslog -app <id>"` shows. Django's default only
# logs to the console with DEBUG on: without this, a 500 in production leaves no trace.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s [%(name)s] %(message)s"}},
    "handlers": {"stdout": {"class": "logging.StreamHandler", "stream": "ext://sys.stdout", "formatter": "plain"}},
    "root": {"handlers": ["stdout"], "level": "INFO"},
    "loggers": {"django": {"handlers": ["stdout"], "level": "INFO", "propagate": False}},
}
