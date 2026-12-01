#!/usr/bin/env bash
# Builds out/node-demo-pod-<version>.ispz (NODE.md). The IS does not run npm: the package carries
# app/node_modules, installed here with `npm ci --omit=dev` from package-lock.json, inside the
# Node image the IS uses (Linux x86_64), so a module with native code is built for the pod.
#
#   node-demo-pod/scripts/build.sh
#
# The package is staged in build/ (package/ holds only what is written by hand) and checked and
# zipped by the shared ../scripts/build-ispz.sh.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
repo="$(cd "$here/.." && pwd)"
plugin_id=node-demo-pod
image="${NODE_IMAGE:-node:22-bookworm-slim}"
stage="$here/build/stage"
package="$stage/package/$plugin_id"

rm -rf "$here/build"
mkdir -p "$package"
cp -R "$here/package/$plugin_id/." "$package/"
docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -e npm_config_cache=/tmp/npm \
    -v "$package/app":/app -w /app "$image" \
    npm ci --omit=dev --ignore-scripts --no-audit --no-fund >/dev/null

"$repo/scripts/build-ispz.sh" "$stage" >/dev/null
version="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$package/plugin-manifest.json")"
mkdir -p "$here/out"
mv "$stage/out/$plugin_id-$version.ispz" "$here/out/$plugin_id-$version.ispz"
echo "$here/out/$plugin_id-$version.ispz ($(du -h "$here/out/$plugin_id-$version.ispz" | cut -f1))"
