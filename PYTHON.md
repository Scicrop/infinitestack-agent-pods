# Agent Pod em Python

**Estado: suportado.** Testado na instância e num host de apps Kubernetes, com FastAPI e com Django.
Exemplos: [`fastapi-demo-pod/`](fastapi-demo-pod/) e [`django-demo-pod/`](django-demo-pod/).

Este documento cobre só o que é específico de Python. As regras de todo pod estão em
[POD_CONTRACT.md](POD_CONTRACT.md). O guia detalhado de Python do agent-apps (SDK, SSE, WebSocket,
wheels) é o
[HOW_TO_CREATE_PYTHON_AGENT_APPS.md](https://github.com/Scicrop/infinitestack-agent-apps/blob/main/HOW_TO_CREATE_PYTHON_AGENT_APPS.md).

---

## 1. As três peças do host, em Python

| Peça | Em Python |
|---|---|
| launcher | `is_app_host.py`, do IS: importa o objeto ASGI de `python.entrypoint`, monta no prefixo, serve com **uvicorn** em `IS_APP_BIND:IS_APP_PORT`, responde `api/runtime-health` e `_is/metrics`, vigia o RSS |
| prefixo | o launcher passa `/api/plugins/<id>` como `root_path` do ASGI; o caminho chega inteiro e o framework roteia sem o prefixo |
| SDK | `infinitestack_app`, do IS, copiado junto com o launcher: `is_user`, `require_roles`, `identity_from_headers`, `ISClient`. **Não** vai no `requirements.txt` |

---

## 2. Manifest

```json
"runtime": "python",
"python": { "entrypoint": "main:app" },
"resources": { "max_heap_mb": 256 }
```

| Campo | Valor |
|---|---|
| `python.entrypoint` | `módulo:atributo`, relativo a `app/`; `main:app` é a variável `app` de `app/main.py`; `web:app` aceita `app/web/__init__.py` |
| `python.requirements` | opcional; padrão `app/requirements.txt` |

---

## 3. Frameworks

| Framework | `python.entrypoint` | Requisitos | Observação |
|---|---|---|---|
| **FastAPI** | `main:app` | `fastapi>=0.109`, `uvicorn`; `websockets` se usar WebSocket | Starlette 0.35+ roteia pelo `root_path`; abaixo disso as rotas dão 404 |
| **Django 4.2+** | `<projeto>.asgi:application` | `django`, `uvicorn` | o `root_path` vira o `SCRIPT_NAME`; ver a [seção 4](#4-django) |
| Starlette, Litestar, Quart | o objeto ASGI | o framework e `uvicorn` | como o FastAPI |
| Flask e outros WSGI | `main:asgi_app`, com `asgi_app = WsgiToAsgi(app)` | `asgiref`, `uvicorn` | **não testado**; sem WebSocket |

Um app que hoje sobe com `uvicorn.run(...)` dentro de `if __name__ == "__main__"` não precisa mudar:
o launcher importa o módulo e não executa esse bloco.

---

## 4. Django

O que muda no `settings.py` de um projeto Django para virar pod (exemplo completo em
[`django-demo-pod/`](django-demo-pod/package/django-demo-pod/app/demo_site/settings.py)):

| Configuração | Valor | Por quê |
|---|---|---|
| `ALLOWED_HOSTS` | `["*"]` | só o IS alcança o app: 127.0.0.1 na instância, o runner no cluster; o IS confere o Host do navegador |
| `SECRET_KEY` | do ambiente, ou uma por subida | não há sessão que sobreviva a um reinício |
| `DEBUG` | `False` | sempre |
| `INSTALLED_APPS` | sem `admin`, `auth` e `sessions` | o IS é dono de quem entra |
| `DATABASES` | `{}` se o app não usa banco | num host de apps não há credencial de banco |
| `LOGGING` | handler para stdout, inclusive o logger `django` | com `DEBUG = False`, o Django **não** loga erro no console por padrão, e um 500 some sem rastro |

---

## 5. Dependências

- `app/requirements.txt` com `uvicorn`, só com o que o código importa. Para ver o que ele importa:
  `grep -rhoE "^(import|from) [a-z_]+" --include=*.py app/ | awk '{print $2}' | sort -u`.
- **Na instância:** o IS cria um ambiente por versão com `pip install -r`. Sem internet, use
  `app/wheels/` (`--no-index`).
- **No host de apps:** o IS resolve as dependências para Linux x86_64 e Python 3.11 com
  `--only-binary=:all:`, sem rodar nada no cluster. Pacote sem wheel vai em `app/wheels/`.
- `xgboost` para Linux puxa ~200 MB de biblioteca CUDA: use `xgboost-cpu`, que tem o mesmo import.
- Imagem base: `infinitestack-pyapp-base` (Python 3.11 slim, Debian 12, uid 10001).

---

## 6. Erros e idioma

Os dois exemplos mostram o padrão do [contrato](POD_CONTRACT.md#12-logs-e-erros):

- `logging` para stdout, com contexto, e `log.exception(...)` para levar o stack trace;
- uma exceção de domínio (`AppError(code, key, status)`) e um tratador que responde
  `{"code", "message"}` no idioma do `Accept-Language`;
- um tratador global (`@app.exception_handler(Exception)` no FastAPI, `LOGGING` no Django) para o
  inesperado, sem detalhe interno na resposta;
- as mensagens em `messages.py`, por idioma (`pt`, `en`).

---

## 7. Testar com o launcher do IS

```sh
H=<infinitestack-back>/src/main/resources/python-app-host
python3.11 -m venv /tmp/pod-venv && /tmp/pod-venv/bin/pip install -r <pod>/package/<id>/app/requirements.txt
env PYTHONPATH=$H IS_PYTHON_ENTRYPOINT=main:app IS_PLUGIN_INSTALL_PATH=$PWD/<pod>/package/<id> \
    IS_PLUGIN_BASE_PATH=/api/plugins/<id> IS_PLUGIN_ID=<id> IS_APP_PORT=18800 IS_APP_MAX_MEMORY_MB=256 \
    /tmp/pod-venv/bin/python -u $H/is_app_host.py
```

Abra `http://127.0.0.1:18800/api/plugins/<id>/`. Sem `IS_APP_IDENTITY_KEY`, as rotas com identidade
usam o usuário de `APP_DEV_USER` ([seção 9](#9-identidade-dentro-e-fora-do-is)). Para testar a
conferência do token, gere um com uma chave de teste em `IS_APP_IDENTITY_KEY`, ou faça override da
dependência no `TestClient` (FastAPI).

---

## 8. Erros comuns

| Mensagem | Causa |
|---|---|
| `Missing required package entry: app/requirements.txt` | sem `requirements.txt`, ou em outro caminho sem `python.requirements` |
| `python.entrypoint names the module X, but the package has neither app/X.py nor app/X/__init__.py` | o módulo do `entrypoint` não está em `app/` |
| `pip could not install app/requirements.txt` | requisito sem wheel para Python 3.11, ou instância sem internet e sem `app/wheels/` |
| `app/requirements.txt must include uvicorn` | o launcher serve com uvicorn |
| rotas dão 404 com o prefixo certo | FastAPI anterior a 0.109 |
| WebSocket fecha na hora com 1006 | falta `websockets` no `requirements.txt` |
| Django responde 400 Bad Request | `ALLOWED_HOSTS` sem o Host que o runner usa |

---

## 9. Identidade dentro e fora do IS

O SDK `infinitestack_app` só existe dentro do IS: o launcher o põe no caminho do Python. Fora dele (os
ambientes do time), o `import` falha. Este módulo, copiado para o app (por exemplo `app/identity.py`,
ou dentro do pacote do projeto Django), aplica a regra de
[HOW_TO_PORT_AN_EXISTING_APP.md](HOW_TO_PORT_AN_EXISTING_APP.md#5-identidade-no-is-e-fora-dele) e
funciona nos dois lugares:

```python
"""Who is calling, inside the InfiniteStack and outside it (HOW_TO_PORT_AN_EXISTING_APP.md, section 5).

Inside the IS (IS_APP_IDENTITY_KEY is always set there): the signed X-IS-Identity, through the SDK
the IS ships with its launcher. Outside it (dev, staging, test), the user in APP_DEV_USER, only
when it is set; otherwise nobody.
"""

import os
from types import SimpleNamespace

try:  # infinitestack_app comes with the IS launcher; it is not installed outside the IS
    from infinitestack_app import IdentityError, identity_from_headers
except ImportError:
    identity_from_headers = None

    class IdentityError(Exception):
        """No valid caller: answer 401."""


def current_identity(headers):
    """The caller (user_id, username, role, principal_type), or IdentityError."""
    if os.environ.get("IS_APP_IDENTITY_KEY"):
        if identity_from_headers is None:
            raise IdentityError("IS_APP_IDENTITY_KEY is set but the IS SDK is not on the path")
        return identity_from_headers(headers)
    user = os.environ.get("APP_DEV_USER")
    if user:
        return SimpleNamespace(user_id=user, username=user, role=os.environ.get("APP_DEV_ROLE", "USER"),
                               principal_type="user")
    raise IdentityError("outside the IS and APP_DEV_USER is not set")
```

Como o FastAPI e o Django o usam está em [HOW_TO_PORT_FASTAPI.md](HOW_TO_PORT_FASTAPI.md) e
[HOW_TO_PORT_DJANGO.md](HOW_TO_PORT_DJANGO.md).
