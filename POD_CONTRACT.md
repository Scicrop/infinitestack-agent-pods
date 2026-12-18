# Contrato do Agent Pod

O que o IS garante ao pod e o que o pod precisa cumprir, **em qualquer linguagem**. Cada regra existe
porque, sem ela, o pacote é recusado ou o app quebra depois de instalado. Quase todas saíram de um
problema real ao levar um app FastAPI de terceiros para o IS e para um Kubernetes de cliente.

O que muda de uma linguagem para outra (servidor, prefixo, biblioteca de identidade, dependências,
imagem base) está no documento de cada uma:

| Linguagem | Documento | Estado |
|---|---|---|
| Python (FastAPI, Django, ASGI) | [PYTHON.md](PYTHON.md) | suportado |
| Java (Spring Boot, GraalVM native) | [JAVA.md](JAVA.md) | na instância e num host de apps |
| Node (Express, Fastify, NestJS, Next.js) | [NODE.md](NODE.md) | só num host de apps |
| PHP (Laravel, Symfony, PHP puro) | [PHP.md](PHP.md) | só num host de apps |

O [`scripts/check_pod.py`](scripts/check_pod.py) confere as regras que dá para conferir no pacote.
As outras ficam no [checklist](#15-checklist).

---

## Índice

1. [Onde o pod roda](#1-onde-o-pod-roda)
2. [O que o host faz pelo pod](#2-o-que-o-host-faz-pelo-pod)
3. [Pacote](#3-pacote)
4. [Manifest](#4-manifest)
5. [Prefixo: /api/plugins/id/](#5-prefixo-apipluginsid)
6. [Caminhos reservados ao host](#6-caminhos-reservados-ao-host)
7. [Quem está chamando: X-IS-Identity](#7-quem-está-chamando-x-is-identity)
8. [Ambiente e credenciais](#8-ambiente-e-credenciais)
9. [Disco](#9-disco)
10. [Memória e CPU](#10-memória-e-cpu)
11. [Subida](#11-subida)
12. [Logs e erros](#12-logs-e-erros)
13. [Front: recursos, idioma e caracteres](#13-front-recursos-idioma-e-caracteres)
14. [Host de apps (Kubernetes)](#14-host-de-apps-kubernetes)
15. [Checklist](#15-checklist)

---

## 1. Onde o pod roda

| | Na instância | Num host de apps | Externo |
|---|---|---|---|
| Quem decide | padrão | o administrador: `plugininstall -host` ou `setapphost` | o manifest: `runtime: "external"` |
| Quem implanta | o IS | o IS, pelo runner | o cliente, com o pipeline dele |
| Processo | filho do back, no contêiner do back | pod `isapp-<id>` no namespace `is-apps` do cluster | onde o cliente quiser |
| Escuta em | `127.0.0.1:<porta dinâmica>` | `0.0.0.0:8000` (`IS_APP_PORT`); só o runner alcança (NetworkPolicy) | a URL dada na instalação (`-url`), em HTTPS, qualquer porta |
| Chamadas ao IS | direto ao back | pelo relay do runner, assinado | nenhuma por enquanto (proposta: assinadas pelo próprio app) |
| Banco | credenciais injetadas | **nenhuma**: dados pela API interna | **nenhuma**: dados pela API interna |
| Disco | pasta de instalação da versão | raiz **somente leitura**; `/tmp` gravável | do cliente |
| Conferir o `X-IS-Identity` | obrigatório | obrigatório | escolha do cliente (`external.verifies_identity`); com `true`, chave fixa por app |

```
navegador --> IS (login, RBAC, X-IS-Identity) --+--> pod na instância (127.0.0.1)
                                                |
                                                +--> runner (mTLS) --> pod no Kubernetes do cliente
                                                |
                                                +--> HTTPS --> app externo, implantado pelo cliente
```

O código é o mesmo nos três lugares. Um pod que segue este contrato muda de lugar sem mudar uma
linha. O app externo (pacote, URL, encaminhamento, o que já existe e o que é proposta) está em
[EXTERNAL.md](EXTERNAL.md).

---

## 2. O que o host faz pelo pod

Em toda linguagem, o host faz três coisas pelo pod. Quem faz cada uma, em cada linguagem, está no
documento dela.

| Peça | O que faz | Quem faz |
|---|---|---|
| **Launcher** | sobe o servidor web do app na porta do IS; responde `api/runtime-health` ("já está pronto?") e `_is/metrics` ("quanto consome?"); encerra o app que passa do teto de memória | o launcher do IS em Python, Node e PHP. Em Java não há launcher: o IS sobe o jar ou o binário, e o próprio app responde os dois caminhos |
| **Prefixo** | avisa o framework de que o app mora em `/api/plugins/<id>/`, para ele montar rotas, links e redirects com o prefixo | o IS, pelo `root_path` (Python), pelo `SCRIPT_NAME` (PHP) e por `IS_PLUGIN_BASE_PATH` (Java, Node) |
| **Identidade** | confere o crachá assinado que o IS manda em cada requisição (`X-IS-Identity`) e diz ao app quem está chamando | o SDK `infinitestack_app` em Python, que o IS entrega com o launcher; nas outras linguagens, o código de referência do pod de exemplo, que o app copia |

---

## 3. Pacote

```
<plugin_id>/                      pasta raiz do .ispz; o nome é o plugin_id
|-- plugin-manifest.json
|-- checksums.sha256              gerado pelo build
|-- config/
|   `-- plugin-permissions.json
`-- app/                          tudo que o app usa: código, páginas, dados, modelos
```

- **Tudo o que o app lê fica em `app/`**: código, HTML, JS, CSS, dados e modelos. Num host de apps
  só `app/` vai para a imagem. Um app que lê `../dataset` funciona na máquina do desenvolvedor e
  quebra no cluster.
- Nada de cache de compilação, ambiente virtual ou build local no pacote. Em Python, as dependências
  são resolvidas pelo IS; em Node e PHP, o pacote leva `app/node_modules` e `app/vendor` prontos, porque
  o IS não roda npm nem Composer; em Java, o jar ou o binário já as contém (ver o documento da
  linguagem).
- Dados de cliente vão no pacote dele, **nunca neste repositório**: o `.gitignore` deixa de fora
  `out/`, `*.ispz`, parquet, CSV e modelos.

---

## 4. Manifest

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
| `plugin_id` igual ao nome da pasta raiz; minúsculas, dígitos e hífen | o IS valida; vira nome de Deployment no Kubernetes |
| `version` `X.Y.Z`, sempre subindo | versão instalada não é sobrescrita; o IS guarda imagem e ambiente por versão |
| `base_path` = `/api/plugins/<plugin_id>` | é o prefixo do proxy |
| `requires_host_authentication`, `requires_host_authorization` e **`requires_host_datasource`** `true` | o IS recusa o pacote de outro jeito, **mesmo que o app não use banco** |
| `allows_own_user_store` e `allows_own_datasource` `false` | o IS é dono de quem entra e dos dados |
| `runtime` e o bloco da linguagem | ver o documento da linguagem |
| `resources.max_heap_mb` medido | ver a [seção 10](#10-memória-e-cpu) |

---

## 5. Prefixo: /api/plugins/id/

O navegador acessa o app em `https://<IS>/api/plugins/<id>/...`. O app é escrito a partir de `/`, e
o host cuida do prefixo:

- **no servidor**, o framework recebe o prefixo (o `root_path` do ASGI, o `SCRIPT_NAME` do PHP, o
  `context-path` do Spring, o `basePath` do Next.js) e monta rotas, links e redirects com ele;
- **na página**, o app nunca escreve o prefixo, nem `/` no começo de uma URL:

| Errado | Certo |
|---|---|
| `<link href="/static/app.css">` | `<link href="static/app.css">` |
| `fetch("/api/dados")` | `fetch("api/dados")` |
| `<a href="/relatorio">` | `<a href="relatorio">` |
| `"/api/plugins/meu-pod/api/dados"` fixo no código | nunca: o prefixo é do IS |

URLs relativas resolvem contra a página. A página principal é `<prefixo>/`, **com barra**, e o IS a
abre assim. Se o app tem páginas em níveis diferentes (`<prefixo>/relatorios/x`), sirva o HTML com
`<base href="<prefixo>/">`, como em
[HOW_TO_PORT_FASTAPI.md](HOW_TO_PORT_FASTAPI.md#2-prefixo), e mantenha todas as URLs relativas. WebSocket: `new URL("ws", location.href)` com o protocolo trocado para `ws:` ou
`wss:`.

O caminho sem barra (`/api/plugins/<id>`) recebe do framework um redirect para a versão com barra,
montado com o endereço interno do app. Desde o `infinitestack-back#1430` o proxy do IS reescreve esse
redirect para a origem do IS. Mesmo assim, não dependa de redirect para chegar às páginas.

---

## 6. Caminhos reservados ao host

| Caminho | Quem responde |
|---|---|
| `<prefixo>/api/runtime-health` | o launcher, depois de o app carregar e rodar o *startup*; o IS espera por ele antes de mandar tráfego. **Não implemente** em Python, Node e PHP. Em Java, o app responde (não há launcher) |
| `<prefixo>/_is/...` | o host. `_is/metrics` é o consumo do processo, lido pelo runner; o proxy recusa `_is/` vindo do navegador (404). **Não crie rotas aqui**, exceto o `_is/metrics` de um app Java, que é do próprio app (JAVA.md) |

---

## 7. Quem está chamando: X-IS-Identity

O IS autentica o usuário (login nativo, OAuth, token de serviço `isk_`), confere se ele pode abrir o
app e manda em toda requisição o `X-IS-Identity`, um JWT HS256:

| Campo | Valor |
|---|---|
| `alg` | `HS256`; chave em `IS_APP_IDENTITY_KEY` (base64url), conhecida só pelo IS e pelo app |
| `iss` | `infinitestack` |
| `aud` | o `plugin_id` |
| `exp` | 60 s depois da emissão; 5 s de tolerância |
| `sub`, `username`, `role`, `principal_type` | quem é; `role` é `ADMIN`, `SCICROP`, `USER`, `SERVICE` ou `ANONYMOUS` |

- **Confie só nele.** `X-IS-User-Id` e `X-IS-Role` ainda chegam por compatibilidade, mas não são
  assinados, e o IS descarta todo `X-IS-*` que venha do navegador.
- No IS, o app **não** tem login, sessão nem tabela de usuários próprios. Fora do IS (os ambientes
  do time), ele continua com o que tem hoje: ver
  [HOW_TO_PORT_AN_EXISTING_APP.md](HOW_TO_PORT_AN_EXISTING_APP.md#5-identidade-no-is-e-fora-dele).
- Rotas que expõem dados exigem identidade válida e respondem 401 sem ela. O WebSocket confere o
  token no handshake e fecha com 1008.
- A conferência é um HMAC-SHA256 que toda linguagem tem na biblioteca padrão. Em Python, o SDK
  `infinitestack_app` do IS faz isso; nas outras linguagens, o código de referência do pod de exemplo
  (ver o documento da linguagem).

---

## 8. Ambiente e credenciais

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
| `IS_APP_HEAP_MB` | não | o heap de um app Java (`-Xmx`), usado pelo entrypoint da imagem |

**Num pod remoto, os dados vêm da API interna** (`IS_HOST_BASE_URL`, com os cabeçalhos
`X-IS-Plugin-Id` e `X-IS-Plugin-Internal-Token`): catálogo, workflows, LLM e diretório. Escrever pela
API interna funciona nos dois lugares; escrever direto no banco, só na instância. O estado próprio do
app vai no schema `apps`, com o prefixo do `plugin_id`; análise vai em `gold`.

---

## 9. Disco

- Grave só em `/tmp`, e trate o que está lá como descartável: some quando o pod reinicia.
- A pasta do app é da versão e, no host de apps, é **somente leitura**. O processo roda como uid
  10001, sem root.
- Arquivo que precisa sobreviver vai para o IS: tabela no schema `apps`, ou arquivo no lake pela API.

---

## 10. Memória e CPU

- Em Python, Node e PHP, `resources.max_heap_mb` é o teto da **memória real (RSS)** do app, não um
  heap. O launcher confere a cada 5 s; acima do teto manda SIGTERM e, 15 s depois, SIGKILL.
- Em Java, `resources.max_heap_mb` é o heap (`-Xmx`). Num host de apps, o pod recebe o heap mais
  192 MB (JVM) ou mais 64 MB (nativo), para o que a JVM usa além do heap.
- No host de apps, o limite do contêiner é a memória do pod mais 1/8, com no mínimo 64 MiB a mais: o
  launcher encerra o app antes de o Kubernetes matá-lo por OOM.
- **Meça.** Suba o app, use as telas mais pesadas e leia o RSS (`_is/metrics`, o Process Explorer ou
  `ps`). Use esse valor com uns 30 % de folga. Referências:

  | App | RSS |
  |---|---|
  | exemplo FastAPI | aproximadamente 55 MB |
  | exemplo Django | aproximadamente 50 MB |
  | app com pandas, XGBoost e 140 MB de parquet | 440 MB no pod (770 MB com o XGBoost completo) |
  | Spring Boot na JVM | aproximadamente 250 MB |
  | Spring Boot nativo (GraalVM) | aproximadamente 120 MB |

- O host de apps do cliente pode ter pouca memória livre. Um pod que não cabe fica `Pending`, e o
  motivo aparece no estado do app.

---

## 11. Subida

- O app tem **90 s** para responder ao health check depois de iniciado: carregar código, dados e
  rodar o *startup*. Carregue o que é pesado no *startup*, uma vez, e não a cada requisição.
- Nada de chamada de rede obrigatória na subida (CDN, API externa): se falhar, o app nunca fica
  pronto.

---

## 12. Logs e erros

- **Log em stdout/stderr.** É o que `iscli -c "lslog -app <id>"` mostra, na instância e no
  Kubernetes. Não grave log em arquivo.
- **Todo erro é logado com contexto**: o que o app tentava, o caminho, quem chamava, o tipo da exceção
  e o stack trace. Nunca `error: null`: a mensagem de uma exceção pode estar vazia, e o tipo e a causa
  precisam aparecer.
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
  | 503 | dependência fora do ar; tente depois |
  | 500 | só o inesperado |

- Um tratador global pega o inesperado, loga e responde com a mensagem genérica traduzida. Os
  exemplos mostram como.

---

## 13. Front: recursos, idioma e caracteres

- **Recursos locais.** Fontes, CSS, JS e mapas ficam em `app/`: nada de CDN, Google Fonts ou script de
  terceiros. A instância do cliente pode não ter internet, e o IS proíbe origem de terceiros nos apps.
  Fonte do sistema (`system-ui`) dispensa arquivo.
- **Idioma da pessoa.** Todo texto que a pessoa lê, inclusive as mensagens de erro, sai de uma tabela
  de mensagens por idioma: pelo menos `pt`, `en` e `es` (espanhol latino-americano neutro), escolhido
  pelo `Accept-Language` (`pt-BR` vira `pt`), com `en` como padrão. O IS põe na frente desse cabeçalho o
  idioma que a pessoa salvou em Minha conta; use o primeiro idioma da lista que o app conhece. A chave
  e o código ficam em inglês.
- **Erro na tela é a `message` do servidor**, já traduzida, num lugar visível perto do que falhou.
  Nunca o `code`, um JSON cru ou "Error: undefined".
- **Só ASCII simples no lugar destes caracteres**, no código, nos templates, nos textos de UI e nos
  `.md` (letras acentuadas do português não entram na regra):

  | Caractere | Code point | Use no lugar |
  |---|---|---|
  | travessão (em dash) | U+2014 | vírgula, parênteses, `-` |
  | meia-risca (en dash) | U+2013 | hífen comum `-` |
  | aspas duplas curvas | U+201C, U+201D | aspas retas `"` |
  | aspas simples curvas | U+2018, U+2019 | aspa reta `'` |
  | seta para a direita | U+2192 | a palavra "para" |
  | seta para a esquerda | U+2190 | a palavra "voltar" |
  | bullet | U+2022 | hífen `-` em listas |
  | ponto médio | U+00B7 | hífen `-` |
  | aproximadamente | U+2248 | a palavra "aproximado" |
  | infinito | U+221E | a palavra "infinito" |

  Diagramas usam ASCII (`-->`, `|`, `+`), não caracteres de desenho de caixa. O `check_pod.py`
  recusa esses caracteres no pacote, e o `scripts/check_ascii.py` confere o repositório.
- A identidade visual dos Agent Apps está no
  [design.md](https://github.com/Scicrop/infinitestack-agent-apps/blob/main/design.md) do agent-apps.

---

## 14. Host de apps (Kubernetes)

Quando o administrador põe o pod num host de apps, o IS monta uma imagem OCI sem docker:

- **base:** a imagem base da linguagem, com usuário 10001;
- **camada:** `app/`, as dependências já resolvidas para Linux x86_64 e o launcher do IS (em Java, o
  jar ou o binário, `web/` e `config/`);
- **envio:** a imagem vai para o registry da instância, referenciada por digest. O runner aplica
  Deployment, Service e Secret.

A imagem é refeita quando a versão do app, o launcher do IS ou a imagem base mudam.

| Cuidado | Por quê |
|---|---|
| dependências enxutas | cada MB vai para o registry e para o nó do cliente; tire o que o código não usa |
| nada compilado no cluster | a imagem é montada no IS; o que precisa de compilação nativa vai pronto para Linux x86_64 |
| sem credencial de banco | dados pela API interna ([seção 8](#8-ambiente-e-credenciais)) |
| raiz somente leitura | [seção 9](#9-disco) |
| sem saída para a internet | o pod só alcança o relay e o DNS; o que precisa de API externa passa pelo IS |

O consumo do pod aparece no IS mesmo sem metrics-server no cluster: o runner lê o `_is/metrics` do
launcher (em Java, do app).

---

## 15. Checklist

- [ ] `./scripts/build-ispz.sh <pod>` passa (regras do `check_pod.py`)
- [ ] tudo o que o app lê está em `app/`; nada lido de `../`
- [ ] páginas com URLs relativas; abrem em `/api/plugins/<id>/` e em todas as subpáginas
- [ ] no IS, identidade só por `X-IS-Identity`; rotas de dados respondem 401 sem ela
- [ ] fora do IS, o app ainda sobe e funciona do jeito de sempre
- [ ] nenhuma credencial, IP ou URL de instância no código, no manifest ou no log
- [ ] grava só em `/tmp`
- [ ] `max_heap_mb` medido com folga; sobe em menos de 90 s
- [ ] erros logados com contexto em stdout; nada interno no navegador; mensagens em `pt`, `en` e `es`
- [ ] sem CDN nem fonte externa; só ASCII simples no lugar dos caracteres proibidos
- [ ] testado na instância **e** num host de apps (`plugininstall -host`), se for para cliente com cluster
- [ ] versão nova a cada mudança; nenhum dado de cliente neste repositório
