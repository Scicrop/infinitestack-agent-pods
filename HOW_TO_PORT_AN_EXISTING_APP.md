# Como levar um app web existente para o IS como Agent Pod

O caso mais comum: um time (o cliente, um fornecedor, um cientista de dados) já tem um app que roda
na máquina dele com `python main.py` ou `uvicorn main:app`, e quer usá-lo dentro do IS, na
instância ou no Kubernetes do cliente. Este guia é o roteiro que usamos para portar um app FastAPI
real, com pandas, XGBoost, ~140 MB de parquet e páginas em HTML e JS puros, que hoje roda na
instância e num Kubernetes de cliente. As regras estão em [POD_CONTRACT.md](POD_CONTRACT.md).

**Princípio:** não edite o projeto original. Escreva um script de adaptação que lê o projeto, monta o
pacote e aplica as mudanças. Quando o time mandar uma versão nova, rode o script de novo. As mudanças
que o time pode adotar no código dele (URLs relativas, por exemplo) vão como sugestão, e o script
fica menor a cada versão.

---

## 1. Rodar como o time roda

Antes de mexer, faça o app funcionar do jeito do time e anote:

- como sobe (`python main.py`, `uvicorn ...`) e em que porta;
- quanto de memória usa depois de abrir as telas mais pesadas (`ps -o rss= -p <pid>`);
- quanto tempo leva para ficar pronto;
- o que ele lê do disco e de onde (`grep -n "Path(\|open(\|read_parquet\|read_csv" *.py`);
- o que a página pede, procurando URLs absolutas e externas:
  ```sh
  grep -noE "(href|src|action)=\"/[^\"]*|fetch\(\`?[\"'\`]/[^\"'\`]*|https?://[^\"' )]+" static/*.{html,js,css}
  ```

Um zip vindo do Windows pode trazer pastas somente leitura: se a extração falhar, rode
`chmod -R u+w` na cópia. Confira também se a extração terminou. Um zip interrompido deixa arquivos
com 0 byte: `find . -type f -size 0`.

---

## 2. Estrutura

Tudo o que o app usa vai para `app/`, porque num host de apps só `app/` existe:

```
projeto-original/                 pacote/<plugin_id>/
  code/main.py           -->        app/main.py
  code/*.py              -->        app/*.py
  code/static/           -->        app/static/
  dataset/               -->        app/dataset/
  requirements.txt       -->        app/requirements.txt   (revisado, seção 5)
                                    plugin-manifest.json   (seção 6)
                                    config/plugin-permissions.json
```

O caminho dos dados no código muda no mesmo passo. Exemplo: `BASE_DIR.parent / "dataset"` vira
`BASE_DIR / "dataset"`. Deixe de fora o que o app não lê: shapefiles de onde só sai um cache,
notebooks, testes e `__pycache__`.

---

## 3. Prefixo

O app vai ser servido em `/api/plugins/<plugin_id>/`. Duas mudanças:

**a) As páginas recebem `<base href>` com o prefixo.** Em FastAPI, troque o `FileResponse` das
páginas por:

```python
from fastapi import Request
from fastapi.responses import HTMLResponse

def page(request: Request, name: str):
    """The page with <base href> set to the prefix the IS serves the app under (root_path)."""
    base = request.scope.get("root_path", "").rstrip("/") + "/"
    html = (STATIC_DIR / name).read_text(encoding="utf-8")
    return HTMLResponse(html.replace("<head>", f'<head>\n<base href="{base}">', 1))

@app.get("/")
def index(request: Request):
    return page(request, "index.html")
```

Fora do IS o `root_path` é vazio e o `<base href>` vira `/`: o app continua rodando como antes na
máquina do time.

**b) URLs absolutas viram relativas**, no HTML e no JS:

```sh
sed -i -E 's#(["`])/(static|api)/#\1\2/#g; s#href="/(pagina-a|pagina-b)"#href="\1"#g' app/static/*.{html,js}
```

Confira o resultado com o `check_pod.py`: ele acusa toda URL absoluta que sobrou. `history.replaceState`
com `location.pathname` continua certo, porque o caminho já tem o prefixo.

---

## 4. Recursos externos

Google Fonts, CDN de JS e CSS, tiles de mapa: o `check_pod.py` acusa. Há três saídas:

- **fonte:** baixe os `.woff2` para `app/static/fonts/` e declare no CSS, ou use `system-ui`;
- **biblioteca:** vendore em `app/static/vendor/`, como o projeto já faz com bibliotecas grandes;
- **tiles de mapa e APIs externas:** combine com o time. Na instância sem internet ou no pod sem
  saída, eles não carregam.

---

## 5. Dependências

- Liste só o que o código importa:
  `grep -hoE "^(import|from) [a-z_]+" app/*.py | awk '{print $2}' | sort -u`. Um `scikit-learn`
  esquecido no `requirements.txt` vira dezenas de MB na imagem.
- troque `xgboost` por `xgboost-cpu`: o import continua `import xgboost`, sem a biblioteca CUDA de aproximadamente 200 MB.
- Inclua `uvicorn`. Tire o `uvicorn.run(...)` do `if __name__ == "__main__"` ou deixe como está:
  o launcher não executa o `__main__`.
- Prefira limites inferiores (`pandas>=2.2`). Num host de apps tudo precisa ter wheel para Linux
  x86_64 e Python 3.11. Pacote sem wheel vai em `app/wheels/`.

---

## 6. Manifest

```json
{
  "plugin_id": "previsao-demo",
  "name": "Previsão (demo)",
  "version": "0.1.0",
  "description": "Prediction per block and scenario forecast.",
  "base_path": "/api/plugins/previsao-demo",
  "runtime": "python",
  "python": { "entrypoint": "main:app" },
  "supported_destination_databases": ["postgres", "oracle"],
  "requires_host_authentication": true,
  "requires_host_authorization": true,
  "requires_host_datasource": true,
  "allows_own_user_store": false,
  "allows_own_datasource": false,
  "resources": { "max_heap_mb": 1024 }
}
```

`requires_host_datasource: true` mesmo que o app não use banco: o IS recusa o pacote sem isso.
O `max_heap_mb` sai da medição da seção 1, com folga.

---

## 7. Testar com o launcher do IS, sem o IS

Antes de instalar, rode o app como o IS vai rodar: com o launcher e o prefixo.

```sh
H=<infinitestack-back>/src/main/resources/python-app-host
python3.11 -m venv /tmp/pod-venv && /tmp/pod-venv/bin/pip install -r pacote/<id>/app/requirements.txt
env PYTHONPATH=$H IS_PYTHON_ENTRYPOINT=main:app IS_PLUGIN_INSTALL_PATH=$PWD/pacote/<id> \
    IS_PLUGIN_BASE_PATH=/api/plugins/<id> IS_PLUGIN_ID=<id> IS_APP_PORT=18800 IS_APP_MAX_MEMORY_MB=1024 \
    /tmp/pod-venv/bin/python -u $H/is_app_host.py
```

Abra `http://127.0.0.1:18800/api/plugins/<id>/`: as páginas, os dados e a navegação precisam
funcionar com o prefixo. Em `.../_is/metrics` está o RSS real. Rotas que exigem identidade
respondem 401 sem o `X-IS-Identity`. Para testá-las, gere um token com uma chave de teste em
`IS_APP_IDENTITY_KEY`, ou faça override da dependência no `TestClient`.

---

## 8. Instalar e conferir

```sh
./scripts/build-ispz.sh <pod>                    # regras + checksums + .ispz
# File Manager, pasta staging/, depois:
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/<id>-0.1.0.ispz"              # na instância
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/<id>-0.1.0.ispz -host <host>" # no Kubernetes
iscli -c "lslog -app <id> -l 50"               # a subida, como no terminal do time
iscli -c "lsapphosts"                          # estado e host
```

No navegador, abra o app por **Agents > Apps** (o botão **Open**) e repita o roteiro de telas da
seção 1. Compare os números com os da máquina do time: têm que ser os mesmos.

---

## 9. Problemas que já encontramos

| Sintoma | Causa | Correção |
|---|---|---|
| `Extension must require host datasource.` | `requires_host_datasource: false` | `true` (seção 6) |
| página sem CSS, `fetch` 404 | URL absoluta (`/static`, `/api`) | seção 3 |
| funciona local, quebra no Kubernetes ao ler dados | arquivo fora de `app/` (`../dataset`) | seção 2 |
| clicar no app abre `http://isapp-<id>.is-apps.svc:8000/...` | redirect do caminho sem barra, montado com o endereço interno (antes do `infinitestack-back#1430`) | atualizar o back; abrir pela URL com barra |
| imagem enorme, instalação lenta | `xgboost` com CUDA, dependência não usada | seção 5 |
| pod morto por memória ou `Pending` | `max_heap_mb` abaixo do uso real, ou nó sem memória | medir (seção 1); avisar o dono do cluster |
| fontes diferentes, ou tela lenta sem internet | Google Fonts ou CDN | seção 4 |
| `Plugin runtime did not become responsive in time` | a subida passou de 90 s ou quebrou no import | `lslog -app <id>`; carregar menos na subida |
| tudo 401 | o app conferia identidade e o teste veio sem `X-IS-Identity` | testar pelo IS, ou com token de teste |

---

## 10. O que sugerir ao time

Isso diminui o script de adaptação a cada versão:

- URLs relativas nas páginas, e o `<base href>` servido pelo próprio app;
- dados dentro da pasta do código, ou caminho por variável de ambiente;
- `requirements.txt` só com o que o código importa;
- recursos locais, sem CDN;
- conferir quem chama pelo `X-IS-Identity` ([POD_CONTRACT.md](POD_CONTRACT.md#7-quem-está-chamando-x-is-identity));
- mensagens de erro em `pt` e `en`, e erro logado com contexto
  ([POD_CONTRACT.md](POD_CONTRACT.md#12-logs-e-erros)).
