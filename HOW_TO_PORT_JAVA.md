# Levar um app Spring Boot existente para o IS

O que é específico de Spring Boot (na JVM ou compilado com GraalVM) ao seguir o
[HOW_TO_PORT_AN_EXISTING_APP.md](HOW_TO_PORT_AN_EXISTING_APP.md). O runtime Java está em
[JAVA.md](JAVA.md); o exemplo completo, em [`java-demo-pod/`](java-demo-pod/).

---

## 1. O que muda e o que não muda

| | Fora do IS | No IS |
|---|---|---|
| quem sobe | `mvn spring-boot:run`, `java -jar`, como hoje | o IS roda `java -jar app/plugin.jar` (ou o binário nativo) com `--server.port` |
| prefixo | o de hoje (nenhum, ou o `context-path` que o app já tem) | `server.servlet.context-path` = `IS_PLUGIN_BASE_PATH` |
| configuração | `application.properties` e o ambiente, como hoje | o mesmo, mais `app/infinitestack.properties`, que só existe no pacote |
| controllers | os de hoje | os mesmos: o `context-path` tira o prefixo antes deles |

O IS sobe o jar executável do Spring Boot (o do `spring-boot-maven-plugin`).

---

## 2. Configurações que só valem no IS

Uma linha no `application.properties` carrega, quando existe, o arquivo de configurações do IS que vai
no pacote. Fora do IS, `IS_PLUGIN_INSTALL_PATH` não existe, o caminho não existe e nada muda:

```properties
# InfiniteStack: app/infinitestack.properties exists only in the .ispz (HOW_TO_PORT_JAVA.md).
spring.config.import=optional:file:${IS_PLUGIN_INSTALL_PATH:/nonexistent}/app/infinitestack.properties
infinitestack.plugin.id=${IS_PLUGIN_ID:<plugin_id>}
infinitestack.app.identity-key=${IS_APP_IDENTITY_KEY:}
```

`infinitestack/infinitestack.properties`, no projeto, é copiado para `app/` pelo `build-pod.sh`:

```properties
# Only when the app runs in the InfiniteStack: it overrides application.properties.
server.servlet.context-path=${IS_PLUGIN_BASE_PATH}
```

As propriedades de dados também vão aqui: ver a [seção 6](#6-configuração-e-dados).

---

## 3. Prefixo

Com o `context-path`, os controllers não mudam, e o Spring monta com o prefixo o que gera: os
`@{/...}` do Thymeleaf, os `redirect:` e os links de `ServletUriComponentsBuilder`. Num app que hoje já
tem um `context-path` próprio (`/loja`), ele continua valendo fora do IS: o do IS só é definido no
`infinitestack.properties`.

O que o app escreve à mão com `/` no começo (`href="/relatorio"` num template, `fetch("/api/x")` num
JS) passa a ser `@{/relatorio}` no Thymeleaf ou relativo no JS (POD_CONTRACT.md, seção 5).

---

## 4. Saúde e consumo

Em Java não há launcher: o próprio app responde os dois caminhos do host (POD_CONTRACT.md, seção 6).
Os dois ficam relativos ao `context-path`, e fora do IS não atrapalham:

```java
@RestController
public class RuntimeHealthController {

    /** What the IS waits for before it sends traffic: <prefix>/api/runtime-health. */
    @GetMapping("/api/runtime-health")
    public String runtimeHealth() {
        return "ok";
    }
}
```

Para o consumo (`<prefixo>/_is/metrics`), copie o
[`IsMetricsController`](java-demo-pod/src/main/java/com/infinitestack/demopod/controller/IsMetricsController.java)
do `java-demo-pod` e troque o mapeamento para `"/_is/metrics"`: o `context-path` põe o prefixo.

---

## 5. Identidade

Copie o pacote
[`identity/`](java-demo-pod/src/main/java/com/infinitestack/demopod/identity/) do `java-demo-pod`
(`Identity`, `IdentityVerifier`, `IdentityException`) para o app; ele lê as duas propriedades da
[seção 2](#2-configurações-que-só-valem-no-is). Um componente aplica a regra de
[HOW_TO_PORT_AN_EXISTING_APP.md, seção 5](HOW_TO_PORT_AN_EXISTING_APP.md#5-identidade-no-is-e-fora-dele):

```java
@Component
public class Caller {

    private final IdentityVerifier verifier;
    private final boolean insideIs;

    public Caller(IdentityVerifier verifier, @Value("${infinitestack.app.identity-key}") String identityKey) {
        this.verifier = verifier;
        this.insideIs = !identityKey.isBlank();
    }

    /** X-IS-Identity inside the IS; APP_DEV_USER outside it; IdentityException (401) otherwise. */
    public Identity of(HttpServletRequest request) {
        if (insideIs) {
            return verifier.fromRequest(request);
        }
        String user = System.getenv("APP_DEV_USER");
        if (user != null && !user.isBlank()) {
            return new Identity(user, user, System.getenv().getOrDefault("APP_DEV_ROLE", "USER"), "user");
        }
        throw new IdentityException("outside the IS and APP_DEV_USER is not set");
    }
}
```

O 401 no idioma da pessoa vem de um `@RestControllerAdvice` para `IdentityException`, como o
`ApiErrorHandler` do `java-demo-pod` (JAVA.md, seção 4).

**App com Spring Security e login próprio.** Fora do IS, a configuração de hoje continua. No IS, o
login é do IS. A decisão fica **dentro** do bean, em tempo de execução: num binário nativo, as
condições do Spring (`@ConditionalOn...`, `@Profile`) são avaliadas no build e não veem o ambiente do
pod.

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http,
        @Value("${infinitestack.app.identity-key}") String identityKey) throws Exception {
    if (!identityKey.isBlank()) {
        // In the IS: the IS signs people in; each request carries X-IS-Identity, checked by Caller.
        http.authorizeHttpRequests(auth -> auth.anyRequest().permitAll())
            .formLogin(form -> form.disable())
            .httpBasic(basic -> basic.disable());
        return http.build();
    }
    // Outside the IS: the configuration of today, unchanged.
    ...
    return http.build();
}
```

Quem hoje usa o usuário do Spring Security (`@AuthenticationPrincipal`, `SecurityContextHolder`) passa
a pedir o `Caller` quando estiver no IS.

---

## 6. Configuração e dados

- Valores que mudam entre ambientes: `${VARIAVEL:valor de hoje}` no `application.properties`.
- Arquivos que o app lê: do classpath (dentro do jar), ou de um caminho vindo do ambiente. Gravação:
  `java.io.tmpdir`, que no pod é `/tmp` (POD_CONTRACT.md, seção 9).
- **Banco:** o que o IS passa e o que muda para um app que lê o banco direto estão em
  [JAVA.md, seção 4](JAVA.md#4-o-que-muda-no-app) e na seção 6 do
  [guia geral](HOW_TO_PORT_AN_EXISTING_APP.md#6-configuração-dados-e-disco). As propriedades que só
  valem no IS (por exemplo, `spring.jpa.hibernate.ddl-auto=none`, ou tirar a autoconfiguração do
  DataSource num app que no IS lê pela API interna) vão no `infinitestack.properties`.

---

## 7. Empacotar

O pacote de um app Java segue o modelo do agent-apps. Além do que o
[guia geral](HOW_TO_PORT_AN_EXISTING_APP.md#3-a-pasta-infinitestack-no-projeto) põe na pasta
`infinitestack/`, ela tem:

- `infinitestack.properties`, da [seção 2](#2-configurações-que-só-valem-no-is);
- `launch.properties`:
  ```properties
  plugin.entrypoint=<pacote>.Application
  plugin.base-path=/api/plugins/<plugin_id>
  plugin.requires-host-bridge=true
  plugin.requires-host-authentication=true
  plugin.requires-host-authorization=true
  plugin.requires-host-datasource=true
  ```
- os templates `isp-index.html` e `isp-status.html`, que o IS exige no pacote em `web/templates/`. No
  `java-demo-pod`, `isp-status.html` responde `<prefixo>/status`; num app que já existe, a página
  inicial continua sendo a dele. Copie os do `java-demo-pod` para `src/main/resources/templates/`.

```sh
prepare_app() {
    (cd "$project" && mvn -B -q -DskipTests package)
    cp "$project"/target/<artifactId>-<versão>.jar "$package/app/plugin.jar"
    cp "$here/launch.properties" "$here/infinitestack.properties" "$package/app/"
    mkdir -p "$package/web/templates"
    cp "$project"/src/main/resources/templates/isp-*.html "$package/web/templates/"
}
```

No manifest, `entrypoint` (a classe principal) e o bloco `web`, como o do
[`java-demo-pod`](java-demo-pod/package/java-demo-pod/plugin-manifest.json); sem `runtime`, o app é JVM.
Para o nativo, o `prepare_app` compila como o modo `native` do
[`java-demo-pod/scripts/build.sh`](java-demo-pod/scripts/build.sh), copia o binário para `app/plugin` e o
manifest ganha `"runtime": "native"` e o bloco `native` (JAVA.md, seções 5 e 6).

---

## 8. Testar como o IS roda, sem o IS

```sh
p=build/ispz/package/<plugin_id>
env IS_PLUGIN_INSTALL_PATH=$PWD/$p IS_PLUGIN_BASE_PATH=/api/plugins/<plugin_id> IS_PLUGIN_ID=<plugin_id> \
    APP_DEV_USER=dev java -Xmx<max_heap_mb>m -jar $p/app/plugin.jar --server.port=18800
```

Abra `http://127.0.0.1:18800/api/plugins/<plugin_id>/` e confira `.../api/runtime-health` e
`.../_is/metrics`. Depois, suba o app do jeito de sempre: ele continua no prefixo de hoje, com o login
de hoje.

---

## 9. Problemas específicos

Os comuns estão no [guia geral](HOW_TO_PORT_AN_EXISTING_APP.md#10-problemas-comuns).

| Sintoma | Causa | Correção |
|---|---|---|
| tudo 404 no IS, certo fora dele | o `infinitestack.properties` não está em `app/`, ou falta o `spring.config.import` | [seção 2](#2-configurações-que-só-valem-no-is) |
| `Plugin runtime did not become responsive in time` | sem `/api/runtime-health` | [seção 4](#4-saúde-e-consumo) |
| `Failed to configure a DataSource` num host de apps | não há banco no pod | [seção 6](#6-configuração-e-dados) |
| login do Spring Security aparece dentro do IS | a configuração de segurança não olha o ambiente | [seção 5](#5-identidade) |
| no nativo, comportamento do IS fixo, igual dentro e fora | decisão por `@ConditionalOn...` ou `@Profile` | decidir em tempo de execução ([seção 5](#5-identidade)) |
| POST recusado (403) só no IS | proteção CSRF do Spring Security atrás do proxy do IS | caso ainda não testado: registre o sintoma no log |
| binário nativo não sobe no pod | `native.glibc_min` acima de 2.36 | JAVA.md, seção 3 |
