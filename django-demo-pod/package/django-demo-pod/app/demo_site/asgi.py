"""ASGI entry point the IS launcher imports (python.entrypoint "demo_site.asgi:application").

The launcher passes the app's base path (/api/plugins/<id>) as the ASGI root_path, which Django
uses as SCRIPT_NAME: urls.py is written from "/" and reverse() / redirects come out with the prefix.
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "demo_site.settings")

application = get_asgi_application()
