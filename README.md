# InfiniteStack Agent Pods

**Agent Pods** são Agent Apps do InfiniteStack (IS) escritos na linguagem e no framework do próprio
time, em vez de Spring Boot: FastAPI, Django, e no futuro Node e PHP. Empacotados como `.ispz`, o IS
os instala, protege e mostra em **Agents › Apps** como qualquer Agent App. Eles rodam:

- **na própria instância do IS**, como processo do back; ou
- **num host de apps**: um cluster Kubernetes do cliente ou de um fornecedor, pareado com o IS
  (`setapphost`). O app vira um pod no namespace `is-apps`, e o navegador continua falando só com o
  IS.

O código do pod é o mesmo nos dois casos.

```
navegador ─► IS (login, RBAC, X-IS-Identity) ─► pod local       (127.0.0.1)
                                             └► runner (mTLS) ─► pod no Kubernetes do cliente
```

Os Agent Apps em Spring Boot e GraalVM continuam em
[infinitestack-agent-apps](https://github.com/Scicrop/infinitestack-agent-apps). Este repositório
traz o contrato, as regras e os exemplos dos Agent Pods.

---

## Linguagens

| Stack | Estado | Como |
|---|---|---|
| **Python + FastAPI** | suportado; testado na instância e no Kubernetes | [`fastapi-demo-pod/`](fastapi-demo-pod/) |
| **Python + Django** (ASGI) | suportado; testado na instância e no Kubernetes | [`django-demo-pod/`](django-demo-pod/) |
| Python + Starlette, Litestar ou outro ASGI | mesmo caminho: `python.entrypoint` aponta para o objeto ASGI | como o FastAPI |
| Python + Flask (WSGI) | precisa de um adaptador ASGI (`asgiref.wsgi.WsgiToAsgi`); não testado | [POD_CONTRACT.md](POD_CONTRACT.md#python) |
| **Node** (Express, Fastify, Next) | **ainda não**: o IS não tem runtime Node | [POD_CONTRACT.md](POD_CONTRACT.md#outras-linguagens-node-e-php) |
| **PHP** (Laravel, Symfony, PHP puro) | **ainda não**: o IS não tem runtime PHP | [POD_CONTRACT.md](POD_CONTRACT.md#outras-linguagens-node-e-php) |
| **Java desktop** (Swing, JavaFX) mostrado no navegador | **ainda não**: precisa de tela virtual no pod e de um runtime próprio | [POD_CONTRACT.md](POD_CONTRACT.md#java-desktop-swing-como-pod) |
| Java web (Spring Boot) num host de apps | **ainda não**: o Spring Boot roda na instância (agent-apps); só pods Python vão para host de apps | [infinitestack-agent-apps](https://github.com/Scicrop/infinitestack-agent-apps) |

"Ainda não" quer dizer que o IS recusa o pacote ou o `-host` (`runtime` aceita `jvm`, `native` e
`python`, e só `python` vai para host de apps). O contrato já diz o que um runtime dessas
linguagens precisa cumprir, para que seja só implementá-lo.

---

## Documentos

| Arquivo | Para quê |
|---|---|
| [POD_CONTRACT.md](POD_CONTRACT.md) | o contrato entre o IS e o pod: pacote, manifest, prefixo, identidade, ambiente, disco, memória, logs, erros, métricas, host de apps |
| [HOW_TO_PORT_AN_EXISTING_APP.md](HOW_TO_PORT_AN_EXISTING_APP.md) | levar para o IS um app web que já existe (o caso mais comum) |
| [AGENTS.md](AGENTS.md) | regras para agentes de código (Claude Code, Codex, Cursor) que trabalham aqui |

O guia de Python em detalhe (SDK `infinitestack_app`, SSE, WebSocket, wheels) está em
[HOW_TO_CREATE_PYTHON_AGENT_APPS.md](https://github.com/Scicrop/infinitestack-agent-apps/blob/main/HOW_TO_CREATE_PYTHON_AGENT_APPS.md),
e a identidade visual em [design.md](https://github.com/Scicrop/infinitestack-agent-apps/blob/main/design.md).

---

## Começar

```sh
cp -r fastapi-demo-pod meu-pod
mv meu-pod/package/fastapi-demo-pod meu-pod/package/meu-pod
# troque plugin_id, name e base_path no plugin-manifest.json; escreva o app em app/
./scripts/build-ispz.sh meu-pod          # confere as regras e gera meu-pod/out/meu-pod-0.1.0.ispz
```

O `build-ispz.sh` roda o [`scripts/check_pod.py`](scripts/check_pod.py) antes de empacotar. Ele
recusa o que o IS recusaria ou o que quebraria depois de instalado: `plugin_id` diferente da pasta,
`base_path` errado, `requires_host_*` falso, falta do `uvicorn`, URL absoluta na página, recurso de
CDN ou fonte externa, credencial no código, arquivo fora de `app/`.

Instalação, como todo `.ispz`: **Admin › Settings › File Manager**, pasta `staging/`, e depois

```sh
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/meu-pod-0.1.0.ispz"
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/meu-pod-0.1.0.ispz -host <host de apps>"
iscli -c "setapphost -app meu-pod -host <host de apps> -confirm"     # mover um pod já instalado
```

---

## Requisitos do IS

| Recurso | Versão do back |
|---|---|
| pod Python na instância | `infinitestack-back#1416` |
| pod num host de apps Kubernetes, `-host`, `setapphost` | `infinitestack-back#1418`, `#1419`; runner 1.0.0 |
| redirect do app volta para o host do IS | `infinitestack-back#1430` |
| consumo do pod sem metrics-server (`_is/metrics`) | `infinitestack-back#1431`; runner 1.1.0 |
