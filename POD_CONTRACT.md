# Contrato do Agent Pod

O que o IS garante ao pod e o que o pod precisa cumprir, em qualquer linguagem. Cada regra existe
porque, sem ela, o pacote é recusado ou o app quebra depois de instalado. Quase todas saíram de um
problema real ao levar um app FastAPI de terceiros para o IS e para um Kubernetes de cliente.

O [`scripts/check_pod.py`](scripts/check_pod.py) confere as regras que dá para conferir no pacote.
As outras ficam no [checklist](#14-checklist).

---

## Índice

1. [Onde o pod roda](#1-onde-o-pod-roda)
2. [Pacote](#2-pacote)
3. [Manifest](#3-manifest)
4. [Prefixo: `/api/plugins/<id>/`](#4-prefixo-apipluginsid)
5. [Caminhos reservados ao host](#5-caminhos-reservados-ao-host)
6. [Quem está chamando: `X-IS-Identity`](#6-quem-está-chamando-x-is-identity)
7. [Ambiente e credenciais](#7-ambiente-e-credenciais)
8. [Disco](#8-disco)
9. [Memória e CPU](#9-memória-e-cpu)
10. [Subida](#10-subida)
11. [Logs e erros](#11-logs-e-erros)
12. [Front: recursos e idioma](#12-front-recursos-e-idioma)
13. [Host de apps (Kubernetes)](#13-host-de-apps-kubernetes)
14. [Checklist](#14-checklist)
15. [Python](#python)
16. [Outras linguagens: Node e PHP](#outras-linguagens-node-e-php)
17. [Java desktop (Swing) como pod](#java-desktop-swing-como-pod)

---

## 1. Onde o pod roda

| | Na instância | Num host de apps |
|---|---|---|
| Quem decide | padrão | o administrador: `plugininstall -host` ou `setapphost` |
| Processo | filho do back, no contêiner do back | pod `isapp-<id>` no namespace `is-apps` do cluster |
| Escuta em | `127.0.0.1:<porta dinâmica>` | `0.0.0.0:8000` (`IS_APP_PORT`), só o runner alcança (NetworkPolicy) |
| Chamadas ao IS | direto ao back | pelo relay do runner, assinado |
| Banco | credenciais injetadas | **nenhuma**: dados pela API interna |
| Disco | pasta de instalação da versão | raiz **somente leitura**; `/tmp` gravável |

O código é o mesmo nos dois. Um pod que só segue este contrato muda de lugar sem mudar uma linha.

---

## 2. Pacote

```
<plugin_id>/                      ← pasta raiz do .ispz; o nome é o plugin_id
├── plugin-manifest.json
├── checksums.sha256              ← gerado pelo build
├── config/
│   └── plugin-permissions.json
└── app/                          ← tudo que o app usa: código, páginas, dados, modelos
    └── requirements.txt          ← (Python)
```

- **Tudo o que o app lê fica em `app/`**: código, HTML, JS, CSS, dados e modelos. Num host de apps
  só `app/` vai para a imagem. Um app que lê `../dataset` funciona na máquina do desenvolvedor e
  quebra no cluster.
- Nada de `__pycache__`, `.venv`, `node_modules` ou build local no pacote.
- Dados de cliente vão no pacote dele, **nunca neste repositório**: o `.gitignore` deixa `out/`,
  `*.ispz`, parquet, CSV e modelos de fora.

---

## 3. Manifest

```json
{
  "plugin_id": "meu-pod",
  "name": "Meu Pod",
  "version": "0.1.0",
  "description": "What it does, in English.",
  "base_path": "/api/plugins/meu-pod",
  "runtime": "python",
  "python": { "entrypoint": "main:app" },
  "supported_destination_databases": ["postgres", "oracle"],
  "requires_host_authentication": true,
  "requires_host_authorization": true,
  "requires_host_datasource": true,
  "allows_own_user_store": false,
  "allows_own_datasource": false,
  "resources": { "max_heap_mb": 512 }
}
```

| Regra | Por quê |
|---|---|
| `plugin_id` = nome da pasta raiz; minúsculas, dígitos e hífen | o IS valida; vira nome de Deployment no Kubernetes |
| `version` `X.Y.Z`, sempre subindo | versão instalada não é sobrescrita; o IS guarda imagem e ambiente por versão |
| `base_path` = `/api/plugins/<plugin_id>` | é o prefixo do proxy |
| `requires_host_authentication`, `requires_host_authorization` e **`requires_host_datasource`** `true` | o IS recusa o pacote de outro jeito, **mesmo que o app não use banco** |
| `allows_own_user_store` e `allows_own_datasource` `false` | o IS é dono de quem entra e dos dados |
| `resources.max_heap_mb` medido | ver [seção 9](#9-memória-e-cpu) |

---

## 4. Prefixo: `/api/plugins/<id>/`

O navegador acessa o app em `https://<IS>/api/plugins/<id>/...`. O app é escrito a partir de `/`,
e o host cuida do prefixo:

- **no servidor**, o launcher passa o prefixo como `root_path` do ASGI (o `SCRIPT_NAME` do Django).
  O app recebe o caminho inteiro, e rotas, `url_for`, `reverse()` e redirects saem com o prefixo;
- **na página**, o app nunca escreve o prefixo, nem `/` no começo de uma URL:

| Errado | Certo |
|---|---|
| `<link href="/static/app.css">` | `<link href="static/app.css">` |
| `fetch("/api/dados")` | `fetch("api/dados")` |
| `<a href="/relatorio">` | `<a href="relatorio">` |
| `"/api/plugins/meu-pod/api/dados"` fixo | nunca: o prefixo é do IS |

URLs relativas resolvem contra a página. A página principal é `<prefixo>/`, **com barra**, e o IS a
abre assim. Se o app tem páginas em níveis diferentes (`<prefixo>/relatorios/x`), sirva o HTML com
`<base href="<root_path>/">`, como em
[HOW_TO_PORT_AN_EXISTING_APP.md](HOW_TO_PORT_AN_EXISTING_APP.md#3-prefixo), e mantenha todas as
URLs relativas. WebSocket: `new URL("ws", location.href)` com o protocolo trocado para `ws:`/`wss:`.

O caminho sem barra (`/api/plugins/<id>`) recebe do framework um redirect para a versão com barra.
O framework monta esse redirect com o endereço interno do app, e desde o `infinitestack-back#1430`
o proxy do IS o reescreve para a origem do IS. Mesmo assim, não dependa de redirect para chegar às
páginas.

---

## 5. Caminhos reservados ao host

| Caminho | Quem responde |
|---|---|
| `<prefixo>/api/runtime-health` | o launcher, depois de o app importar e rodar o *startup*. O IS espera por ele antes de mandar tráfego. **Não implemente.** |
| `<prefixo>/_is/...` | o host. `_is/metrics` é o consumo do processo, lido pelo runner. O proxy recusa `_is/` vindo do navegador (404). **Não crie rotas aqui.** |

---

## 6. Quem está chamando: `X-IS-Identity`

O IS autentica o usuário (login nativo, OAuth, token de serviço `isk_`), confere se ele pode abrir o
app e manda em toda requisição o `X-IS-Identity`. É um JWT HS256 com estas regras:

| Campo | Valor |
|---|---|
| `alg` | `HS256`; chave `IS_APP_IDENTITY_KEY` (base64url), só do IS e do app |
| `iss` | `infinitestack` |
| `aud` | o `plugin_id` |
| `exp` | 60 s depois da emissão; 5 s de tolerância |
| `sub`, `username`, `role`, `principal_type` | quem é; `role` é `ADMIN`, `SCICROP`, `USER`, `SERVICE` ou `ANONYMOUS` |

- **Confie só nele.** `X-IS-User-Id` e `X-IS-Role` ainda chegam por compatibilidade, mas não são
  assinados, e o IS descarta todo `X-IS-*` vindo do navegador.
- O app **não** tem login, sessão nem tabela de usuários próprios.
- Rotas que expõem dados exigem identidade válida e respondem 401 sem ela. O WebSocket confere o
  token no handshake e fecha com 1008.
- Python: o SDK `infinitestack_app` (`is_user`, `require_roles`, `identity_from_headers`) vem com o
  launcher. Outras linguagens verificam o HMAC-SHA256 com a biblioteca padrão.

---

## 7. Ambiente e credenciais

Nada de credencial, URL de instância, IP ou chave no código, no manifest ou no log. Tudo vem do
ambiente que o IS monta:

| Variável | Na instância | No host de apps |
|---|---|---|
| `IS_PLUGIN_ID`, `IS_PLUGIN_BASE_PATH` | sim | sim |
| `IS_PLUGIN_INSTALL_PATH` | pasta da versão | `/opt/isapp` |
| `IS_HOST_BASE_URL`, `IS_PLUGIN_INTERNAL_TOKEN` | o back | o **relay** do runner, que assina cada chamada |
| `IS_APP_IDENTITY_KEY` | sim | sim, derivada por geração |
| `IS_DESTINATION_DB` | sim | sim |
| `SPRING_DATASOURCE_*`, `ORACLE_DATASOURCE_*` | sim (URL JDBC) | **não** |
| `IS_ACTIVE_LLM_PROVIDER`, `IS_ACTIVE_LLM_MODEL` | sim | sim |
| `IS_ACTIVE_LLM_CREDENTIAL_KEY` | sim | **não** |
| `IS_APP_PORT`, `IS_APP_BIND`, `IS_APP_MAX_MEMORY_MB` | lidos pelo launcher | idem |

**Dados num pod remoto vêm da API interna** (`IS_HOST_BASE_URL` + `X-IS-Plugin-Id` +
`X-IS-Plugin-Internal-Token`; em Python, `ISClient`): catálogo, workflows, LLM e diretório. Escrever
pela API interna funciona nos dois lugares, e escrever direto no banco, só na instância. Estado
próprio do app vai no schema `apps`, com o prefixo do `plugin_id`; análise vai em `gold`.

---

## 8. Disco

- Grave só em `/tmp`, e trate o que está lá como descartável: some quando o pod reinicia.
- A pasta do app é da versão e, no host de apps, é **somente leitura**. O processo roda como uid
  10001, sem root.
- Arquivo que precisa sobreviver vai para o IS: tabela no schema `apps`, arquivo no lake pela API.

---

## 9. Memória e CPU

- `resources.max_heap_mb` é o teto da **memória real (RSS)** do processo, não um heap. O launcher
  confere a cada 5 s. Acima do teto, manda SIGTERM e, 15 s depois, SIGKILL.
- No host de apps, o limite do contêiner é esse teto + 1/8, com no mínimo 64 MiB a mais. O launcher
  encerra o app antes de o Kubernetes matá-lo por OOM.
- **Meça.** Suba o app, use as telas mais pesadas e leia o RSS (`_is/metrics`, o Process Explorer
  ou `ps`). Use esse valor com uns 30 % de folga. Referências: o exemplo FastAPI usa ~55 MB, o
  Django ~50 MB, e um app com pandas, XGBoost e ~140 MB de parquet usou 440 MB no pod (770 MB com o
  XGBoost completo).
- O host de apps do cliente pode ter pouca memória livre. Um pod que não cabe fica `Pending`, e o
  motivo aparece no estado do app.

---

## 10. Subida

- O app tem **90 s** para responder ao health check depois de iniciado: importar, carregar dados,
  rodar o *startup*. Carregue o que for pesado no *startup*, uma vez, e não por requisição.
- Nada de chamada de rede obrigatória na subida (CDN, API externa). Se falhar, o app nunca fica
  pronto.

---

## 11. Logs e erros

O que vale para todo pod, e para o IS:

- **Log em stdout/stderr.** É o que `iscli -c "lslog -app <id>"` mostra, na instância e no
  Kubernetes. Não grave log em arquivo.
- **Todo erro é logado com contexto**: o que o app tentava, o caminho, quem chamava, o tipo da
  exceção e o stack trace. Nunca `error: null`: a mensagem de uma exceção pode estar vazia, e o
  tipo e a causa precisam aparecer.
- Logs, mensagens de código e chaves em **inglês**.
- **Nada interno chega ao navegador**: nem stack trace, nem mensagem de exceção, nem caminho de
  arquivo, nem SQL. Ao navegador vão um `code` estável e uma `message` para a pessoa:
  ```json
  { "code": "REPORT_UNAVAILABLE", "message": "O relatório está indisponível no momento. Tente de novo em alguns minutos." }
  ```
- O status HTTP diz o tipo de erro:

  | Status | Quando |
  |---|---|
  | 400 ou 422 | pedido inválido |
  | 401 | sem identidade válida |
  | 403 | papel sem permissão |
  | 404 | não existe |
  | 503 | dependência fora do ar, tente depois |
  | 500 | só o inesperado |

- Um tratador global pega o inesperado, loga e responde com a mensagem genérica traduzida. Os dois
  exemplos mostram como.

---

## 12. Front: recursos e idioma

- **Recursos locais.** Fontes, CSS, JS e mapas ficam em `app/`: nada de CDN, Google Fonts ou
  script de terceiros. A instância do cliente pode não ter internet, e o IS proíbe origem de
  terceiros nos apps. Fonte do sistema (`system-ui`) dispensa arquivo.
- **Idioma da pessoa.** Todo texto que a pessoa lê, inclusive as mensagens de erro, sai de uma
  tabela de mensagens por idioma: pelo menos `pt` e `en`. O idioma vem do `Accept-Language`
  (`pt-BR` → `pt`), com `en` como padrão. A chave e o código ficam em inglês.
- **Erro na tela é a `message` do servidor**, já traduzida, num lugar visível perto do que falhou.
  Nunca o `code`, um JSON cru ou "Error: undefined".
- A identidade visual dos Agent Apps está no
  [design.md](https://github.com/Scicrop/infinitestack-agent-apps/blob/main/design.md) do
  agent-apps.

---

## 13. Host de apps (Kubernetes)

Quando o administrador põe o pod num host de apps, o IS monta uma imagem OCI sem docker:

- **Base:** Python 3.11 slim, usuário 10001.
- **Camada:** `app/`, as dependências e o launcher do IS. As dependências são instaladas **só por
  wheel** para Linux x86_64 e Python 3.11 (`--only-binary=:all:`). Pacote que só existe como fonte
  vai no pacote como wheel em `app/wheels/`.
- **Imagem:** vai para o registry da instância por digest. O runner aplica um Deployment, um
  Service e um Secret.

A imagem é refeita quando a versão do app ou o launcher do IS mudam.

| Cuidado | Por quê |
|---|---|
| dependências enxutas | cada MB vai para o registry e para o nó do cliente; tire o que o código não importa |
| `xgboost-cpu` em vez de `xgboost` | o `xgboost` para Linux puxa ~200 MB de biblioteca CUDA |
| sem credencial de banco | dados pela API interna ([seção 7](#7-ambiente-e-credenciais)) |
| raiz somente leitura | [seção 8](#8-disco) |
| sem saída para a internet | o pod só alcança o relay e o DNS; a API externa de que ele precisa passa pelo IS |

O consumo do pod aparece no IS mesmo sem metrics-server no cluster: o runner lê o `_is/metrics` do
launcher.

---

## 14. Checklist

- [ ] `./scripts/build-ispz.sh <pod>` passa (as regras do `check_pod.py`)
- [ ] tudo o que o app lê está em `app/`; nada lido de `../`
- [ ] páginas com URLs relativas; abre em `/api/plugins/<id>/` e em todas as subpáginas
- [ ] identidade só por `X-IS-Identity`; rotas de dados respondem 401 sem ela
- [ ] nenhuma credencial, IP ou URL de instância no código, no manifest ou no log
- [ ] grava só em `/tmp`
- [ ] `max_heap_mb` medido com folga; sobe em menos de 90 s
- [ ] erros logados com contexto em stdout; nada interno no navegador; mensagens em `pt` e `en`
- [ ] sem CDN nem fonte externa
- [ ] testado na instância **e** num host de apps (`plugininstall -host`), se for para cliente com cluster
- [ ] versão nova a cada mudança; nenhum dado de cliente neste repositório

---

## Python

O runtime suportado hoje (`runtime: "python"`). O launcher do IS (`is_app_host.py`):
- importa o objeto ASGI de `python.entrypoint` (`módulo:atributo`, relativo a `app/`);
- monta o app no prefixo e serve com uvicorn;
- responde o health check e o `_is/metrics`;
- vigia a memória.

| Framework | `python.entrypoint` | Requisitos | Observação |
|---|---|---|---|
| FastAPI | `main:app` | `fastapi>=0.109`, `uvicorn`; `websockets` se usar WebSocket | Starlette 0.35+ roteia pelo `root_path` |
| Django 4.2+ | `<projeto>.asgi:application` | `django`, `uvicorn` | `ALLOWED_HOSTS = ["*"]` (só o IS alcança o app); sem `DATABASES` se não usa banco; `LOGGING` para stdout, porque com `DEBUG = False` o Django não loga erro no console |
| Starlette, Litestar, Quart | o objeto ASGI | o framework e o `uvicorn` | |
| Flask e outros WSGI | `main:asgi_app`, com `asgi_app = WsgiToAsgi(app)` | `asgiref`, `uvicorn` | não testado; sem WebSocket |

O SDK `infinitestack_app` (identidade e `ISClient`) vem com o launcher. Não o coloque no
`requirements.txt`. Guia completo:
[HOW_TO_CREATE_PYTHON_AGENT_APPS.md](https://github.com/Scicrop/infinitestack-agent-apps/blob/main/HOW_TO_CREATE_PYTHON_AGENT_APPS.md).

---

## Outras linguagens: Node e PHP

**Ainda não suportadas.** O IS recusa `runtime` diferente de `jvm`, `native` e `python`, e só
`python` vai para host de apps. Para suportar Node ou PHP, o IS precisa de um runtime que cumpra o
que o launcher Python cumpre hoje:

| O host precisa | Python hoje | Node | PHP |
|---|---|---|---|
| servir o app no `IS_APP_BIND:IS_APP_PORT` | uvicorn | `node` com o servidor do app | FrankenPHP ou RoadRunner (servidor de aplicação, sem nginx + php-fpm no mesmo pod); `php -S` só em desenvolvimento |
| montar no prefixo | `root_path` do ASGI | `app.use(base, router)`, ou prefixo do Next (`basePath`) | `SCRIPT_NAME`, ou o prefixo das rotas do Laravel e do Symfony |
| responder `<prefixo>/api/runtime-health` e `<prefixo>/_is/metrics` sem chamar o app | launcher | um wrapper do runtime | idem |
| teto de RSS | thread do launcher | `--max-old-space-size` não basta (é só o heap do V8); medir o RSS | `memory_limit` é por requisição; medir o RSS do processo |
| SDK de identidade e `ISClient` | `infinitestack_app` | pacote `@infinitestack/app` (HMAC-SHA256 do `crypto`) | pacote `infinitestack/app` (`hash_hmac`) |
| dependências na imagem sem rodar nada no cluster | wheels `--only-binary` | `node_modules` resolvidos no build para Linux x86_64 (`npm ci --omit=dev --os=linux --cpu=x64`); módulos nativos são o risco | `composer install --no-dev`; extensões vêm da imagem base |
| imagem base | `infinitestack-pyapp-base` | `infinitestack-nodeapp-base` (Node LTS slim, uid 10001) | `infinitestack-phpapp-base` (FrankenPHP, uid 10001) |
| na instância | processo do back | o back não tem Node: só no host de apps, ou o back passa a trazer Node | idem com PHP |

O resto do contrato (prefixo, `_is/`, identidade, ambiente, disco, logs, erros, idioma) vale como
está. O manifest ganharia `runtime: "node"` com `node: { "entrypoint": "server.js" }`, ou
`runtime: "php"` com `php: { "entrypoint": "public/index.php" }`.

---

## Java desktop (Swing) como pod

Um app Java de desktop (Swing, JavaFX) não tem página web: ele desenha numa tela. Para aparecer no
IS como pod, a tela precisa existir no pod e chegar ao navegador. **Ainda não suportado.** O desenho
proposto:

```
navegador (noVNC, HTML5) ─WebSocket─► IS (proxy, X-IS-Identity) ─► runner ─► pod:
                                                                       Xvfb (tela virtual)
                                                                       + app Swing (java -jar)
                                                                       + x11vnc + websockify
```

- **Tela:** o pod roda um X virtual (Xvfb) e o app nele. Um servidor VNC com websockify expõe a tela
  por WebSocket, e o noVNC (HTML5, vendorado em `app/`) é a página do app. O proxy do IS já repassa
  WebSocket, com a mesma regra de acesso do HTTP. Alternativa: o Webswing, que renderiza o Swing
  direto em HTML5, com uma JVM por sessão.
- **Um usuário por tela.** Um app Swing é de uma pessoa só: duas pessoas no mesmo pod veem e mexem
  na mesma janela. Ou o pod é de uso individual (um app por pessoa ou por equipe, aberto a um grupo
  pequeno pelo RBAC do IS), ou o runtime sobe uma sessão por pessoa (o Webswing faz isso), com
  memória por sessão.
- **Identidade:** a página confere o `X-IS-Identity` antes de abrir a tela. O app Swing não tem
  login. O usuário pode ir para o app por variável de ambiente na sessão.
- **Memória:** JVM, X e VNC juntos pedem ao menos 512 MB por sessão. O `max_heap_mb` vale para o
  pod inteiro.
- **Arquivos:** o app salva em `/tmp`, que some. Abrir e salvar arquivo do usuário passa pela API
  do IS (lake), não pelo disco da máquina de quem usa.
- **Imagem base:** `infinitestack-jdesktop-base` (JRE 17, Xvfb, x11vnc, websockify, fontes), uid
  10001. O pacote leva o `app.jar` em `app/` e `runtime: "jvm-desktop"`, com
  `jvm_desktop: { "jar": "app.jar", "main_class": "...", "geometry": "1600x900" }`.

Isso pede um runtime novo no IS (back e runner) e uma imagem base. Um app Spring Boot (web) no host
de apps é outro caso, mais simples: a mesma imagem do launcher, com JRE no lugar do Python.
