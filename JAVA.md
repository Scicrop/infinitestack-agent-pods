# Agent Pod em Java (Spring Boot, com GraalVM native)

**Estado:**
- **na instância, suportado:** é o Agent App tradicional do
  [infinitestack-agent-apps](https://github.com/Scicrop/infinitestack-agent-apps), na JVM
  (`runtime: "jvm"`) ou compilado com GraalVM (`runtime: "native"`);
- **como pod num host de apps, suportado** (`infinitestack-back#1433`): `plugininstall -host` e
  `setapphost` aceitam `jvm` e `native`. O IS monta a imagem com a base do runtime e o pacote, e o
  runner a roda no Kubernetes.

Este documento descreve o que muda para um app Spring Boot rodar como pod e por que a recomendação é
compilá-lo com **GraalVM native** sempre que for factível.

Exemplo: [`java-demo-pod/`](java-demo-pod/), Spring Boot compilado com GraalVM, instalado no IS (na
instância e num host de apps k3s) e aberto pelo navegador: página com Thymeleaf, `X-IS-Identity` conferido em Java, erros
traduzidos. Medido nele: subida em 0,05 s e 122 MiB no nativo, contra 1,2 s e 229 MiB na JVM. As regras de todo pod estão em
[POD_CONTRACT.md](POD_CONTRACT.md); como escrever o app Spring Boot está no
[README do agent-apps](https://github.com/Scicrop/infinitestack-agent-apps/blob/main/README.md) e no
[HOW_TO_CREATE_GRAALVM_AGENT_APPS.md](https://github.com/Scicrop/infinitestack-agent-apps/blob/main/HOW_TO_CREATE_GRAALVM_AGENT_APPS.md).

---

## 1. Recomendação: GraalVM native

Para um pod que vai para o cluster de um cliente, o binário nativo é a melhor escolha quando o app
cumpre as regras do modo nativo:

| | JVM (`runtime: "jvm"`) | Nativo (`runtime: "native"`) |
|---|---|---|
| RSS de um Agent App (medido na dev) | média de 250 MB | 118 MB |
| subida | segundos | décimos de segundo |
| imagem do pod | JRE (aproximadamente 200 MB) + jar | base mínima (distroless) + binário |
| superfície de ataque | JRE inteira | só o que o app usa |
| custo | nenhum no build | build de 1 a 2 min e aproximadamente 8 GB de RAM de pico; regras de código |

O próprio runner do host de apps (`is-app-runner`) é Spring Boot 3 compilado com GraalVM: imagem de
35 MB e RSS entre 44 e 53 MB.

**Quando o nativo não é factível**, fique na JVM:
- o app carrega biblioteca por JNI em runtime (`duckdb_jdbc`, por exemplo);
- escolhe beans por `@Profile` ou `@ConditionalOnProperty` conforme a instalação (no nativo isso
  congela no build);
- usa reflexão que o AOT do Spring não enxerga, sem *reachability metadata*.

- chama, num template Thymeleaf, método de objeto do JDK pela SpEL (`${#locale.language}`): no
  nativo isso falha por falta de reflexão (`EL1008E: Property or field 'language' cannot be found`),
  e só no nativo. Passe ao template valores prontos (`model.addAttribute("lang", locale.getLanguage())`).
  Teste as páginas no binário nativo, não só no jar.

As regras completas estão no
[HOW_TO_CREATE_GRAALVM_AGENT_APPS.md](https://github.com/Scicrop/infinitestack-agent-apps/blob/main/HOW_TO_CREATE_GRAALVM_AGENT_APPS.md#4-regras-de-código-para-o-modo-nativo).
O mesmo projeto gera o jar e o nativo: em caso de dúvida, compile os dois e meça.

---

## 2. As três peças do host, em Java

| Peça | Hoje (na instância) | Para virar pod |
|---|---|---|
| launcher | o IS sobe `java -jar app/plugin.jar` ou `app/plugin`, com `--server.port` | igual, como entrypoint da imagem; o heap vem de `max_heap_mb` (`-Xmx`, na JVM e no nativo); `_is/metrics` respondido pelo próprio app (seção 3) |
| prefixo | o app mapeia tudo sob `infinitestack.plugin.base-path` (o modelo do agent-apps), ou usa `server.servlet.context-path=${IS_PLUGIN_BASE_PATH:}` (o caminho para um app que já existe: [HOW_TO_PORT_JAVA.md](HOW_TO_PORT_JAVA.md)) | igual |
| identidade | o app confia em `X-IS-User-Id` e `X-IS-Role`, seguros só enquanto ele escuta em 127.0.0.1 | **precisa conferir o `X-IS-Identity`** (HMAC-SHA256 com `javax.crypto.Mac`, comparação com `MessageDigest.isEqual`); o pacote `identity/` do `java-demo-pod` é a referência, para copiar |

O `api/runtime-health` o app Spring já implementa (`PluginRuntimeController`), e continua assim.

---

## 3. Como o IS roda o pod

1. **Imagem base**, publicada pelo IS:
   - JVM: `infinitestack-jvmapp-base` (Eclipse Temurin 17 JRE, uid 10001);
   - nativo: `infinitestack-nativeapp-base` (Debian 12 slim, glibc 2.36, uid 10001). O binário precisa
     de `native.glibc_min` 2.36 ou menor: o build com a imagem do GraalVM gera 2.34.
2. **O back monta a imagem do app** como faz com Python: base mais uma camada com `app/` (o
   `plugin.jar` ou o binário), `web/` e `config/`, sem docker.
3. **Entrypoint:** `java -Xmx<heap>m -XX:+ExitOnOutOfMemoryError -jar app/plugin.jar` ou
   `app/plugin -Xmx<heap>m`, com `--server.port` na porta do pod. O heap é o `max_heap_mb`; o pod
   recebe o heap mais 192 MB (JVM) ou mais 64 MB (nativo).
4. **Saúde:** o `api/runtime-health` do próprio app, como na instância.
5. **Consumo:** `GET <prefixo>/_is/metrics` é do app. O `IsMetricsController` do `java-demo-pod` lê
   `/proc/self` e responde os mesmos campos do launcher de Python, Node e PHP; copie-o. Sem ele o app
   funciona, e o consumo só aparece se o cluster tiver metrics-server.

---

## 4. O que muda no app

- **Identidade:** trocar a leitura de `X-IS-User-Id` e `X-IS-Role` pela conferência do `X-IS-Identity`
  (o `identity/` do `java-demo-pod`). Isso vale a pena mesmo na instância.
- **Dados:** num host de apps **não há `SPRING_DATASOURCE_*`**. Um app que lê o banco direto (o caso da
  maioria dos Agent Apps Spring) precisa passar a usar a API interna do IS (catálogo, gold,
  workflows), ou continuar na instância. Esse é o maior trabalho de levar um Agent App existente para
  um pod.
- **Disco:** só `/tmp`. O `infinitestack.plugin.data-dir` da instância não existe no pod.
- **Erros:** um `@RestControllerAdvice` que loga com contexto (`log.error("...", e)`, que leva o stack
  trace e a causa, nunca só `e.getMessage()`) e responde `{"code", "message"}` traduzido. Use o
  `MessageSource` do Spring com `messages_pt.properties` e `messages_en.properties`, e o
  `Accept-Language` como `LocaleResolver`. O *advice* não pega erro que acontece fora do controller
  (ao renderizar um template, num filtro): esse cai no `/error`, que por padrão responde
  `{"timestamp", "status", "error", "path"}`. Um `ErrorController` próprio no `/error` responde no
  mesmo formato traduzido (ver `AppErrorController` no `java-demo-pod`), e
  `server.error.whitelabel.enabled=false` tira a página branca do Spring.
- **Suporte:** o IS recomenda o template `isp-support.html` (página de chamado, `GET <base>/support`)
  e vai exigi-lo numa versão futura do contrato; ver o README do agent-apps.

---

## 5. Manifest

Igual ao do agent-apps:

```json
"runtime": "native",
"native": { "os": "linux", "arch": "x86_64", "glibc_min": "2.34" },
"resources": { "max_heap_mb": 192 }
```

ou `"runtime": "jvm"`. As dependências já vêm dentro do jar ou do binário: nada é resolvido na
instalação, o que torna o Java o caso mais simples de imagem.

---

## 6. Build

- **JVM:** `./scripts/build-all.sh` do agent-apps, que gera o jar e o `.ispz`.
- **Nativo:** `./scripts/build-native.sh` do agent-apps, ou o `scripts/build.sh native` do
  `java-demo-pod`. Compila dentro da imagem `ghcr.io/graalvm/native-image-community:17` (glibc 2.34,
  para rodar também no contêiner do IS) e gera o `.ispz` com `runtime: "native"`. A compilação usou
  aproximadamente 11 GB de RAM de pico no exemplo, e a imagem tem 1,6 GB: remova-a depois do build se
  o disco for pequeno.

Compile o nativo para `x86_64`, a arquitetura dos nós do cluster. Um binário `aarch64` não roda num nó
`x86_64`.
