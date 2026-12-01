# Agent Pod em Node

**Estado: suportado num host de apps** (`infinitestack-back#1434`). Um pod Node roda **só** num host
de apps: o contêiner do back não tem Node. Instalado sem `-host`, ele fica parado até o `setapphost`, e
não volta para a instância. As regras de todo pod estão em [POD_CONTRACT.md](POD_CONTRACT.md).

Exemplo: [`node-demo-pod/`](node-demo-pod/), Express, instalado pelo IS num host de apps k3s e aberto
pelo navegador. Localmente, roda com [`node-demo-pod/dev/is_app_host.mjs`](node-demo-pod/dev/is_app_host.mjs),
uma cópia do launcher do IS.

---

## 1. Padrão recomendado

| Escolha | Recomendação | Por quê |
|---|---|---|
| runtime | **Node.js na versão LTS ativa**, rodando com `node` | é o que o mercado usa em produção; PM2 e nodemon não entram, porque quem reinicia o processo é o Kubernetes |
| framework de referência | **Express** | o mais usado e o mais conhecido pelos times, com o maior ecossistema |
| alternativas aceitas | **Fastify** (desempenho), **NestJS** (estrutura de projeto, sobre Express ou Fastify), **Next.js** (front React com servidor) | para o IS, todos são um servidor HTTP Node |
| gerenciador de pacotes | **npm** com `package-lock.json` | o lock garante a mesma árvore no build da imagem |

No Express, ligue o `strict routing` (`app.set("strict routing", true)`): sem ele, `/x` e `/x/` são a
mesma rota, e o redirect do prefixo sem barra para o prefixo com barra responde também a própria
página, num loop de redirects.

Pacotes com módulo nativo (compilado em C ou C++, como `bcrypt` ou `sharp`) são o ponto de atenção:
precisam ser instalados para Linux x86_64. Prefira as versões só em JavaScript (`bcryptjs`, por
exemplo).

---

## 2. As três peças do host, em Node

| Peça | Desenho |
|---|---|
| launcher | `is_app_host.mjs`, do IS: importa o app do `node.entrypoint` (um `app` do Express, uma instância do Fastify ou um `handler(req, res)`; um módulo que exporta também `upgrade(req, socket, head)` recebe os upgrades de WebSocket), cria o servidor HTTP em `IS_APP_BIND:IS_APP_PORT`, responde `api/runtime-health` e `_is/metrics` sem chamar o app e encerra o processo acima do teto de RSS (`process.memoryUsage().rss`, conferido a cada 5 s). O `--max-old-space-size` não basta, porque limita só o heap do V8, não o processo |
| prefixo | o caminho chega inteiro, como em Python; o app monta as rotas sob `process.env.IS_PLUGIN_BASE_PATH` (`app.use(base, router)` no Express, `prefix` no `register` do Fastify, `setGlobalPrefix` no NestJS). O Next.js precisa do prefixo no build: `basePath: "/api/plugins/<id>"` no `next.config.js` |
| identidade | o app confere o `X-IS-Identity` (HMAC-SHA256 com `crypto.createHmac` e `crypto.timingSafeEqual`); o `app/identity.js` do `node-demo-pod` é a referência, com `requireUser()` para Express |

---

## 3. Manifest

```json
"runtime": "node",
"node": { "entrypoint": "server.js#app" },
"resources": { "max_heap_mb": 192 }
```

`server.js#app` é o arquivo e o nome exportado, relativos a `app/`; sem `#export`, o export
`default`. O `app/package.json` é obrigatório, e o `app/package-lock.json` também, para o build.

---

## 4. Dependências e imagem

- **O pacote leva `app/node_modules`.** O IS não roda npm: o build do pod roda
  `npm ci --omit=dev` dentro da imagem `node:22-bookworm-slim` (Linux x86_64), como faz o
  `node-demo-pod/scripts/build.sh`. Assim um módulo com código nativo sai compilado para o pod.
- **Alternativa:** empacotar o app num arquivo só, com `esbuild --bundle --platform=node`, e mandar
  `app/` sem `node_modules`.
- **Imagem base:** `infinitestack-nodeapp-base` (Node 22 slim, Debian, uid 10001). O IS monta a imagem
  do app com ela, o `app/` e o launcher, sem docker.

---

## 5. Erros e idioma

O mesmo padrão do [contrato](POD_CONTRACT.md#12-logs-e-erros):

```js
// Error middleware, registered last.
app.use((err, req, res, next) => {
  if (err instanceof AppError) {
    return res.status(err.status).json({ code: err.code, message: message(req, err.key) });
  }
  console.error(`Unhandled error | method: ${req.method} | path: ${req.originalUrl}`, err);  // stack included
  res.status(500).json({ code: "INTERNAL_ERROR", message: message(req, "unexpected") });
});
```

As mensagens ficam num `messages.js` por idioma (`pt`, `en`), escolhidas pelo `Accept-Language`. O
log vai para stdout com `console`, ou com o `pino` em JSON.

---

## 6. Como instalar

```sh
node-demo-pod/scripts/build.sh      # out/node-demo-pod-<versão>.ispz, com app/node_modules
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/node-demo-pod-0.1.0.ispz -host <host de apps>"
```
