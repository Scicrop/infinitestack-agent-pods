# php-demo-pod

Agent Pod em PHP, sem framework e sem dependências. Ele mostra:

- uma página com o logo horizontal do InfiniteStack e uma animação, servidos de `app/public/assets/`;
- quem está logado, conferindo o `X-IS-Identity` com `hash_hmac` (`app/src/Identity.php`);
- erros com contexto no log e respondidos no idioma da pessoa (`pt`, `en`), com `app/src/Messages.php`.

**Roda só num host de apps** ([PHP.md](../PHP.md)): testado instalado pelo IS num k3s e aberto pelo
navegador. Localmente, `dev/run.sh` monta o mesmo arranjo: nginx na frente, PHP-FPM atrás, o pod em
`/api/plugins/php-demo-pod/` e o `SCRIPT_NAME` com o prefixo.

```sh
dev/run.sh up       # http://127.0.0.1:18803/api/plugins/php-demo-pod/
dev/run.sh down
../scripts/build-ispz.sh .        # confere as regras e gera out/php-demo-pod-0.1.0.ispz
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/php-demo-pod-0.1.0.ispz -host <host de apps>"
```

| Arquivo | O quê |
|---|---|
| `app/public/index.php` | *front controller*: rotas `/` (página), `/me` (identidade), 404 traduzido e o tratador de erro global |
| `app/public/assets/` | o logo (SVG) e a animação (GIF), servidos direto pelo nginx |
| `dev/nginx.conf` | prefixo, arquivos estáticos e `SCRIPT_NAME` |
| `dev/php-fpm-pod.conf` | `clear_env = no`, sem o qual o PHP não enxerga as variáveis do IS; erros para o log do pod |
