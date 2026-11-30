# Agent Pod em PHP

**Estado: planejado.** O IS ainda não tem runtime PHP: um manifest com `runtime: "php"` é recusado.
Este documento fixa o desenho, para que o runtime seja só implementação. As regras de todo pod estão
em [POD_CONTRACT.md](POD_CONTRACT.md).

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
| SDK | pacote `infinitestack/app` (Composer), do IS: `Identity::fromHeaders()` com `hash_hmac('sha256', ..., true)` e `hash_equals`, um *middleware* para Laravel e para Symfony e o `ISClient` para a API interna |

---

## 3. Manifest (proposto)

```json
"runtime": "php",
"php": { "document_root": "public", "front_controller": "index.php" },
"resources": { "max_heap_mb": 256 }
```

`document_root` é relativo a `app/`. O `app/composer.json` e o `app/composer.lock` são obrigatórios.

---

## 4. Dependências e imagem

- **Na imagem do pod:** o IS roda `composer install --no-dev --optimize-autoloader` ao montar a
  imagem, sem rodar nada no cluster.
- **Extensões** (`pdo_pgsql`, `intl`, `mbstring`, `gd`) vêm da imagem base, não do pacote. Imagem
  base: `infinitestack-phpapp-base` (PHP-FPM e nginx, Debian, uid 10001), com um conjunto declarado de
  extensões.
- **Na instância:** o contêiner do back não tem PHP. Um pod PHP rodaria só em host de apps, até que o
  back passe a trazer PHP.
- O tamanho do pool do PHP-FPM (`pm.max_children`) é o que mais pesa na memória: cada *worker* custa
  de 20 a 60 MB. Dimensione o `max_heap_mb` pelo pool.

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

## 6. O que falta no IS

1. o runtime `php` no back: validação do manifest, ambiente e subida;
2. o launcher PHP (supervisor do PHP-FPM e do nginx) e o SDK `infinitestack/app`;
3. a imagem base `infinitestack-phpapp-base` e o `composer install` na montagem da imagem;
4. um `php-demo-pod` (Laravel ou Symfony) neste repositório, testado num host de apps.
