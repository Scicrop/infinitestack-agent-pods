# Agent Pod em Java (Spring Boot, com GraalVM native)

**Estado:**
- **na instância, suportado:** é o Agent App tradicional do
  [infinitestack-agent-apps](https://github.com/Scicrop/infinitestack-agent-apps), na JVM
  (`runtime: "jvm"`) ou compilado com GraalVM (`runtime: "native"`);
- **como pod num host de apps, planejado:** hoje o IS só põe apps Python em host de apps (`-host` e
  `setapphost` recusam com `Only Python apps run on an app host`).

Este documento descreve o que falta para um app Spring Boot rodar como pod e por que a recomendação é
compilá-lo com **GraalVM native** sempre que for factível. As regras de todo pod estão em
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

As regras completas estão no
[HOW_TO_CREATE_GRAALVM_AGENT_APPS.md](https://github.com/Scicrop/infinitestack-agent-apps/blob/main/HOW_TO_CREATE_GRAALVM_AGENT_APPS.md#4-regras-de-código-para-o-modo-nativo).
O mesmo projeto gera o jar e o nativo: em caso de dúvida, compile os dois e meça.

---

## 2. As três peças do host, em Java

| Peça | Hoje (na instância) | Para virar pod |
|---|---|---|
| launcher | o IS sobe `java -jar app/plugin.jar` ou `app/plugin`, com `--server.port` | igual, como entrypoint da imagem; o teto de memória vem de `max_heap_mb` (`-XX:MaxRAM` na JVM, `-Xmx` no nativo); `_is/metrics` respondido por um componente do SDK |
| prefixo | o app mapeia tudo sob `infinitestack.plugin.base-path` | igual |
| identidade | o app confia em `X-IS-User-Id` e `X-IS-Role`, seguros só enquanto ele escuta em 127.0.0.1 | **precisa conferir o `X-IS-Identity`**: um filtro do SDK Java (HMAC-SHA256 com `javax.crypto.Mac`, comparação com `MessageDigest.isEqual`) |

O `api/runtime-health` o app Spring já implementa (`PluginRuntimeController`), e continua assim.

---

## 3. O que falta no IS

1. **Imagem base:**
   - JVM: `infinitestack-jvmapp-base` (Eclipse Temurin 17 JRE, uid 10001);
   - nativo: `infinitestack-nativeapp-base` (distroless, glibc compatível com o `native.glibc_min`).
2. **O back monta a imagem do app** como faz com Python: base mais uma camada com `app/` (o `plugin.jar`
   ou o binário, os templates e os assets), sem docker.
3. **O `-host` aceita `runtime: "jvm"` e `"native"`.**
4. **SDK Java** (`infinitestack-app-sdk`): filtro do `X-IS-Identity`, `ISClient` para a API interna,
   endpoint `_is/metrics` e o padrão de erros do contrato.

---

## 4. O que muda no app

- **Identidade:** trocar a leitura de `X-IS-User-Id` e `X-IS-Role` pelo filtro do SDK. Isso vale a pena
  mesmo na instância.
- **Dados:** num host de apps **não há `SPRING_DATASOURCE_*`**. Um app que lê o banco direto (o caso da
  maioria dos Agent Apps Spring) precisa passar a usar a API interna do IS (catálogo, gold,
  workflows), ou continuar na instância. Esse é o maior trabalho de levar um Agent App existente para
  um pod.
- **Disco:** só `/tmp`. O `infinitestack.plugin.data-dir` da instância não existe no pod.
- **Erros:** um `@RestControllerAdvice` que loga com contexto (`log.error("...", e)`, que leva o stack
  trace e a causa, nunca só `e.getMessage()`) e responde `{"code", "message"}` traduzido. Use o
  `MessageSource` do Spring com `messages_pt.properties` e `messages_en.properties`, e o
  `Accept-Language` como `LocaleResolver`.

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
- **Nativo:** `./scripts/build-native.sh` do agent-apps. Compila dentro da imagem
  `ghcr.io/graalvm/native-image-community:17` (glibc 2.34, para rodar também no contêiner do IS) e
  gera o `.ispz` com `runtime: "native"`.

Compile o nativo para `x86_64`, a arquitetura dos nós do cluster. Um binário `aarch64` não roda num nó
`x86_64`.
