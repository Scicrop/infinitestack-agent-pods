# Agent Pod em Node

**Estado: planejado.** O IS ainda não tem runtime Node: um manifest com `runtime: "node"` é recusado.
Este documento fixa o desenho, para que o runtime seja só implementação. As regras de todo pod estão
em [POD_CONTRACT.md](POD_CONTRACT.md).

---

## 1. Padrão recomendado

| Escolha | Recomendação | Por quê |
|---|---|---|
| runtime | **Node.js na versão LTS ativa**, rodando com `node` | é o que o mercado usa em produção; PM2 e nodemon não entram, porque quem reinicia o processo é o Kubernetes |
| framework de referência | **Express** | o mais usado e o mais conhecido pelos times, com o maior ecossistema |
| alternativas aceitas | **Fastify** (desempenho), **NestJS** (estrutura de projeto, sobre Express ou Fastify), **Next.js** (front React com servidor) | para o IS, todos são um servidor HTTP Node |
| gerenciador de pacotes | **npm** com `package-lock.json` | o lock garante a mesma árvore no build da imagem |

Pacotes com módulo nativo (compilado em C ou C++, como `bcrypt` ou `sharp`) são o ponto de atenção:
precisam ser instalados para Linux x86_64. Prefira as versões só em JavaScript (`bcryptjs`, por
exemplo).

---

## 2. As três peças do host, em Node

| Peça | Desenho |
|---|---|
| launcher | `is_app_host.mjs`, do IS: importa o app do `node.entrypoint` (um `app` do Express ou do Fastify, ou um `handler(req, res)`), cria o servidor HTTP em `IS_APP_BIND:IS_APP_PORT`, responde `api/runtime-health` e `_is/metrics` sem chamar o app e encerra o processo acima do teto de RSS (`process.memoryUsage().rss`, conferido a cada 5 s). O `--max-old-space-size` não basta, porque limita só o heap do V8, não o processo |
| prefixo | o caminho chega inteiro, como em Python; o app monta as rotas sob `process.env.IS_PLUGIN_BASE_PATH` (`app.use(base, router)` no Express, `prefix` no `register` do Fastify, `setGlobalPrefix` no NestJS). O Next.js precisa do prefixo no build: `basePath: "/api/plugins/<id>"` no `next.config.js` |
| SDK | pacote `@infinitestack/app`, do IS: `verifyIdentity(token)` (HMAC-SHA256 com `crypto.createHmac` e `crypto.timingSafeEqual`), um *middleware* `requireUser()` para Express e Fastify e o `ISClient` para a API interna |

---

## 3. Manifest (proposto)

```json
"runtime": "node",
"node": { "entrypoint": "server.js#app" },
"resources": { "max_heap_mb": 192 }
```

`server.js#app` é o arquivo e o nome exportado, relativos a `app/`. O `app/package.json` e o
`app/package-lock.json` são obrigatórios.

---

## 4. Dependências e imagem

- **Na imagem do pod:** o IS roda `npm ci --omit=dev` para Linux x86_64 ao montar a imagem, sem
  rodar nada no cluster. Imagem base: `infinitestack-nodeapp-base` (Node LTS slim, Debian, uid 10001).
- **Alternativa sem instalação:** empacotar o app num arquivo só, com `esbuild --bundle --platform=node`,
  e mandar `app/` sem `node_modules`.
- **Na instância:** o contêiner do back não tem Node. Um pod Node rodaria só em host de apps, até que
  o back passe a trazer Node.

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

## 6. O que falta no IS

1. o runtime `node` no back: validação do manifest, ambiente e subida;
2. o launcher `is_app_host.mjs` e o SDK `@infinitestack/app`;
3. a imagem base `infinitestack-nodeapp-base` e o `npm ci` na montagem da imagem;
4. um `node-demo-pod` (Express) neste repositório, testado na instância (se houver Node) e num host de
   apps.
