#!/usr/bin/env bash
# Builds <pod>/out/<plugin_id>-<version>.ispz from <pod>/package/<plugin_id>/.
#
#   ./scripts/build-ispz.sh fastapi-demo-pod
#
# Checks the package against POD_CONTRACT.md (scripts/check_pod.py and scripts/check_ascii.py),
# writes checksums.sha256 and
# zips the folder. Nothing is compiled: the IS installs app/requirements.txt in its own environment,
# or in the app image when the pod runs on an app host.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
pod="$(cd "${1:?usage: $0 <pod directory>}" && pwd)"
package="$(find "$pod/package" -mindepth 1 -maxdepth 1 -type d | head -1)"
[ -n "$package" ] || { echo "no package/<plugin_id>/ in $pod" >&2; exit 1; }
plugin_id="$(basename "$package")"

find "$package" -name __pycache__ -type d -prune -exec rm -rf {} +
python3 "$here/check_pod.py" "$package"
python3 "$here/check_ascii.py" "$package"
version="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$package/plugin-manifest.json")"

(cd "$package" && find . -type f ! -name checksums.sha256 | sed 's|^\./||' | LC_ALL=C sort \
    | xargs -d '\n' sha256sum > checksums.sha256)

mkdir -p "$pod/out"
rm -f "$pod/out/$plugin_id-$version.ispz"
(cd "$pod/package" && zip -qr "$pod/out/$plugin_id-$version.ispz" "$plugin_id")
echo "$pod/out/$plugin_id-$version.ispz"
