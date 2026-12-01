# Levar um app FastAPI existente para o IS

O que é específico de FastAPI (e de outro framework ASGI, como Starlette) ao seguir o
[HOW_TO_PORT_AN_EXISTING_APP.md](HOW_TO_PORT_AN_EXISTING_APP.md). O runtime Python está em
[PYTHON.md](PYTHON.md); o exemplo completo, em [`fastapi-demo-pod/`](fastapi-demo-pod/).

---

## 1. O que muda e o que não muda

| | Fora do IS | No IS |
|---|---|---|
| quem sobe | `uvicorn main:app --reload`, ou o `python main.py` de hoje | o launcher do IS importa `main:app` e o serve com uvicorn |
| prefixo | nenhum | o launcher passa `/api/plugins/<id>` como `root_path` |
| rotas | as de hoje | as mesmas: o FastAPI roteia sem o prefixo |

O bloco `if __name__ == "__main__": uvicorn.run(...)` fica como está: o launcher importa o módulo e
não o executa (PYTHON.md, seção 3).

---

## 2. Prefixo

As rotas não mudam: o FastAPI recebe o prefixo pelo `root_path` e roteia sem ele, e o
`app.mount("/static", StaticFiles(...))` funciona igual. O que muda é a página:

- **URLs relativas** no HTML e no JS (POD_CONTRACT.md, seção 5). Num app com muitas URLs absolutas:
  ```sh
  sed -i -E 's#(["`])/(static|api)/#\1\2/#g' static/*.html static/*.js
  ```
  Fora do IS a página está em `/`, e as URLs relativas resolvem do mesmo jeito.
- **Páginas em níveis diferentes** (`/relatorios/x`): sirva o HTML com `<base href>` montado a partir
  do `root_path`. Fora do IS o `root_path` é vazio e o `<base href>` vira `/`:

  ```python
  from fastapi import Request
  from fastapi.responses import HTMLResponse

  def page(request: Request, name: str):
      """The page with <base href> set to the prefix the app is served under (root_path)."""
      base = request.scope.get("root_path", "").rstrip("/") + "/"
      html = (STATIC_DIR / name).read_text(encoding="utf-8")
      return HTMLResponse(html.replace("<head>", f'<head>\n<base href="{base}">', 1))

  @app.get("/")
  def index(request: Request):
      return page(request, "index.html")
  ```

  `history.replaceState` com `location.pathname` continua certo, porque o caminho já tem o prefixo.

---

## 3. Identidade

Copie o módulo de identidade de [PYTHON.md, seção 9](PYTHON.md#9-identidade-dentro-e-fora-do-is) para o
app e use-o numa dependência:

```python
from fastapi import Depends, HTTPException, Request

from identity import IdentityError, current_identity


def signed_in(request: Request):
    """The caller: X-IS-Identity inside the IS, APP_DEV_USER outside it; 401 otherwise."""
    try:
        return current_identity(request.headers)
    except IdentityError as e:
        log.warning("Request without a valid caller | path: %s | error: %s", request.url.path, e)
        raise HTTPException(status_code=401)


@app.get("/relatorio")
def relatorio(user=Depends(signed_in)):
    ...
```

A resposta 401 no idioma da pessoa segue o padrão de [PYTHON.md, seção 6](PYTHON.md#6-erros-e-idioma)
(o `fastapi-demo-pod` usa um `AppError` com tratador). Um app que já tem login próprio mantém o login
fora do IS e usa o `signed_in` só quando `IS_APP_IDENTITY_KEY` estiver definida
([HOW_TO_PORT_AN_EXISTING_APP.md, seção 5](HOW_TO_PORT_AN_EXISTING_APP.md#5-identidade-no-is-e-fora-dele)).

---

## 4. Configuração e dados

O código acha os arquivos a partir dele mesmo, nunca do diretório de onde o processo subiu: no IS, o
launcher sobe com outro diretório de trabalho.

```python
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
# What the app reads: inside app/ in the package; where it is today, outside the IS.
DATA_DIR = next(p for p in (BASE_DIR / "dataset", BASE_DIR.parent / "dataset") if p.is_dir())
# Where the app writes: /tmp in the IS (the rest is read-only); today's folder outside it.
WORK_DIR = Path("/tmp") if os.environ.get("IS_PLUGIN_BASE_PATH") else BASE_DIR / "work"
```

`open("dados.csv")` e `pd.read_parquet("dataset/x.parquet")`, relativos ao diretório de trabalho,
funcionam na máquina do time e quebram no IS: passe a usar `DATA_DIR`.

---

## 5. Empacotar

No `infinitestack/build-pod.sh` ([HOW_TO_PORT_AN_EXISTING_APP.md, seção 3](HOW_TO_PORT_AN_EXISTING_APP.md#3-a-pasta-infinitestack-no-projeto)),
o `prepare_app` copia o código para a raiz de `app/` (onde o `python.entrypoint` o procura), os dados que
ele lê e o `requirements.txt`:

```sh
prepare_app() {
    rsync -a --exclude __pycache__ --exclude .venv --exclude tests "$project/src/" "$package/app/"
    rsync -a "$project/dataset/" "$package/app/dataset/"
    cp "$project/requirements.txt" "$package/app/requirements.txt"
}
```

No manifest, `"runtime": "python"` e `"python": { "entrypoint": "main:app" }` (PYTHON.md, seção 2).
O `requirements.txt` precisa de `uvicorn` e de `fastapi>=0.109`; as outras regras de dependências estão
em [PYTHON.md, seção 5](PYTHON.md#5-dependências).

---

## 6. Testar como o IS roda, sem o IS

Rode o pacote montado em `build/ispz/package/<id>` com o launcher do IS, como em
[PYTHON.md, seção 7](PYTHON.md#7-testar-com-o-launcher-do-is), apontando `IS_PLUGIN_INSTALL_PATH` para
essa pasta. Abra `http://127.0.0.1:18800/api/plugins/<id>/`: telas, dados e navegação precisam
funcionar com o prefixo. Depois, suba o app de novo com o comando de sempre e confira que ele
continua em `/`.

---

## 7. Problemas específicos

Os de Python estão em [PYTHON.md, seção 8](PYTHON.md#8-erros-comuns); os comuns, no
[guia geral](HOW_TO_PORT_AN_EXISTING_APP.md#10-problemas-comuns).

| Sintoma | Causa | Correção |
|---|---|---|
| `FileNotFoundError` no IS, tudo certo fora dele | caminho relativo ao diretório de trabalho | [seção 4](#4-configuração-e-dados) |
| página certa em `/`, links quebrados em `/x/y` | página sem `<base href>` | [seção 2](#2-prefixo) |
| `ModuleNotFoundError: infinitestack_app` fora do IS | import direto do SDK | o módulo da [seção 3](#3-identidade) |
