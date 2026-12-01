# java-demo-pod

Agent Pod em Spring Boot 3.3 / Java 17, compilado com **GraalVM native** (o recomendado em
[JAVA.md](../JAVA.md)) ou para a JVM. Ele mostra:

- uma página com o logo horizontal do InfiniteStack e uma animação, servidos de `src/main/resources/static/`;
- quem está logado, conferindo o `X-IS-Identity` com `javax.crypto.Mac` (`identity/IdentityVerifier.java`);
- erros com contexto no log e respondidos no idioma da pessoa (`messages_pt.properties` e
  `messages_en.properties`), tanto os da API (`ApiErrorHandler`) quanto os que acontecem fora dela,
  como num template (`AppErrorController`).

**Roda na instância e num host de apps** (`runtime: "native"` ou `"jvm"`). Testado instalado no IS,
nos dois lugares, e aberto pelo navegador. O `IsMetricsController` responde `<prefixo>/_is/metrics`,
com que o IS mostra o consumo do pod num cluster sem metrics-server.

```sh
scripts/build.sh native      # out/java-demo-pod-0.3.0.ispz      (GraalVM, via docker)
scripts/build.sh jvm         # out/java-demo-pod-0.3.0-jvm.ispz  (jar)
MAVEN_REPO=/outro/lugar scripts/build.sh native                   # repositório Maven fora do ~/.m2
```

| | JVM | Nativo |
|---|---|---|
| subida | 1,2 s | 0,05 s |
| RSS em uso | 229 MiB | 122 MiB |
| `.ispz` | 20 MB | 27 MB (binário de 78 MB) |
| build | segundos | aproximadamente 1 min de compilação, mais o download da imagem do GraalVM |

O pacote é montado em `build/` a partir de `package/java-demo-pod/` (manifest, `launch.properties`,
permissões) e dos templates de `src/main/resources/templates/`, e conferido pelo
`../scripts/build-ispz.sh`.
