# InfiniteStack Agent Pods

**Agent Pods** são Agent Apps do InfiniteStack (IS) escritos na linguagem e no framework do próprio
time: Python (FastAPI, Django), Java (Spring Boot, de preferência compilado com GraalVM), Node e PHP.
Empacotados como `.ispz`, o IS os instala, protege e mostra em **Agents > Apps** como qualquer Agent
App. Eles rodam:

- **na própria instância do IS**, como processo do back; ou
- **num host de apps**: um cluster Kubernetes do cliente ou de um fornecedor, pareado com o IS
  (`setapphost`). O app vira um pod no namespace `is-apps`, e o navegador continua falando só com o
  IS.

```
navegador --> IS (login, RBAC, X-IS-Identity) --+--> pod na instância (127.0.0.1)
                                                |
                                                +--> runner (mTLS) --> pod no Kubernetes do cliente
```

O código do pod é o mesmo nos dois lugares. Os Agent Apps tradicionais em Spring Boot estão em
[infinitestack-agent-apps](https://github.com/Scicrop/infinitestack-agent-apps). Este repositório
traz o contrato, as regras e os exemplos dos Agent Pods.

---

## Linguagens

| Linguagem | Na instância | Num host de apps | Documento | Exemplos |
|---|---|---|---|---|
| **Python** (FastAPI, Django, outros ASGI) | suportado | suportado | [PYTHON.md](PYTHON.md) | [`fastapi-demo-pod/`](fastapi-demo-pod/), [`django-demo-pod/`](django-demo-pod/) |
| **Java** (Spring Boot; GraalVM native recomendado) | suportado | suportado | [JAVA.md](JAVA.md) | [`java-demo-pod/`](java-demo-pod/) |
| **Node** (Express; Fastify, NestJS, Next.js) | não | suportado | [NODE.md](NODE.md) | [`node-demo-pod/`](node-demo-pod/) |
| **PHP** (nginx + PHP-FPM; Laravel, Symfony) | não | suportado | [PHP.md](PHP.md) | [`php-demo-pod/`](php-demo-pod/) |
| **Externo** (qualquer linguagem; o cliente implanta) | não | não | [EXTERNAL.md](EXTERNAL.md) | [`external-demo-pod/`](external-demo-pod/) (FastAPI) |

Node e PHP rodam só num host de apps: o contêiner do back não tem esses runtimes. Instalado sem
`-host`, um pod Node ou PHP fica parado até o `setapphost`, e nunca volta para a instância.

---

## Documentos

| Arquivo | Para quê |
|---|---|
| [POD_CONTRACT.md](POD_CONTRACT.md) | o contrato entre o IS e o pod, em qualquer linguagem: pacote, manifest, prefixo, identidade, ambiente, disco, memória, logs, erros, idioma, caracteres, host de apps |
| [PYTHON.md](PYTHON.md), [JAVA.md](JAVA.md), [NODE.md](NODE.md), [PHP.md](PHP.md) | o que é específico de cada linguagem: servidor, prefixo, identidade, dependências, imagem base |
| [HOW_TO_PORT_AN_EXISTING_APP.md](HOW_TO_PORT_AN_EXISTING_APP.md) | levar para o IS um app web que já existe, sem perder o jeito como ele roda nos ambientes do time: a parte comum a todas as linguagens |
| [HOW_TO_PORT_FASTAPI.md](HOW_TO_PORT_FASTAPI.md), [HOW_TO_PORT_DJANGO.md](HOW_TO_PORT_DJANGO.md), [HOW_TO_PORT_JAVA.md](HOW_TO_PORT_JAVA.md), [HOW_TO_PORT_NODE.md](HOW_TO_PORT_NODE.md), [HOW_TO_PORT_PHP.md](HOW_TO_PORT_PHP.md) | a migração em cada tecnologia |
| [EXTERNAL.md](EXTERNAL.md) | app externo, implantado e operado pelo cliente com o pipeline dele; o IS só autentica e encaminha. Diz o que já está no IS e o que é proposta |
| [AGENTS.md](AGENTS.md) | regras para agentes de código (Claude Code, Codex, Cursor) que trabalham aqui |

A identidade visual dos apps está no
[design.md](https://github.com/Scicrop/infinitestack-agent-apps/blob/main/design.md) do agent-apps.

---

## Começar (Python)

```sh
cp -r fastapi-demo-pod meu-pod
mv meu-pod/package/fastapi-demo-pod meu-pod/package/meu-pod
# troque plugin_id, name e base_path no plugin-manifest.json; escreva o app em app/
./scripts/build-ispz.sh meu-pod          # confere as regras e gera meu-pod/out/meu-pod-0.1.0.ispz
```

O `build-ispz.sh` roda o [`scripts/check_pod.py`](scripts/check_pod.py) antes de empacotar. Ele recusa
o que o IS recusaria ou o que quebraria depois de instalado: `plugin_id` diferente da pasta,
`base_path` errado, `requires_host_*` falso, falta do `uvicorn`, URL absoluta na página, CDN ou fonte
externa, credencial no código, arquivo fora de `app/` e os caracteres tipográficos proibidos.

Instalação, como todo `.ispz`: **Admin > Settings > File Manager**, pasta `staging/`, e depois

```sh
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/meu-pod-0.1.0.ispz"
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/meu-pod-0.1.0.ispz -host <host de apps>"
iscli -c "setapphost -app meu-pod -host <host de apps> -confirm"     # mover um pod já instalado
```

---

## Requisitos do IS

| Recurso | Versão |
|---|---|
| pod Python na instância | `infinitestack-back#1416` |
| pod num host de apps Kubernetes, `-host`, `setapphost` | `infinitestack-back#1418` e `#1419`; runner 1.0.0 |
| redirect do app volta para o host do IS | `infinitestack-back#1430` |
| consumo do pod sem metrics-server (`_is/metrics`) | `infinitestack-back#1431`; runner 1.1.0 |
| Java (`jvm`, `native`) num host de apps | `infinitestack-back#1433` |
| Node num host de apps | `infinitestack-back#1434` |
| PHP num host de apps | `infinitestack-back#1435` |
| app externo (`runtime: external`, `plugininstall -url`, `setappurl`), fatia mínima | `infinitestack-back` f579ea43 (EXTERNAL.md) |
| app externo com `verifies_identity: true` (chave fixa, `appsecrets`) | `infinitestack-back#1484` |
