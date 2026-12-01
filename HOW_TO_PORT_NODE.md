# Levar um app Node existente para o IS

O que é específico de Node (Express, Fastify) ao seguir o
[HOW_TO_PORT_AN_EXISTING_APP.md](HOW_TO_PORT_AN_EXISTING_APP.md). O runtime Node está em
[NODE.md](NODE.md); o exemplo completo, em [`node-demo-pod/`](node-demo-pod/). No IS, um app Node roda
só num host de apps.

---

## 1. O que muda e o que não muda

| | Fora do IS | No IS |
|---|---|---|
| quem sobe | `npm start` (`node server.js`), como hoje | o launcher do IS importa o app de `node.entrypoint` e cria o servidor |
| porta | a de hoje | a do IS (`IS_APP_PORT`), aberta pelo launcher |
| prefixo | nenhum | `IS_PLUGIN_BASE_PATH` |
| dependências | `npm install` de sempre | `app/node_modules` no pacote, instalado pelo `build-pod.sh` |

---

## 2. Separar o app do `listen`

O launcher importa o módulo e usa o app exportado; quem abre a porta é ele. O módulo exporta o app e
só chama `listen` quando é executado direto, como hoje:

```js
// ESM (package.json com "type": "module")
import express from "express";
import { pathToFileURL } from "node:url";

export const app = express();
// ... routes ...

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  app.listen(process.env.PORT || 3000);   // as today: npm start
}
```

```js
// CommonJS
const express = require("express");
const app = express();
// ... routes ...

module.exports = app;
if (require.main === module) {
  app.listen(process.env.PORT || 3000);   // as today: npm start
}
```

No manifest, `node.entrypoint` é `server.js#app` no ESM e `server.js` no CommonJS (o
`module.exports` vira o export `default`). Uma instância do Fastify também serve: o launcher espera o
`ready()` (NODE.md, seção 2).

---

## 3. Prefixo

As rotas passam a ficar num `Router` montado no prefixo. Fora do IS o prefixo é vazio, e o app
continua em `/`:

```js
const BASE = (process.env.IS_PLUGIN_BASE_PATH || "").replace(/\/+$/, "");
const router = express.Router({ strict: true });
app.set("strict routing", true);

router.use("/static", express.static(path.join(APP_DIR, "static")));
router.get("/", (req, res) => res.send(page(req)));
// ... the routes of today, on router instead of app ...

if (BASE) app.get(BASE, (req, res) => res.redirect(301, `${BASE}/`));
app.use(BASE || "/", router);
```

O `strict routing` evita o loop de redirect do prefixo sem barra (NODE.md, seção 1). Na página, URLs
relativas (POD_CONTRACT.md, seção 5). Um front compilado (Vite, webpack) é gerado com caminhos
relativos (`base: "./"` no Vite), o que também funciona fora do IS. No Fastify, as rotas vão num
plugin registrado com `{ prefix: BASE }`.

---

## 4. Identidade

Copie o [`app/identity.js`](node-demo-pod/package/node-demo-pod/app/identity.js) do `node-demo-pod` (num
projeto CommonJS, troque os `export` por `module.exports`). Ao lado dele, a regra de
[HOW_TO_PORT_AN_EXISTING_APP.md, seção 5](HOW_TO_PORT_AN_EXISTING_APP.md#5-identidade-no-is-e-fora-dele):

```js
import { HEADER, IdentityError, verifyIdentity } from "./identity.js";

/** The caller: X-IS-Identity inside the IS, APP_DEV_USER outside it; IdentityError (401) otherwise. */
export function currentIdentity(req) {
  if (process.env.IS_APP_IDENTITY_KEY) return verifyIdentity(req.get(HEADER));
  const user = process.env.APP_DEV_USER;
  if (user) return { user_id: user, username: user, role: process.env.APP_DEV_ROLE || "USER", principal_type: "user" };
  throw new IdentityError("outside the IS and APP_DEV_USER is not set");
}

/** Express middleware: req.identity, or a 401 through the error handler. */
export function requireUser(req, res, next) {
  try {
    req.identity = currentIdentity(req);
    next();
  } catch (e) {
    next(e);
  }
}
```

O 401 no idioma da pessoa vem do *middleware* de erro (NODE.md, seção 5). Um app que já tem login
(sessão, Passport) mantém o login fora do IS e usa o `requireUser` quando `IS_APP_IDENTITY_KEY` estiver
definida.

---

## 5. Configuração e dados

- Valores que mudam entre ambientes: `process.env.X ?? "valor de hoje"`.
- Arquivos que o app lê, a partir da pasta do módulo, nunca do `process.cwd()`:
  `const APP_DIR = path.dirname(fileURLToPath(import.meta.url))` (ESM) ou `__dirname` (CommonJS).
- Gravação: `os.tmpdir()` no IS, a pasta de hoje fora dele:
  `const WORK_DIR = process.env.IS_PLUGIN_BASE_PATH ? os.tmpdir() : path.join(APP_DIR, "work")`.
- Banco: a seção 6 do [guia geral](HOW_TO_PORT_AN_EXISTING_APP.md#6-configuração-dados-e-disco).

---

## 6. Empacotar

No `infinitestack/build-pod.sh` ([HOW_TO_PORT_AN_EXISTING_APP.md, seção 3](HOW_TO_PORT_AN_EXISTING_APP.md#3-a-pasta-infinitestack-no-projeto)),
o `prepare_app` copia o código sem `node_modules`, compila o front se houver, e instala as dependências
de produção na imagem do Node, para Linux x86_64, como o
[`node-demo-pod/scripts/build.sh`](node-demo-pod/scripts/build.sh):

```sh
prepare_app() {
    rsync -a --exclude node_modules --exclude .git --exclude /build --exclude /infinitestack \
        "$project/" "$package/app/"
    docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -e npm_config_cache=/tmp/npm \
        -v "$package/app":/app -w /app node:22-bookworm-slim \
        npm ci --omit=dev --ignore-scripts --no-audit --no-fund >/dev/null
}
```

Um front com build (`npm run build`) roda antes, com as dependências de desenvolvimento, e só o
resultado vai para `app/`. No manifest, `"runtime": "node"` e `"node": { "entrypoint": "..." }`
([seção 2](#2-separar-o-app-do-listen)).

---

## 7. Testar como o IS roda, sem o IS

O [`node-demo-pod/dev/is_app_host.mjs`](node-demo-pod/dev/is_app_host.mjs) é uma cópia do launcher do IS:

```sh
p=build/ispz/package/<plugin_id>
env IS_PLUGIN_INSTALL_PATH=$PWD/$p IS_PLUGIN_BASE_PATH=/api/plugins/<plugin_id> IS_PLUGIN_ID=<plugin_id> \
    IS_NODE_ENTRYPOINT=server.js#app IS_APP_PORT=18800 IS_APP_MAX_MEMORY_MB=<max_heap_mb> APP_DEV_USER=dev \
    node <agent-pods>/node-demo-pod/dev/is_app_host.mjs
```

Abra `http://127.0.0.1:18800/api/plugins/<plugin_id>/`. Depois, `npm start` de novo: o app continua em
`/`, na porta de sempre.

---

## 8. Problemas específicos

Os comuns estão no [guia geral](HOW_TO_PORT_AN_EXISTING_APP.md#10-problemas-comuns).

| Sintoma | Causa | Correção |
|---|---|---|
| `EADDRINUSE`, ou o app abre uma segunda porta no IS | `listen` chamado ao importar o módulo | [seção 2](#2-separar-o-app-do-listen) |
| `node.entrypoint ... is not an Express app, a Fastify instance or a (req, res) handler` | o export nomeado não existe, ou é CommonJS com `#app` | [seção 2](#2-separar-o-app-do-listen) |
| redirect em loop no prefixo | sem `strict routing` | [seção 3](#3-prefixo) |
| `Cannot find package` no pod | `node_modules` fora do pacote, ou dependência só em `devDependencies` | [seção 6](#6-empacotar) |
| módulo nativo falha ao carregar no pod | compilado para outro sistema | instalar na imagem do Node ([seção 6](#6-empacotar)) |
