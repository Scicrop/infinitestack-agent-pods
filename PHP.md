# Agent Pod em PHP

**Estado: suportado num host de apps** (`infinitestack-back#1435`). Um pod PHP roda **só** num host de
apps: o contêiner do back não tem PHP. Instalado sem `-host`, ele fica parado até o `setapphost`, e não
volta para a instância. As regras de todo pod estão em [POD_CONTRACT.md](POD_CONTRACT.md).

Exemplo: [`php-demo-pod/`](php-demo-pod/), PHP sem framework, instalado pelo IS num host de apps k3s e
aberto pelo navegador. Localmente, roda com nginx + PHP-FPM (`php-demo-pod/dev/run.sh`).

---

## 1. Padrão recomendado

| Escolha | Recomendação | Por quê |
|---|---|---|
| servidor | **nginx + PHP-FPM** | é o padrão de mercado para PHP em produção: o nginx recebe a requisição e o PHP-FPM executa o código |
| alternativa simples | imagem oficial **`php:<versão>-apache`** (Apache com `mod_php`) | um processo só; comum em contêiner |
| alternativa de desempenho | **FrankenPHP** (sobre o Caddy, mantido sob a PHP Foundation; suportado pelo Laravel Octane e pelo Symfony Runtime) | um processo só e modo *worker*; é mais novo, não o padrão |
| frameworks | **Laravel**, **Symfony**, PHP puro com *front controller* (`public/index.php`) | |
| dependências | **Composer** com `composer.lock` | |

---

## 2. As três peças do host, em PHP

| Peça | Desenho |
|---|---|
| launcher | o processo principal do pod, do IS: sobe o PHP-FPM e o nginx (ou só o Apache), responde `api/runtime-health` quando o PHP-FPM aceita conexão e `_is/metrics` com o RSS somado do processo principal e dos *workers*, e encerra tudo acima do teto. O `memory_limit` do PHP vale **por requisição**, não para o pod: o teto real é o RSS total |
| prefixo | o nginx serve o app em `location /api/plugins/<id>/` e passa ao PHP-FPM `SCRIPT_NAME=/api/plugins/<id>/index.php`. O Symfony monta URLs a partir do `SCRIPT_NAME` sozinho. No Laravel, `APP_URL` com o prefixo e `URL::forceRootUrl()` no *service provider* |
| identidade | o app confere o `X-IS-Identity` (`hash_hmac('sha256', ..., true)` e `hash_equals`); o `app/src/Identity.php` do `php-demo-pod` é a referência, para copiar |

---

## 3. Manifest

```json
"runtime": "php",
"php": { "document_root": "public", "front_controller": "index.php" },
"resources": { "max_heap_mb": 256 }
```

`document_root` é relativo a `app/`. Com dependências, `app/composer.json` e `app/composer.lock` são
obrigatórios. Sem dependências (o `php-demo-pod`), não há Composer: o *front controller* faz `require`
dos arquivos de `app/src/`.

---

## 4. Dependências e imagem

- **O pacote leva `app/vendor`.** O IS não roda Composer: rode
  `composer install --no-dev --optimize-autoloader` antes de empacotar, como é o deploy usual de PHP.
- **Extensões** vêm da imagem base, não do pacote. A `infinitestack-phpapp-base` (PHP-FPM 8.3 e nginx,
  Debian, uid 10001) traz as da imagem oficial (`ctype`, `curl`, `dom`, `fileinfo`, `mbstring`,
  `openssl`, `pdo`, `session`, `tokenizer`, `xml`...) mais `pdo_pgsql`, `pgsql`, `intl`, `bcmath`, `gd`,
  `zip` e `opcache`. Precisa de outra? É uma tag nova da base.
- **O launcher do IS** (`php_app_host.sh`) é o processo principal do pod: grava em `/tmp` a
  configuração do nginx e do PHP-FPM do app e sobe os dois. Saúde e `_is/metrics` são scripts do
  host, nunca do app; o RSS somado de todos os processos passa do teto, e o pod é reiniciado.
- O tamanho do pool do PHP-FPM (`pm.max_children`) é o que mais pesa na memória: cada *worker* custa
  de 20 a 60 MB. Dimensione o `max_heap_mb` pelo pool.
- **`clear_env = no` no pool do PHP-FPM.** Com o padrão (`yes`), o PHP-FPM apaga o ambiente antes de
  rodar o PHP, e o app não enxerga `IS_PLUGIN_ID`, `IS_APP_IDENTITY_KEY` nem `IS_HOST_BASE_URL`: toda
  identidade falha. Junto, `catch_workers_output = yes` e `display_errors = off`, para o `error_log()`
  ir para o log do pod e nada interno ir ao navegador. O launcher do IS já configura assim.
- **No nginx do pod,** arquivo do `document_root` sai direto; o resto vai para o *front controller*
  com `SCRIPT_FILENAME` fixo e `SCRIPT_NAME=<prefixo>/<front_controller>`. Arquivo oculto (`.env`,
  `.git`) dá 404, e um `.php` nunca sai como fonte. Com `absolute_redirect off`, o redirect do caminho
  sem barra sai relativo.

---

## 5. Erros e idioma

O mesmo padrão do [contrato](POD_CONTRACT.md#12-logs-e-erros):

- **Laravel:** no `bootstrap/app.php` (ou no `Handler`), registre a exceção de domínio para responder
  `{"code", "message"}` traduzido com `__()` e os arquivos `lang/pt` e `lang/en`. O log vai para
  stderr (`LOG_CHANNEL=stderr`) com o contexto da requisição.
- **Symfony:** um *listener* de `kernel.exception` faz o mesmo, com o Translator e o Monolog em
  `php://stderr`.
- **PHP puro:** `set_exception_handler` loga com `error_log` (stderr no PHP-FPM com
  `catch_workers_output = yes`) e responde o JSON traduzido.
- `display_errors = Off` sempre: nada de stack trace no navegador.

---

## 6. Como instalar

```sh
./scripts/build-ispz.sh php-demo-pod     # out/php-demo-pod-<versão>.ispz (com app/vendor, se houver Composer)
iscli -c "plugininstall -path /opt/infinitestack/var/lake/staging/php-demo-pod-0.1.0.ispz -host <host de apps>"
```
