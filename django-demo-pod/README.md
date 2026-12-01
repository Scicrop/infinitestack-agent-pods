# django-demo-pod

Agent Pod em Django (ASGI, `demo_site.asgi:application`):

- uma página com o logo horizontal do InfiniteStack e uma animação, servidos por uma view que só lê `app/static/` (o Django não serve estáticos com `DEBUG = False`), com todo o texto
  no idioma da pessoa;
- quem está logado (`X-IS-Identity`);
- erro tratado, logado em stdout com contexto e respondido no idioma da pessoa (`pt`, `en`).

O que muda num projeto Django para virar pod está em `app/demo_site/settings.py`:

- `ALLOWED_HOSTS`;
- sem banco, admin nem sessões;
- `SECRET_KEY` do ambiente;
- `LOGGING` para stdout, porque com `DEBUG = False` o Django não loga erro no console.

O prefixo do IS chega como `root_path`, e o Django o usa como `SCRIPT_NAME`.

```sh
../scripts/build-ispz.sh .        # out/django-demo-pod-0.3.0.ispz
```

Testado na instância e num host de apps Kubernetes, com RSS de ~50 MB.
