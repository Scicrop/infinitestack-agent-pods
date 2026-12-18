# AGENTS.md

Instruções para agentes de código (Claude Code, Codex, Cursor etc.) que trabalham neste repositório.
O contrato completo está em [POD_CONTRACT.md](POD_CONTRACT.md). Este arquivo resume o que **não pode
ser violado** e como trabalhar aqui.

## O que é este repo

Contrato, regras e exemplos de **Agent Pods**: Agent Apps do InfiniteStack (IS) escritos na
linguagem do próprio time (Python, Java, Node e PHP), empacotados como `.ispz`, que rodam na
instância ou num host de apps Kubernetes (Node e PHP só no host de apps). Repositório **público**. O que é específico de
cada linguagem está em `PYTHON.md`, `JAVA.md`, `NODE.md` e `PHP.md`.

| Diretório | `plugin_id` | Stack |
|---|---|---|
| `fastapi-demo-pod` | `fastapi-demo-pod` | Python, FastAPI |
| `django-demo-pod` | `django-demo-pod` | Python, Django (ASGI) |
| `php-demo-pod` | `php-demo-pod` | PHP sem framework; só em host de apps; local com `dev/run.sh` |
| `java-demo-pod` | `java-demo-pod` | Spring Boot, GraalVM native; instância e host de apps; build com `scripts/build.sh native` |
| `node-demo-pod` | `node-demo-pod` | Node.js e Express; só em host de apps; build com `scripts/build.sh` (leva `node_modules`) |
| `external-demo-pod` | `external-demo-pod` | app externo (o cliente implanta): pacote sem código, `service/` FastAPI conferindo o `X-IS-Identity`; testes com `pytest tests` |
| `scripts/` | | `build-ispz.sh`, `check_pod.py` e `check_ascii.py`, compartilhados |

Cada pod é independente: `<pod>/package/<plugin_id>/` é o conteúdo do `.ispz`. Trabalhe dentro do
pod afetado e não altere outros de carona.

## Build

```sh
./scripts/build-ispz.sh <pod>      # check_pod.py + checksums + <pod>/out/<plugin_id>-<versão>.ispz
```

O build só passa quando o `check_pod.py` passa. Não contorne a verificação: se uma regra precisa
mudar, ela muda no `POD_CONTRACT.md` e no `check_pod.py` no mesmo PR.

## Regras invioláveis

1. **Só o que o IS roda.** Runtimes: `python` (ASGI), `jvm`, `native`, `node` e `php`. Node e PHP
   rodam só num host de apps, e o pacote leva as dependências (`app/node_modules`, `app/vendor`): o IS
   não roda npm nem Composer. `external` é o app que o cliente implanta e o IS só encaminha
   ([EXTERNAL.md](EXTERNAL.md)): pacote sem `app/`, `external.verifies_identity` explícito.
2. **Manifest:** `base_path` = `/api/plugins/<plugin_id>`, com `plugin_id` igual ao nome da pasta.
   `requires_host_authentication`, `requires_host_authorization` e `requires_host_datasource` são
   `true`. `allows_own_*` são `false`.
3. **Tudo o que o app lê fica em `app/`.** Nada lido de `../`.
4. **Prefixo:** rotas a partir de `/`; páginas com URLs relativas; nunca `/api/plugins/<id>` fixo.
5. **Reservados ao host:** `<prefixo>/api/runtime-health` e `<prefixo>/_is/...`. Não crie rotas aí.
6. **Identidade só por `X-IS-Identity`.** O app não tem login, sessão nem usuários próprios.
7. **Credenciais vêm do ambiente.** Nenhuma senha, chave, token, IP ou URL de instância no código,
   no manifest, no log ou em exemplo.
8. **Disco:** grava só em `/tmp`.
9. **Erros:** logados em stdout com contexto, tipo e causa, nunca `error: null`. Ao navegador vão só
   um `code` e uma `message` traduzida (`pt`, `en` e `es`), com o status HTTP certo. Nada de stack trace
   na resposta.
10. **Recursos locais:** nada de CDN, Google Fonts ou script de terceiros.
11. **Só ASCII simples** no lugar de travessão, meia-risca, aspas curvas, setas, bullet, ponto médio,
    "aproximadamente" e "infinito", no código, nos templates, nos textos de UI e nos `.md`. A tabela
    está no [POD_CONTRACT.md](POD_CONTRACT.md#13-front-recursos-idioma-e-caracteres). Diagramas em
    ASCII (`-->`, `|`, `+`). Confira com `python3 scripts/check_ascii.py` antes do commit.

## Privacidade (repositório público)

- **Nenhum dado, nome, tabela, projeto ou código de cliente** entra aqui, nem em exemplo, teste,
  commit ou PR. Exemplos usam nomes genéricos (`previsao-demo`, `https://is.example.local`).
- Pacote de cliente é montado fora deste repo. O `.gitignore` deixa `out/`, `*.ispz`, parquet, CSV
  e modelos de fora.

## Idioma

Código, comentários, logs, chaves de mensagem e textos de UI no código-fonte em **inglês**. As
mensagens para a pessoa vêm da tabela de idiomas (`pt`, `en`, `es`). A documentação `.md` é em pt-BR.

## Versionamento

Toda mudança num pod que vai para o IS sobe a `version` do manifest (semver). Versão instalada não é
sobrescrita.

## Git

- Conventional Commits em pt-BR, com escopo = pod: `feat(django-demo-pod): ...`,
  `docs(contrato): ...`.
- Branch e PR contra `main`. Não faça commit, push nem bump de versão sem pedido explícito.
- **Commits, PRs e comentários nunca são assinados por um agente**: nada de `Co-Authored-By` de IA
  nem "Generated with ...". A autoria é a identidade git configurada na máquina de quem pediu.

## Checklist antes de dar a tarefa por concluída

- [ ] `./scripts/build-ispz.sh <pod>` passa
- [ ] `python3 scripts/check_ascii.py` passa
- [ ] testado com o launcher do IS e o prefixo (o guia de migração da tecnologia, listado no [HOW_TO_PORT_AN_EXISTING_APP.md](HOW_TO_PORT_AN_EXISTING_APP.md))
- [ ] erros: log com contexto, resposta traduzida, sem detalhe interno
- [ ] nenhum dado ou nome de cliente; nenhuma credencial
- [ ] `POD_CONTRACT.md` atualizado se a regra mudou
