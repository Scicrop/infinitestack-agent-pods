# node-demo-pod

Agent Pod em Node.js e Express. Ele mostra:

- uma página com o logo horizontal do InfiniteStack e uma animação, servidos pelo `express.static` de
  `app/static/`, com todo o texto no idioma da pessoa;
- quem está logado, conferindo o `X-IS-Identity` com `crypto.createHmac` e `timingSafeEqual`
  (`app/identity.js`);
- erros com contexto no log e respondidos no idioma da pessoa (`app/messages.js`), por um *middleware*
  de erro registrado por último.

**Roda só num host de apps** ([NODE.md](../NODE.md)): testado instalado pelo IS num k3s e aberto pelo
navegador. Localmente, `dev/run.sh` o serve com `dev/is_app_host.mjs`, uma cópia do launcher do IS.

```sh
dev/run.sh                 # http://127.0.0.1:18805/api/plugins/node-demo-pod/
scripts/build.sh           # npm ci --omit=dev numa cópia, confere as regras, out/node-demo-pod-0.1.0.ispz
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/node-demo-pod-0.1.0.ispz -host <host de apps>"
```

O IS não roda npm: o `scripts/build.sh` instala as dependências com `npm ci --omit=dev` na imagem
`node:22-bookworm-slim` (Linux x86_64) e o pacote leva `app/node_modules`.
