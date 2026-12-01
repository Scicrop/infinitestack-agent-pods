#!/usr/bin/env bash
# Runs the pod locally the way the planned Node runtime of the IS would (NODE.md): dependencies
# installed with `npm ci --omit=dev` into a copy of app/ (the package never carries node_modules),
# served by the reference launcher dev/is_app_host.mjs under /api/plugins/node-demo-pod/.
#
#   node-demo-pod/dev/run.sh       then open http://127.0.0.1:18805/api/plugins/node-demo-pod/
#
# IS_APP_IDENTITY_KEY (optional) is a test key, so /me can be tried with a token signed by it.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
package="$(cd "$here/../package/node-demo-pod" && pwd)"
run="$here/.run"

rm -rf "$run"
mkdir -p "$run"
cp -R "$package/." "$run/"
(cd "$run/app" && npm ci --omit=dev --ignore-scripts --no-audit --no-fund >/dev/null)

exec env IS_PLUGIN_ID=node-demo-pod IS_PLUGIN_BASE_PATH=/api/plugins/node-demo-pod \
    IS_PLUGIN_INSTALL_PATH="$run" IS_NODE_ENTRYPOINT="server.js#app" \
    IS_APP_PORT="${IS_APP_PORT:-18805}" IS_APP_MAX_MEMORY_MB=128 \
    IS_APP_IDENTITY_KEY="${IS_APP_IDENTITY_KEY:-}" \
    node "$here/is_app_host.mjs"
