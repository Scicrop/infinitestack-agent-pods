# App externo

Um **app externo** é um Agent App que o cliente implanta e opera na infraestrutura dele, com o
pipeline dele (repositório, CI, registry, Kubernetes, VM, o que for). O IS **não** sobe o app, não
monta imagem e não toca no ambiente do cliente. O IS faz só o que é dele:

- mostra o app em **Agents > Apps**, como qualquer Agent App;
- autentica o usuário e confere se ele pode abrir o app (login, RBAC);
- encaminha a requisição para a URL do app;
- atende o app quando ele chama o IS de volta (dados, LLM, workflows), pela API interna
  (**ainda não implementado**, seção 6).

```
navegador --> IS (login, RBAC) --> https://app.example.local/api/plugins/<id>/...
                                         (app do cliente, implantado por ele)
```

Sem túnel, VPN ou mTLS: HTTPS comum.

---

## Estado

Está no IS: pacote sem código, URL gravada na instalação, o proxy até ela e, se o cliente escolher,
a identidade assinada com uma chave fixa por app. O resto deste documento é proposta, marcada como
tal em cada seção. O IS **recusa na instalação** o
pacote que depende de algo não implementado, em vez de instalá-lo pela metade.

| Peça | Estado | Seção |
|---|---|---|
| `runtime: "external"`, pacote sem `app/` | implementado | [2](#2-pacote-e-manifest) |
| `plugininstall -url`, `setappurl` | implementado | [3](#3-instalação-e-url) |
| proxy até a URL (HTTP, SSE, WebSocket, rotas públicas) | implementado | [4](#4-encaminhamento) |
| `appstop`, `appstart`, `lsplugin`, `lslog -app` cientes do externo | implementado | [7](#7-operação-o-que-o-is-faz-e-o-que-não-faz) |
| `external.verifies_identity: false` | implementado: o app não recebe `X-IS-Identity` | [5](#5-identidade-opcional) |
| `external.verifies_identity: true` (chave fixa, `appsecrets`) | implementado (back#1484) | [5](#5-identidade-opcional) |
| exemplo com o middleware e o teste local | [external-demo-pod](external-demo-pod/) | [5](#5-identidade-opcional) |
| `external.calls_is: true` (chamada assinada pelo app) | **proposta**; recusado na instalação | [6](#6-o-app-chamando-o-is) |
| saúde consultada pelo IS, `_is/metrics`, `-allow-from` | **proposta** | [6](#6-o-app-chamando-o-is), [7](#7-operação-o-que-o-is-faz-e-o-que-não-faz) |
| `X-Forwarded-Prefix`, bloqueio de publicação na IS Store | **proposta** | [4](#4-encaminhamento), [7](#7-operação-o-que-o-is-faz-e-o-que-não-faz) |

No IS, a referência do que está implementado é a seção 9 do `AGENT_POD_DEFINITIONS.md` do
`infinitestack-infra`.

---

## Índice

1. [Quando usar](#1-quando-usar)
2. [Pacote e manifest](#2-pacote-e-manifest)
3. [Instalação e URL](#3-instalação-e-url)
4. [Encaminhamento](#4-encaminhamento)
5. [Identidade: opcional](#5-identidade-opcional)
6. [O app chamando o IS](#6-o-app-chamando-o-is)
7. [Operação: o que o IS faz e o que não faz](#7-operação-o-que-o-is-faz-e-o-que-não-faz)
8. [O que o cliente fornece](#8-o-que-o-cliente-fornece)
9. [O que falta no IS](#9-o-que-falta-no-is)

---

## 1. Quando usar

| | Pod (instância ou host de apps) | App externo |
|---|---|---|
| Quem implanta | o IS | o cliente, com o pipeline dele |
| Quem monta a imagem | o IS (host de apps) | o cliente |
| Onde roda | no back ou no namespace `is-apps` do cluster pareado | onde o cliente quiser |
| O que o IS garante sobre o código | roda exatamente o `.ispz` validado | nada: roda o que o cliente publicou |
| Versão | a do `.ispz` | a do deploy do cliente |
| Logs, memória, restart | no IS (`lslog -app`, Process Explorer, `appstop`) | com o cliente |
| Identidade | `X-IS-Identity`, conferida pelo app | `X-IS-Identity` com chave fixa, se o cliente escolher (seção 5) |
| Dados do IS | API interna (direto ou pelo relay) | hoje, nenhum (seção 6) |

Use o app externo quando o cliente não deixa o IS implantar nada no ambiente dele. Quando deixa, o
pod é melhor: o IS sabe o que está rodando e opera o app.

O código pode ser o mesmo nos dois casos. Um app que segue o [POD_CONTRACT.md](POD_CONTRACT.md)
(prefixo, URLs relativas) funciona como pod e como externo sem mudar uma linha.

---

## 2. Pacote e manifest

O pacote não leva código:

```
<plugin_id>/
|-- plugin-manifest.json
|-- checksums.sha256
`-- config/
    `-- plugin-permissions.json
```

Nada de `app/`: o código está no ambiente do cliente. Um `.ispz` externo com `app/` é recusado,
para ninguém achar que o IS vai rodar aquilo.

```json
{
  "plugin_id": "previsao-demo",
  "name": "Previsao Demo",
  "version": "0.1.0",
  "description": "Crop forecast panel, deployed by the customer.",
  "base_path": "/api/plugins/previsao-demo",
  "runtime": "external",
  "external": {
    "verifies_identity": false,
    "calls_is": false
  },
  "supported_destination_databases": ["postgres", "oracle"],
  "requires_host_authentication": true,
  "requires_host_authorization": true,
  "requires_host_datasource": true,
  "allows_own_user_store": false,
  "allows_own_datasource": false
}
```

| Campo | Regra |
|---|---|
| `runtime` | `"external"` |
| `external.verifies_identity` | **obrigatório**, `true` ou `false`. Sem valor padrão, para que a escolha seja explícita (seção 5) |
| `external.calls_is` | `true` quando o app chama a API interna do IS (seção 6). Padrão `false`; hoje só `false` é aceito |
| `base_path` | `/api/plugins/<plugin_id>`, como em todo app |
| `requires_host_*`, `allows_own_*` | iguais aos de todo pod ([POD_CONTRACT.md, seção 4](POD_CONTRACT.md#4-manifest)) |
| `resources` | não se aplica: memória e CPU são do ambiente do cliente. Ignorado se vier |
| URL do app | **não vai no manifest** (seção 3) |

A `version` do manifest é a do cadastro no IS (permissões, flags), não a do código. Ela sobe quando o
manifest muda, não a cada deploy do cliente.

O [`scripts/check_pod.py`](scripts/check_pod.py) confere estas regras, como o IS confere na
instalação.

---

## 3. Instalação e URL

A URL fica fora do pacote porque muda por ambiente (homologação e produção têm endereços
diferentes), e um pacote por ambiente é armadilha.

```sh
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/previsao-demo-0.1.0.ispz -url https://app.example.local"
iscli -c "setappurl -app previsao-demo -url https://app-hml.example.local -confirm"   # trocar depois
```

- **`-url`**: a origem do app (`http(s)://host[:porta]`), sem caminho, query nem usuário. O IS
  acrescenta a URI original, que já começa pelo `base_path` (seção 4). Pode ser qualquer porta.
  Fica gravada em `etc/data/externalApps.json` da instância.
- **`setappurl`** troca a URL; vale a partir da próxima requisição, sem reiniciar nada. É
  destrutivo (`-confirm`): os usuários passam a ir para outro lugar.
- **Sem `-url`**: o app fica instalado, e abri-lo responde 503 `EXTERNAL_APP_URL_MISSING` até o
  `setappurl`.
- **`-host` e `setapphost`** são recusados: o app externo não vai para host de apps nem para a
  instância.
- **Desinstalar a última versão** apaga a URL.
- **A URL é verificada** com o certificado do servidor, pelo truststore do back. Certificado
  autoassinado do lado do cliente fica fora desta versão.

- **Com `verifies_identity: true`**, a primeira instalação mostra **uma vez** a chave de identidade
  do app (`Identity key:`; `identityKey` no `-json`). Ela vai direto para onde o app roda (seção 5).
  Instalar uma versão nova mantém a chave.

---

## 4. Encaminhamento

O nginx do IS não muda: `location ^~ /api/plugins/` continua indo para o back. Quem encaminha é o
proxy do back, o mesmo dos pods, com um terceiro destino ao lado do processo local e do runner.

```
https://is.example.local/api/plugins/previsao-demo/relatorio?ano=2026
  --> https://app.example.local/api/plugins/previsao-demo/relatorio?ano=2026
```

**Não é redirect.** Um 302 mandaria o navegador direto para a URL do cliente: o usuário sairia do IS
e não haveria login nem RBAC. O navegador fala só com o IS.

| O quê | Como |
|---|---|
| Caminho | a URI original, com o prefixo. O app serve sob `/api/plugins/<id>/`, como um pod ([POD_CONTRACT.md, seção 5](POD_CONTRACT.md#5-prefixo-apipluginsid)) |
| `Host` | o host da URL do app, para o ingress do cliente rotear |
| `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Real-IP` | os que o nginx do IS põe, repassados como chegam |
| `X-IS-User-Id`, `X-IS-Username`, `X-IS-Role`, `X-IS-Principal-Type` | quem é o usuário, postos pelo IS. **Não são assinados** (seção 5) |
| `X-IS-*` do navegador | descartados |
| `Cookie` e `Authorization` | **removidos**: a sessão do IS não sai do IS |
| Redirect do app (`Location`) | o que aponta para o prefixo do app vira relativo, para o navegador continuar no IS |
| SSE, downloads, WebSocket | em fluxo, como nos pods |
| `<prefixo>/_is/...` vindo do navegador | recusado (404) |
| `X-Forwarded-Prefix` | **proposta**: hoje não vai |

**Por que manter o prefixo:** o mesmo código serve como pod e como externo. Em FastAPI é o
`root_path` ([HOW_TO_PORT_FASTAPI.md](HOW_TO_PORT_FASTAPI.md)). Se o cliente também quiser o app na
raiz do próprio domínio, fora do IS, isso é configuração dele.

---

## 5. Identidade: opcional

**Conferir a identidade é escolha do cliente**, declarada em `external.verifies_identity`. O IS não
exige.

**Com `verifies_identity: false`.** O IS não manda `X-IS-Identity`. Manda `X-IS-User-Id`,
`X-IS-Username`, `X-IS-Role` e `X-IS-Principal-Type`, que servem para mostrar quem é, nunca para
autorizar: na URL direta do app qualquer um os forja. A instalação avisa.

| | `verifies_identity: false` | `verifies_identity: true` |
|---|---|---|
| quem entra pelo IS | passa pelo login e pelo RBAC do IS | idem, e o app recebe o token |
| quem entra pela URL do app | entra como o cliente deixou a URL | 401 |
| o app sabe quem é o usuário | não com segurança | sim, pelo token |

**Com `verifies_identity: true`.** O IS manda o `X-IS-Identity` em toda requisição, como a um pod
([POD_CONTRACT.md, seção 7](POD_CONTRACT.md#7-quem-está-chamando-x-is-identity)): JWT HS256, 60 s
de vida, `iss` = `infinitestack`, `aud` = `plugin_id`. Num pod a chave é sorteada a cada subida e
entregue pelo IS; no app externo o IS não sobe nada, então a chave é **fixa por app**:

- sorteada na primeira instalação e mostrada **uma vez**; o cliente a guarda onde o app roda (um
  Secret do Kubernetes, por exemplo) como `IS_APP_IDENTITY_KEY`;
- mantida quando uma versão nova é instalada; apagada numa versão com `false` e ao desinstalar a
  última versão;
- `appsecrets -app <id>` diz se ela existe e desde quando, nunca a chave;
- `appsecrets -app <id> -rotate -confirm` sorteia outra e a mostra uma vez. A anterior para de
  assinar na hora, e o app responde 401 até receber a nova.

**No app.** O [external-demo-pod](external-demo-pod/) tem o `is_identity.py`, um middleware ASGI só
com a biblioteca padrão para copiar: confere assinatura, `iss`, `aud` e `exp` (5 s de tolerância),
responde 401 (WebSocket: fecha com 1008) e deixa `/health` livre para as sondas do cluster. O
ambiente:

| Variável | Valor |
|---|---|
| `IS_APP_IDENTITY_KEY` | a chave; sem ela, nada é conferido |
| `IS_PLUGIN_ID` | o `plugin_id`, a audiência; obrigatório com a chave |
| `IS_IDENTITY_REQUIRED` | `1` na imagem de produção: sem a chave o app **não sobe**, em vez de ir ao ar aberto |

**Teste local**, em três modos (detalhes no README do exemplo):

1. sem chave: o app sobe sem conferir, avisa no log e o `/health` diz `"identity": "off"`;
2. com uma chave de teste e tokens gerados pelo `tools/token_dev.py`, por `curl` ou por uma extensão
   de cabeçalhos no navegador;
3. ponta a ponta com um IS local, instalando o `.ispz` com `-url http://host.docker.internal:8000`.

A chave de produção nunca passa pela máquina do desenvolvedor: vai do IS direto para onde o app roda.

---

## 6. O app chamando o IS

**Proposta**: `external.calls_is: true` é recusado na instalação até isto existir. Esta parte, quando
existir, **não será opcional**: ela protege o IS, não o app.

A API seria a mesma dos pods (`/api/extensions/internal/...`: catálogo, workflows, LLM, diretório),
pela URL pública do IS, sem relay. Ambiente que o cliente configuraria no app:

| Variável | Valor | Origem |
|---|---|---|
| `IS_HOST_BASE_URL` | a URL do IS, como o app a alcança (`https://is.example.local`) | o cliente |
| `IS_PLUGIN_ID`, `IS_PLUGIN_BASE_PATH` | o `plugin_id` e o `base_path` | o manifest |
| `IS_PLUGIN_INTERNAL_TOKEN` | token do app | mostrado na instalação |
| `IS_APP_SIGNING_KEY` | 32 bytes, base64url | mostrado na instalação |

Cada chamada levaria, além de `X-IS-Plugin-Id` e `X-IS-Plugin-Internal-Token`:

| Cabeçalho | Valor |
|---|---|
| `X-IS-App-Timestamp` | segundos Unix |
| `X-IS-App-Signature` | base64url sem padding de HMAC-SHA256(`IS_APP_SIGNING_KEY`, texto abaixo) |

```
plugin_id \n timestamp \n MÉTODO \n caminho?query
```

É o esquema do relay do host de apps, com o app no lugar do runner. O back aceitaria quando o app é
externo, o relógio difere em até 60 s, a assinatura confere e o token confere. A chave de assinatura
nunca viaja na requisição, e um cabeçalho capturado num log no meio do caminho perde a validade em
60 s.

Vetor de teste:
- chave `0123456789abcdef0123456789abcdef` (os bytes ASCII);
- plugin `previsao-demo`, timestamp `1764500000`, `POST`;
- caminho `/api/extensions/internal/plugins/previsao-demo/x?a=1`;
- assinatura esperada: `ARkMDQ-hCuoSj_NqteFD2kn4WtQih2t6Cv0Bzm38CDI`.

Também proposta: `setappurl -app <id> -allow-from <CIDR>`, restringindo a API interna desse app aos
IPs de saída do cliente.

---

## 7. Operação: o que o IS faz e o que não faz

| Comando ou tela | Pod | App externo |
|---|---|---|
| `appstop`, `appstart` | para e sobe o processo | fecham e abrem o proxy; fechado, o IS responde 503 `APP_HELD`. O app do cliente continua no ar |
| `lsplugin`, estado | estado do processo | `running` quando tem URL; não há processo, porta nem pid |
| `lslog -app` | log do app | diz que o log fica onde o app roda, com a URL |
| `setapphost`, `-host` | muda de lugar | recusados |
| saúde | o IS espera o `api/runtime-health` antes de mandar tráfego | nenhuma checagem: o IS encaminha, e o erro do app chega ao usuário. **Proposta**: consultar `<prefixo>/api/runtime-health` a cada minuto |
| Process Explorer, `sysres` | memória e CPU | vazio. **Proposta**: ler `<prefixo>/_is/metrics` quando o app responder |
| rotas públicas (`public_routes`) | sim | sim, pelo mesmo proxy |
| publicar na IS Store | sim | **não deve**: o app aponta para a infraestrutura de um cliente. Ainda não bloqueado |

---

## 8. O que o cliente fornece

- [ ] a URL do app (`https://host[:porta]`), alcançável a partir do servidor do IS; qualquer porta
- [ ] o app servindo sob `/api/plugins/<plugin_id>/`, com URLs relativas nas páginas
- [ ] a decisão sobre `verifies_identity`, sabendo o que ela significa (seção 5)
- [ ] com `true`: onde guardar a chave (`IS_APP_IDENTITY_KEY`) e quem a recebe na instalação

O cliente **não** precisa dar ao IS acesso ao cluster, ao registry nem ao pipeline.

---

## 9. O que falta no IS

| Peça | Mudança |
|---|---|
| API interna | o `InternalPortLoopbackFilter` aceitar chamada externa assinada pelo app (seção 6); aceitar `calls_is: true` |
| SDK | `infinitestack_app` assinando as chamadas com `IS_APP_SIGNING_KEY`, publicado para uso fora do launcher |
| operação | saúde e `_is/metrics` consultados pelo IS; bloqueio de publicação na IS Store |
| encaminhamento | `X-Forwarded-Prefix` |
| front | marca "externo" em Agents > Apps |
