#!/usr/bin/env bash
# Runs the pod locally the way the planned PHP runtime of the IS would serve it (PHP.md):
# nginx in front, PHP-FPM behind, the pod under /api/plugins/php-demo-pod/.
#
#   php-demo-pod/dev/run.sh up      then open http://127.0.0.1:18803/api/plugins/php-demo-pod/
#   php-demo-pod/dev/run.sh down
#
# IS_APP_IDENTITY_KEY (optional) is a test key, so /me can be tried with a token signed by it.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
package="$(cd "$here/../package/php-demo-pod" && pwd)"
net=php-demo-pod-net

case "${1:-up}" in
  up)
    # Containers left stopped (a reboot, a failed run) keep their names: start from scratch.
    docker rm -f php-demo-pod-web php-demo-pod-php >/dev/null 2>&1 || true
    docker network inspect "$net" >/dev/null 2>&1 || docker network create "$net" >/dev/null
    docker run -d --name php-demo-pod-php --network "$net" --network-alias php \
        -e IS_PLUGIN_ID=php-demo-pod -e IS_PLUGIN_BASE_PATH=/api/plugins/php-demo-pod \
        -e IS_APP_IDENTITY_KEY="${IS_APP_IDENTITY_KEY:-}" \
        -v "$package:/opt/isapp:ro" -v "$here/php-fpm-pod.conf:/usr/local/etc/php-fpm.d/zz-pod.conf:ro" \
        php:8.3-fpm-alpine >/dev/null
    docker run -d --name php-demo-pod-web --network "$net" -p 127.0.0.1:18803:8080 \
        -v "$package:/opt/isapp:ro" -v "$here/nginx.conf:/etc/nginx/conf.d/default.conf:ro" \
        nginx:1.27-alpine >/dev/null
    echo "http://127.0.0.1:18803/api/plugins/php-demo-pod/   (log: docker logs -f php-demo-pod-php)"
    ;;
  down)
    docker rm -f php-demo-pod-web php-demo-pod-php >/dev/null 2>&1 || true
    docker network rm "$net" >/dev/null 2>&1 || true
    ;;
  *)
    echo "usage: $0 up|down" >&2; exit 2 ;;
esac
