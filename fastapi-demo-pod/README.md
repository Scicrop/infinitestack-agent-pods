# fastapi-demo-pod

Agent Pod em FastAPI com os padrões do [contrato](../POD_CONTRACT.md):

- uma página com o logo horizontal do InfiniteStack e uma animação, servidos pelo `StaticFiles` em `app/static/`, com todo o texto
  no idioma da pessoa;
- quem está logado (`X-IS-Identity`);
- SSE e WebSocket pelo proxy do IS;
- erro tratado, logado em stdout com contexto e respondido no idioma da pessoa (`pt`, `en`);
- tratador global para o inesperado.

```sh
../scripts/build-ispz.sh .        # out/fastapi-demo-pod-0.3.0.ispz
```

Testado na instância e num host de apps Kubernetes, com RSS de ~55 MB.
