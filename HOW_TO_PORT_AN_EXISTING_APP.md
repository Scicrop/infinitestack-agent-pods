# Como levar um app existente para o IS como Agent Pod

O caso mais comum: um time (o cliente, um fornecedor, um cientista de dados) já tem um app web que
roda nos ambientes dele, de desenvolvimento, homologação e teste, e quer usá-lo também dentro do IS,
na instância ou no Kubernetes do cliente. Este guia é a parte comum a todas as linguagens. O que é
de cada tecnologia está no guia dela:

| Tecnologia | Guia de migração | Runtime |
|---|---|---|
| Python, FastAPI (e outros ASGI) | [HOW_TO_PORT_FASTAPI.md](HOW_TO_PORT_FASTAPI.md) | [PYTHON.md](PYTHON.md) |
| Python, Django | [HOW_TO_PORT_DJANGO.md](HOW_TO_PORT_DJANGO.md) | [PYTHON.md](PYTHON.md) |
| Java, Spring Boot (JVM ou GraalVM native) | [HOW_TO_PORT_JAVA.md](HOW_TO_PORT_JAVA.md) | [JAVA.md](JAVA.md) |
| Node (Express, Fastify) | [HOW_TO_PORT_NODE.md](HOW_TO_PORT_NODE.md) | [NODE.md](NODE.md) |
| PHP (sem framework, Laravel, Symfony) | [HOW_TO_PORT_PHP.md](HOW_TO_PORT_PHP.md) | [PHP.md](PHP.md) |

As regras que o pod cumpre estão em [POD_CONTRACT.md](POD_CONTRACT.md). Este guia não as repete:
diz como chegar a elas sem perder o jeito como o app roda hoje.

---

## 1. Princípio: um código, as duas formas de rodar

O app continua rodando **sem o IS**, nos ambientes do time, exatamente como roda hoje: o mesmo
comando, a mesma configuração, o mesmo banco, o mesmo login, se houver. O **mesmo código** também
gera o `.ispz`. Não há um fork "versão IS", nem um projeto copiado.

Quem decide a forma de rodar é o **ambiente**, nunca uma flag mantida à mão. O IS sempre define
`IS_PLUGIN_BASE_PATH` e `IS_APP_IDENTITY_KEY` (POD_CONTRACT.md, seção 8). Sem elas, o app está fora
do IS e se comporta como sempre se comportou.

| | Fora do IS (dev, homologação, teste) | No IS (pod) |
|---|---|---|
| quem sobe o processo | o comando de sempre | o launcher do IS ou o entrypoint da imagem |
| prefixo | nenhum: o app está em `/` | `/api/plugins/<plugin_id>/` |
| quem está chamando | o login de sempre, ou o usuário de desenvolvimento da [seção 5](#5-identidade-no-is-e-fora-dele) | o `X-IS-Identity` |
| configuração | os arquivos e variáveis de sempre | as variáveis do IS |
| dados | o banco e os arquivos de sempre | a API interna do IS e o que está em `app/` |
| disco | onde o app grava hoje | `app/` só leitura; grava só em `/tmp` |

Cada mudança no código é uma destas: **ler do ambiente com o valor de hoje como padrão**, ou **usar
o que o IS manda quando ele mandar**. Toda mudança é testada nas duas formas antes do commit.

Quando o código não pode ser mudado (um fornecedor que só entrega o zip), o mesmo vale, aplicado por
um **script de adaptação** que lê o projeto, monta o pacote numa cópia e faz ali as mudanças dos
guias. A cada versão nova, o script roda de novo. As mudanças que o fornecedor puder adotar no
código dele vão como sugestão, e o script diminui.

---

## 2. Antes de mexer: medir como o app roda hoje

Suba o app do jeito do time e anote:

- como sobe e em que porta;
- quanto de memória usa depois de abrir as telas mais pesadas (`ps -o rss= -p <pid>`);
- quanto tempo leva para ficar pronto (o IS espera 90 s: POD_CONTRACT.md, seção 11);
- o que lê do disco e de onde, e onde grava;
- de onde vêm os dados (banco, arquivos, APIs) e com que credenciais;
- o que a página pede, procurando URLs absolutas e externas:
  ```sh
  grep -rnoE "(href|src|action)=\"/[^\"]*|fetch\(\`?[\"'\`]/[^\"'\`]*|https?://[^\"' )]+" <pastas de HTML, JS e templates>
  ```

Esses números viram o `max_heap_mb` do manifest e o roteiro de testes da [seção 9](#9-gerar-instalar-e-conferir).

Um zip vindo do Windows pode trazer pastas somente leitura: se a extração falhar, rode
`chmod -R u+w` na cópia. Um zip interrompido deixa arquivos com 0 byte: `find . -type f -size 0`.

---

## 3. A pasta `infinitestack/` no projeto

O suporte ao IS fica numa pasta própria, dentro do projeto do time. O resto do projeto não muda de
lugar:

```
meu-projeto/                      o projeto como é hoje
  ...
  infinitestack/
    plugin-manifest.json          POD_CONTRACT.md, seção 4
    config/plugin-permissions.json
    build-pod.sh                  monta o pacote e gera o .ispz
    out/                          o .ispz gerado (fora do git)
```

O `config/plugin-permissions.json` padrão, para um app aberto a todo usuário que o IS deixa entrar:

```json
{ "allowed_roles": ["ADMIN", "SCICROP", "USER"], "inherits_host_authorization": true, "manages_own_roles": false, "manages_own_permissions": false }
```

O `build-pod.sh` monta o pacote numa pasta de trabalho e o confere e empacota com o
`scripts/build-ispz.sh` deste repositório: as mesmas regras do `check_pod.py` que valem para os
exemplos. Só a função `prepare_app` muda de uma tecnologia para outra, e o guia de cada uma diz o
que vai nela:

```sh
#!/usr/bin/env bash
# Builds infinitestack/out/<plugin_id>-<version>.ispz from this project.
#   AGENT_PODS=<clone of Scicrop/infinitestack-agent-pods> infinitestack/build-pod.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"               # <project>/infinitestack
project="$(cd "$here/.." && pwd)"
agent_pods="${AGENT_PODS:?set AGENT_PODS to a clone of Scicrop/infinitestack-agent-pods}"
plugin_id="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["plugin_id"])' "$here/plugin-manifest.json")"
stage="$project/build/ispz"
package="$stage/package/$plugin_id"

rm -rf "$stage"
mkdir -p "$package/app"
cp "$here/plugin-manifest.json" "$package/"
cp -R "$here/config" "$package/"

prepare_app() {
    : # the technology's guide: what goes to $package/app (and, for Java, to $package/web)
}
prepare_app

"$agent_pods/scripts/build-ispz.sh" "$stage"
mkdir -p "$here/out"
mv "$stage"/out/*.ispz "$here/out/"
```

No `.gitignore` do projeto: `build/` e `infinitestack/out/`. O pacote nunca leva credencial nem
`.env` do time: a configuração no IS vem do ambiente.

---

## 4. Prefixo

No IS o app é servido em `/api/plugins/<plugin_id>/`; fora dele, em `/`. As regras estão no
POD_CONTRACT.md, seção 5: o servidor recebe o prefixo do framework e monta rotas, links e redirects
com ele; a página usa só URLs relativas. Como cada framework recebe o prefixo, e o que fazer quando
o app hoje escreve URLs absolutas, está no guia da tecnologia. Fora do IS o prefixo é vazio, e o app
continua em `/`.

---

## 5. Identidade, no IS e fora dele

**No IS**, quem chama é o `X-IS-Identity` (POD_CONTRACT.md, seção 7), conferido com a chave
`IS_APP_IDENTITY_KEY`. O app não tem login próprio ali: rota com dados sem token válido é 401.

**Fora do IS**, o app faz o que já faz hoje:

- se ele tem login próprio, o login continua valendo em dev, homologação e teste. No IS, ele fica
  desligado: o app usa o `X-IS-Identity` sempre que `IS_APP_IDENTITY_KEY` estiver definida;
- se ele não tem login, um **usuário de desenvolvimento** explícito deixa testar as rotas que exigem
  identidade.

A regra do usuário de desenvolvimento é a mesma em toda linguagem, e o código de cada uma está no
guia dela:

| `IS_APP_IDENTITY_KEY` | `APP_DEV_USER` | Quem está chamando |
|---|---|---|
| definida (sempre, no IS) | qualquer | o `X-IS-Identity`, ou 401 |
| ausente | definido | o usuário `APP_DEV_USER`, papel `APP_DEV_ROLE` (padrão `USER`) |
| ausente | ausente | ninguém: 401 |

Como o IS sempre define `IS_APP_IDENTITY_KEY`, o usuário de desenvolvimento nunca vale dentro dele.
Mesmo assim, `APP_DEV_USER` não vai para o manifest, para o pacote nem para a configuração de
produção.

---

## 6. Configuração, dados e disco

- **Configuração:** todo valor que muda entre ambientes vem do ambiente, com o valor de hoje como
  padrão. Fora do IS nada muda; no IS, o que o IS manda está no POD_CONTRACT.md, seção 8. Nenhuma
  credencial no código ou no pacote.
- **Arquivos que o app lê** (dados, modelos, templates) ficam dentro da pasta do código que vai para
  `app/`, e o caminho é relativo ao código, nunca ao diretório de onde o processo subiu. Fora do IS
  isso funciona igual.
- **Gravação:** no pod só `/tmp` é gravável (POD_CONTRACT.md, seção 9). O diretório de trabalho vem
  do ambiente, com o de hoje como padrão.
- **Banco e APIs:** no pod num host de apps não há credencial de banco. O que o app lê do banco dele
  passa, no IS, pela API interna (catálogo, gold, workflows: POD_CONTRACT.md, seção 8). O jeito de não
  quebrar os ambientes do time é isolar o acesso a dados atrás de uma interface com duas
  implementações, a de hoje e a do IS, escolhidas pelo ambiente. O IS não aceita banco próprio do app
  (`allows_own_datasource: false`).

---

## 7. Recursos externos

Google Fonts, CDN de JS e CSS, tiles de mapa: o `check_pod.py` acusa. Na instância sem internet ou no
pod sem saída, eles não carregam. Há três saídas, e todas funcionam igual fora do IS:

- **fonte:** baixe os `.woff2` para a pasta de estáticos do app e declare no CSS, ou use `system-ui`;
- **biblioteca:** vendore na pasta de estáticos do app;
- **tiles de mapa e APIs externas:** combine com o time. Se forem indispensáveis, o app precisa
  funcionar, com aviso, quando não carregarem.

---

## 8. Manifest

O modelo e as regras estão no POD_CONTRACT.md, seção 4. O que se decide aqui:

- `plugin_id`: o nome do app no IS, que vira o prefixo e o nome do Deployment;
- `runtime` e o bloco da tecnologia: no guia dela;
- `resources.max_heap_mb`: da medição da [seção 2](#2-antes-de-mexer-medir-como-o-app-roda-hoje),
  com folga, no sentido do POD_CONTRACT.md, seção 10 (RSS do app; para Java, o heap).

---

## 9. Gerar, instalar e conferir

```sh
AGENT_PODS=<clone deste repositório> infinitestack/build-pod.sh     # regras + checksums + .ispz
# Admin > Settings > File Manager, pasta staging/, e depois:
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/<id>-<versão>.ispz"               # na instância
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/<id>-<versão>.ispz -host <host>"  # num host de apps
iscli -c "lslog -app <id> -l 50"          # a subida, como no terminal do time
iscli -c "lsapphosts"                     # estado e host
```

Antes de instalar, rode o pacote como o IS vai rodar, sem o IS: cada guia diz como. No navegador,
abra o app por **Agents > Apps** e repita o roteiro de telas da seção 2. Os números precisam bater com
os dos ambientes do time. Depois, rode o app de novo do jeito de sempre: ele tem de continuar
funcionando sem o IS.

---

## 10. Problemas comuns

Os problemas de cada tecnologia estão no guia dela. Os que valem para todas:

| Sintoma | Causa | Correção |
|---|---|---|
| `Extension must require host datasource.` | `requires_host_datasource: false` | `true`, mesmo sem banco (POD_CONTRACT.md, seção 4) |
| página sem CSS, `fetch` com 404 no IS, tudo certo fora dele | URL absoluta (`/static`, `/api`) | [seção 4](#4-prefixo) e o guia da tecnologia |
| funciona fora do IS e quebra no Kubernetes ao ler dados | arquivo fora de `app/` | [seção 6](#6-configuração-dados-e-disco) |
| erro de escrita no pod | gravação fora de `/tmp` | [seção 6](#6-configuração-dados-e-disco) |
| tudo 401 no IS | a rota exige identidade e o teste não passou pelo IS | testar pelo IS, ou com token de teste (guia da tecnologia) |
| tudo 401 fora do IS | sem login e sem `APP_DEV_USER` | [seção 5](#5-identidade-no-is-e-fora-dele) |
| pod morto por memória ou `Pending` | `max_heap_mb` abaixo do uso real, ou nó sem memória | medir (seção 2); avisar o dono do cluster |
| fontes diferentes, ou tela lenta sem internet | Google Fonts ou CDN | [seção 7](#7-recursos-externos) |
| `Plugin runtime did not become responsive in time` | a subida passou de 90 s ou quebrou | `lslog -app <id>`; carregar menos na subida |
| clicar no app abre `http://isapp-<id>.is-apps.svc:8000/...` | redirect do caminho sem barra num IS anterior ao `infinitestack-back#1430` | atualizar o IS; abrir pela URL com barra |
