# Levar um app PHP existente para o IS

O que é específico de PHP (sem framework, Laravel, Symfony) ao seguir o
[HOW_TO_PORT_AN_EXISTING_APP.md](HOW_TO_PORT_AN_EXISTING_APP.md). O runtime PHP está em
[PHP.md](PHP.md); o exemplo completo, em [`php-demo-pod/`](php-demo-pod/). No IS, um app PHP roda só
num host de apps.

---

## 1. O que muda e o que não muda

| | Fora do IS | No IS |
|---|---|---|
| quem serve | o Apache, o nginx + PHP-FPM, o `php -S` ou o `artisan serve` de hoje | o nginx e o PHP-FPM do pod, montados pelo launcher do IS |
| entrada | a de hoje | o `php.front_controller`, na pasta `php.document_root` |
| prefixo | nenhum | o `SCRIPT_NAME` começa com `/api/plugins/<plugin_id>` |
| dependências | `composer install` de sempre | `app/vendor` no pacote, instalado pelo `build-pod.sh` |

---

## 2. Entrada: um front controller

No pod, todo caminho que não é um arquivo estático da pasta pública vai para **um** script, o
`php.front_controller`. Um `.php` pedido pelo navegador não é executado direto (PHP.md, seção 4).

- **Laravel, Symfony, Slim e todo app que já entra por `public/index.php`:** `"document_root": "public"`
  e `"front_controller": "index.php"`. Nada muda no código.
- **App feito de vários scripts** (`index.php`, `relatorio.php`, `admin/usuarios.php`): um front
  controller **só do IS**, que executa o script que o caminho pede, como o servidor de hoje faz. Ele
  fica em `infinitestack/is-front.php`, vai para a pasta pública só no pacote, e o manifest diz
  `"front_controller": "is-front.php"`. Fora do IS ele não existe:

```php
<?php
// Front controller used only in the InfiniteStack (php.front_controller in the manifest): the pod
// sends here every path that is not a static file, and this runs the script the path names, as the
// web server of today does. Outside the IS it is never called (HOW_TO_PORT_PHP.md).
declare(strict_types=1);

$base = rtrim(dirname($_SERVER['SCRIPT_NAME']), '/');
$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
$route = substr($path, strlen($base)) ?: '/';
if (str_ends_with($route, '/')) {
    $route .= 'index.php';
}
$root = __DIR__;
$file = realpath($root . $route);
if ($file === false || !str_starts_with($file, $root . '/') || !str_ends_with($file, '.php') || $file === __FILE__) {
    http_response_code(404);
    exit;
}
$_SERVER['SCRIPT_NAME'] = $_SERVER['PHP_SELF'] = $base . substr($file, strlen($root));
$_SERVER['SCRIPT_FILENAME'] = $file;
chdir(dirname($file));
require $file;
```

Ele só executa `.php` de dentro da pasta pública, ajusta `SCRIPT_NAME` e `PHP_SELF` para o script
pedido (com o prefixo) e muda para a pasta dele, para os `require` relativos funcionarem como hoje.

---

## 3. Prefixo

O prefixo chega no `SCRIPT_NAME`; fora do IS ele é vazio. Na página, URLs relativas
(`href="relatorio.php"`, não `href="/relatorio.php"`: POD_CONTRACT.md, seção 5). Um link montado a partir
de `$_SERVER['PHP_SELF']` ou de `dirname($_SERVER['SCRIPT_NAME'])` já sai com o prefixo. O que muda no
Laravel e no Symfony está na seção 2 do [PHP.md](PHP.md#2-as-três-peças-do-host-em-php).

---

## 4. Identidade

Copie o [`Identity.php`](php-demo-pod/package/php-demo-pod/app/src/Identity.php) e o
[`IdentityError.php`](php-demo-pod/package/php-demo-pod/app/src/IdentityError.php) do `php-demo-pod`
(troque o namespace pelo do app). Ao lado deles, a regra de
[HOW_TO_PORT_AN_EXISTING_APP.md, seção 5](HOW_TO_PORT_AN_EXISTING_APP.md#5-identidade-no-is-e-fora-dele):

```php
/** The caller: X-IS-Identity inside the IS, APP_DEV_USER outside it; IdentityError (401) otherwise. */
function currentIdentity(): object
{
    if ((string) getenv('IS_APP_IDENTITY_KEY') !== '') {
        return Identity::fromRequest();
    }
    $user = (string) getenv('APP_DEV_USER');
    if ($user !== '') {
        return (object) ['userId' => $user, 'username' => $user,
                         'role' => getenv('APP_DEV_ROLE') ?: 'USER', 'principalType' => 'user'];
    }
    throw new IdentityError('outside the IS and APP_DEV_USER is not set');
}
```

Fora do IS, `APP_DEV_USER` chega ao PHP como as outras variáveis do servidor de hoje (`SetEnv` no
Apache, `env[...]` no pool do PHP-FPM). O 401 no idioma da pessoa segue a seção 5 do
[PHP.md](PHP.md#5-erros-e-idioma). Um app com login próprio (`$_SESSION`) mantém o login fora do IS e
usa o `currentIdentity()` quando `IS_APP_IDENTITY_KEY` estiver definida.

---

## 5. Configuração e dados

- Valores que mudam entre ambientes: `getenv('X') ?: 'valor de hoje'`.
- Arquivos que o app lê, a partir de `__DIR__`, nunca do diretório de trabalho.
- Gravação: `sys_get_temp_dir()` no IS, a pasta de hoje fora dele:
  `$workDir = getenv('IS_PLUGIN_BASE_PATH') !== false ? sys_get_temp_dir() : __DIR__ . '/../work';`
- Sessões e uploads, no pod, ficam em `/tmp` e somem quando ele reinicia (POD_CONTRACT.md, seção 9).
- Extensões: as da imagem base, listadas na seção 4 do [PHP.md](PHP.md#4-dependências-e-imagem).
- Banco: a seção 6 do [guia geral](HOW_TO_PORT_AN_EXISTING_APP.md#6-configuração-dados-e-disco).

---

## 6. Empacotar

No `infinitestack/build-pod.sh` ([HOW_TO_PORT_AN_EXISTING_APP.md, seção 3](HOW_TO_PORT_AN_EXISTING_APP.md#3-a-pasta-infinitestack-no-projeto)),
o `prepare_app` copia o projeto sem `vendor`, põe o front controller do IS na pasta pública (só no app de
vários scripts) e instala as dependências de produção com o Composer. As extensões vêm da imagem base
do pod, não da imagem do Composer, daí o `--ignore-platform-reqs`:

```sh
prepare_app() {
    rsync -a --exclude vendor --exclude .git --exclude /build --exclude /infinitestack \
        "$project/" "$package/app/"
    cp "$here/is-front.php" "$package/app/public/"      # only for an app made of several scripts
    if [ -f "$package/app/composer.json" ]; then
        docker run --rm -u "$(id -u):$(id -g)" -e COMPOSER_HOME=/tmp/composer -v "$package/app":/app -w /app \
            composer:2 install --no-dev --optimize-autoloader --no-interaction --ignore-platform-reqs >/dev/null
    fi
}
```

No manifest, `"runtime": "php"` e o bloco `php` da [seção 2](#2-entrada-um-front-controller).

---

## 7. Testar como o IS roda, sem o IS

O [`php-demo-pod/dev/`](php-demo-pod/dev/) monta o mesmo arranjo do pod (nginx na frente, PHP-FPM com
`clear_env = no` atrás, o prefixo no `SCRIPT_NAME`). Copie-o para o projeto e troque, no `nginx.conf` e
no `run.sh`, o prefixo, a pasta pública e o front controller pelos do app; monte
`build/ispz/package/<plugin_id>` em `/opt/isapp`. Abra `.../api/plugins/<plugin_id>/` e percorra as
telas. Depois, sirva o app do jeito de sempre: ele continua em `/`.

---

## 8. Problemas específicos

Os comuns estão no [guia geral](HOW_TO_PORT_AN_EXISTING_APP.md#10-problemas-comuns).

| Sintoma | Causa | Correção |
|---|---|---|
| todo `.php` cai na página inicial no IS | app de vários scripts com `index.php` como front controller | [seção 2](#2-entrada-um-front-controller) |
| `require` de arquivo relativo falha só no IS | o diretório de trabalho não é o do script | o `is-front.php` da [seção 2](#2-entrada-um-front-controller), ou caminhos com `__DIR__` |
| `getenv()` vazio fora do IS | o servidor de hoje não passa a variável ao PHP | `SetEnv` ou `env[...]` ([seção 4](#4-identidade)) |
| `Call to undefined function` no pod | extensão que a imagem base não tem | PHP.md, seção 4 |
| `Class ... not found` no pod | `vendor` fora do pacote | [seção 6](#6-empacotar) |
