<?php
declare(strict_types=1);

/*
 * Front controller of the PHP demo pod (PHP.md). The web server sends every request that is not a
 * file under public/ here, with SCRIPT_NAME = <base path>/index.php: the base path the IS serves the
 * app under is dirname(SCRIPT_NAME), and the page uses relative URLs only.
 */

require __DIR__ . '/../src/IdentityError.php';
require __DIR__ . '/../src/Identity.php';
require __DIR__ . '/../src/Messages.php';

use DemoPod\Identity;
use DemoPod\IdentityError;
use DemoPod\Messages;

/** Errors to stderr (the pod log, `lslog -app <id>`), with context; never to the browser. */
function logLine(string $level, string $message): void
{
    error_log(sprintf('%s [php_demo_pod] %s', $level, $message));
}

/** The JSON every error answers with: a stable code and a message in the person's language. */
function sendError(int $status, string $code, string $messageKey): void
{
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode(['code' => $code, 'message' => Messages::get($messageKey)], JSON_UNESCAPED_UNICODE);
}

set_exception_handler(function (Throwable $e): void {
    logLine('ERROR', sprintf('Unhandled error | method: %s | path: %s | %s: %s%s%s',
        $_SERVER['REQUEST_METHOD'] ?? '-', $_SERVER['REQUEST_URI'] ?? '-', get_class($e), $e->getMessage(),
        PHP_EOL, $e->getTraceAsString()));
    sendError(500, 'INTERNAL_ERROR', 'unexpected');
});

$basePath = rtrim(dirname($_SERVER['SCRIPT_NAME'] ?? '/index.php'), '/');
$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
$route = substr($path, strlen($basePath)) ?: '/';

switch ($route) {
    case '/':
    case '/index.php':
        header('Content-Type: text/html; charset=utf-8');
        $lang = Messages::language();
        $t = fn (string $key): string => htmlspecialchars(Messages::get($key), ENT_QUOTES);
        // Relative URLs: the page is <base path>/, so "assets/..." and "me" resolve under the prefix.
        echo <<<HTML
<!doctype html>
<html lang="{$lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{$t('title')}</title>
<style>
  :root { --bg: #0b1020; --text: #e5e7eb; --muted: #9ca3af; --card: #111827; --error: #f87171; }
  body { margin: 0; min-height: 100vh; background: var(--bg); color: var(--text);
         font-family: system-ui, sans-serif; display: flex; flex-direction: column; align-items: center; }
  header { padding: 40px 16px 8px; text-align: center; }
  header img { width: min(438px, 80vw); height: auto; }
  header p { color: var(--muted); margin: 12px 0 0; }
  main { padding: 24px 16px 48px; display: flex; flex-direction: column; align-items: center; gap: 24px; }
  main img { width: min(640px, 92vw); height: auto; border-radius: 12px; box-shadow: 0 10px 40px rgba(0,0,0,.5); }
  section { background: var(--card); border-radius: 8px; padding: 12px 16px; width: min(640px, 92vw); box-sizing: border-box; }
  section h2 { font-size: 14px; color: var(--muted); margin: 0 0 8px; }
  pre { margin: 0; white-space: pre-wrap; } .error { color: var(--error); }
</style>
</head>
<body>
<header>
  <img src="assets/infinitestack-logo.svg" alt="InfiniteStack">
  <p>{$t('subtitle')}</p>
</header>
<main>
  <img src="assets/animation.gif" alt="{$t('animation_alt')}">
  <section><h2>{$t('who_am_i')}</h2><pre id="me">...</pre></section>
</main>
<script>
fetch("me", { headers: { "Accept": "application/json" } })
  .then(async r => { const body = await r.json(); if (!r.ok) throw new Error(body.message); return body; })
  .then(j => { document.getElementById("me").textContent = JSON.stringify(j, null, 2); })
  .catch(e => { const el = document.getElementById("me"); el.textContent = e.message; el.className = "error"; });
</script>
</body>
</html>
HTML;
        break;

    case '/me':
        try {
            $user = Identity::fromRequest();
        } catch (IdentityError $e) {
            logLine('WARNING', sprintf('Request without a valid X-IS-Identity | path: %s | error: %s', $path, $e->getMessage()));
            sendError(401, 'UNAUTHORIZED', 'unauthorized');
            break;
        }
        header('Content-Type: application/json; charset=utf-8');
        echo json_encode(['user_id' => $user->userId, 'username' => $user->username, 'role' => $user->role,
            'principal_type' => $user->principalType]);
        break;

    default:
        sendError(404, 'NOT_FOUND', 'not_found');
}
