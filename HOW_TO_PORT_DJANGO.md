# Levar um app Django existente para o IS

O que é específico de Django ao seguir o [HOW_TO_PORT_AN_EXISTING_APP.md](HOW_TO_PORT_AN_EXISTING_APP.md).
O runtime Python e as configurações que o IS exige de um projeto Django estão em
[PYTHON.md](PYTHON.md) (seção 4); o exemplo completo, em [`django-demo-pod/`](django-demo-pod/).

---

## 1. O que muda e o que não muda

| | Fora do IS | No IS |
|---|---|---|
| quem sobe | `python manage.py runserver`, ou o gunicorn/uvicorn de hoje | o launcher do IS importa `<projeto>.asgi_is:application` |
| configuração | `<projeto>/settings.py`, como hoje | `<projeto>/settings_is.py`: o `settings.py` mais o que o IS exige |
| prefixo | nenhum | o `root_path` vira o `SCRIPT_NAME` |
| estáticos | como hoje | servidos pelo próprio app, de `STATIC_ROOT` |

O `settings.py`, o `asgi.py`, o `wsgi.py` e o `manage.py` não mudam: o IS usa dois arquivos novos,
que só ele carrega.

---

## 2. As configurações do IS

`<projeto>/settings_is.py` parte das configurações de hoje e troca só o que a seção 4 do PYTHON.md
pede:

```python
"""Settings when the app runs in the InfiniteStack (PYTHON.md, section 4): the project's settings,
plus what the IS requires. Outside the IS, settings.py is used as always."""

import os
import secrets

from .settings import *  # noqa: F401,F403

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or secrets.token_urlsafe(50)
DEBUG = False
ALLOWED_HOSTS = ["*"]

# The IS owns who signs in: no admin, users or sessions of the app's own (messages needs sessions).
_REMOVED = ("django.contrib.admin", "django.contrib.auth", "django.contrib.sessions", "django.contrib.messages")
INSTALLED_APPS = [a for a in INSTALLED_APPS if a not in _REMOVED]  # noqa: F405
MIDDLEWARE = [m for m in MIDDLEWARE if not m.startswith(_REMOVED)]  # noqa: F405
for _engine in TEMPLATES:  # noqa: F405
    _options = _engine.setdefault("OPTIONS", {})
    _options["context_processors"] = [c for c in _options.get("context_processors", [])
                                      if not c.startswith(_REMOVED)]

# Only when the app uses no database in the IS (POD_CONTRACT.md, section 8).
DATABASES = {}

# Static files collected into the package (build-pod.sh) and served by the app itself (urls.py).
STATIC_ROOT = BASE_DIR / "staticfiles"  # noqa: F405
SERVE_STATIC_IN_APP = True

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s [%(name)s] %(message)s"}},
    "handlers": {"stdout": {"class": "logging.StreamHandler", "stream": "ext://sys.stdout", "formatter": "plain"}},
    "root": {"handlers": ["stdout"], "level": "INFO"},
    "loggers": {"django": {"handlers": ["stdout"], "level": "INFO", "propagate": False}},
}
```

Os `BASE_DIR` e `STATIC_URL` vêm do `settings.py`; o `STATIC_URL` precisa ser relativo (`"static/"`, o padrão do
`startproject`), para o Django pôr o prefixo nele.

No `urls.py`, a rota do admin passa a existir só quando o admin está instalado, isto é, fora do IS:

```python
from django.apps import apps

if apps.is_installed("django.contrib.admin"):
    urlpatterns.append(path("admin/", admin.site.urls))
```

`<projeto>/asgi_is.py` só aponta para essas configurações:

```python
"""ASGI entrypoint of the app in the InfiniteStack: settings_is, whatever the environment says."""

import os

from django.core.asgi import get_asgi_application

os.environ["DJANGO_SETTINGS_MODULE"] = "<projeto>.settings_is"
application = get_asgi_application()
```

---

## 3. Prefixo e estáticos

O launcher passa o prefixo como `root_path`, e o Django o usa como `SCRIPT_NAME`: `{% url %}`,
`reverse()`, `redirect()` e `{% static %}` (com `STATIC_URL` relativo) saem com o prefixo no IS e sem
ele fora. Troque nos templates todo caminho escrito à mão (`href="/relatorio"`,
`src="/static/x.js"`) por `{% url %}` ou `{% static %}`. No JS, URLs relativas (POD_CONTRACT.md,
seção 5).

Com `DEBUG = False` o Django não serve estáticos, e no pod não há servidor na frente dele. No
`urls.py` do projeto, uma rota que só existe quando `SERVE_STATIC_IN_APP` está ligado, isto é, só no
IS:

```python
from django.conf import settings
from django.urls import re_path
from django.views.static import serve

if getattr(settings, "SERVE_STATIC_IN_APP", False):
    urlpatterns += [re_path(r"^static/(?P<path>.*)$", serve, {"document_root": settings.STATIC_ROOT})]
```

Se o `STATIC_URL` de hoje não é `static/`, use o mesmo valor no padrão da rota.

---

## 4. Identidade

Copie o módulo de identidade de [PYTHON.md, seção 9](PYTHON.md#9-identidade-dentro-e-fora-do-is) para o
pacote do projeto (`<projeto>/identity.py`). Fora do IS, o app continua com o login de hoje, se tiver;
no IS, quem chama vem do `X-IS-Identity`. Um único ponto decide:

```python
import os

from .identity import IdentityError, current_identity


def caller(request):
    """Who is calling: X-IS-Identity inside the IS; outside it, the project's login as today
    (request.user) or, in a project without login, APP_DEV_USER. Raises IdentityError: answer 401."""
    if os.environ.get("IS_APP_IDENTITY_KEY") or not hasattr(request, "user"):
        return current_identity(request.headers)
    if not request.user.is_authenticated:
        raise IdentityError("not signed in")
    return request.user
```

As views que hoje usam `request.user` ou `@login_required` passam a usar `caller(request)` e a responder
401 no idioma da pessoa quando ele levanta `IdentityError` (PYTHON.md, seção 6). No IS não há
`request.user`: o `settings_is.py` tira o `auth`.

---

## 5. Configuração e dados

- Valores que mudam entre ambientes vêm do ambiente, com o valor de hoje como padrão, no
  `settings.py`. O `settings_is.py` herda isso.
- Arquivos que o app lê, a partir do `BASE_DIR`, dentro da pasta que vai para `app/`.
- `MEDIA_ROOT` e uploads: no IS, só `/tmp` é gravável e não sobrevive ao reinício do pod
  (POD_CONTRACT.md, seção 9). No `settings_is.py`, `MEDIA_ROOT = "/tmp/media"`, ou guarde no IS.
- Models e banco: no IS não há o banco de hoje. O app que precisa dele segue a seção 6 do
  [guia geral](HOW_TO_PORT_AN_EXISTING_APP.md#6-configuração-dados-e-disco).

---

## 6. Empacotar

No `infinitestack/build-pod.sh` ([HOW_TO_PORT_AN_EXISTING_APP.md, seção 3](HOW_TO_PORT_AN_EXISTING_APP.md#3-a-pasta-infinitestack-no-projeto)),
o `prepare_app` copia o projeto (a pasta do `manage.py`) para `app/`, junta os estáticos com as
configurações do IS e copia o `requirements.txt`. O `collectstatic` roda no ambiente Python de
desenvolvimento do time (`PYTHON`, com Django instalado):

```sh
prepare_app() {
    rsync -a --exclude __pycache__ --exclude .venv --exclude media --exclude db.sqlite3 \
        --exclude /build --exclude /infinitestack --exclude .git "$project/" "$package/app/"
    (cd "$package/app" && "${PYTHON:-python3}" manage.py collectstatic --noinput \
        --settings=<projeto>.settings_is >/dev/null)
    cp "$project/requirements.txt" "$package/app/requirements.txt"
}
```

No manifest, `"runtime": "python"` e `"python": { "entrypoint": "<projeto>.asgi_is:application" }`.
O `requirements.txt` precisa de `django` e de `uvicorn`; o resto está em
[PYTHON.md, seção 5](PYTHON.md#5-dependências).

---

## 7. Testar como o IS roda, sem o IS

Rode o pacote montado em `build/ispz/package/<id>` com o launcher do IS, como em
[PYTHON.md, seção 7](PYTHON.md#7-testar-com-o-launcher-do-is), com
`IS_PYTHON_ENTRYPOINT=<projeto>.asgi_is:application`. Abra `http://127.0.0.1:18800/api/plugins/<id>/`
e confira links, formulários e estáticos. Depois, `python manage.py runserver` de novo: o app continua
em `/`, com o login de sempre.

---

## 8. Problemas específicos

Os de Python estão em [PYTHON.md, seção 8](PYTHON.md#8-erros-comuns); os comuns, no
[guia geral](HOW_TO_PORT_AN_EXISTING_APP.md#10-problemas-comuns).

| Sintoma | Causa | Correção |
|---|---|---|
| `RuntimeError: Model class ... doesn't declare an explicit app_label` no IS | código do projeto usa models do `auth` ou do `sessions` (um *context processor*, um middleware, uma view) | tirar do caminho do IS, como na [seção 2](#2-as-configurações-do-is) |
| `LookupError: No installed app with label 'admin'` no IS | a rota `admin/` no `urls.py` | [seção 2](#2-as-configurações-do-is) |
| CSS e JS com 404 no IS | `STATIC_URL` absoluto, caminho escrito à mão ou falta da rota de estáticos | [seção 3](#3-prefixo-e-estáticos) |
| estáticos velhos no IS | o `collectstatic` não rodou no build | [seção 6](#6-empacotar) |
| formulário com POST recusado (403) só no IS | proteção CSRF do Django atrás do proxy do IS | caso ainda não testado: registre o sintoma e a origem do pedido no log |
