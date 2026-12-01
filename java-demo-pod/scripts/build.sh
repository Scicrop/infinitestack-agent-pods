#!/usr/bin/env bash
# Builds out/java-demo-pod-<version>[-jvm].ispz (JAVA.md).
#
#   scripts/build.sh native     GraalVM native executable, the recommended runtime (default)
#   scripts/build.sh jvm        plain jar on the JVM
#
# The package is staged in build/ (never in package/, which holds only what is written by hand)
# and checked and zipped by the shared ../scripts/build-ispz.sh. Maven's repository goes to
# MAVEN_REPO (default: ~/.m2/repository).
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
repo="$(cd "$here/.." && pwd)"
plugin_id=java-demo-pod
mode="${1:-native}"
maven_repo="${MAVEN_REPO:-$HOME/.m2/repository}"
image="${NATIVE_IMAGE:-ghcr.io/graalvm/native-image-community:17}"   # Oracle Linux, glibc 2.34
stage="$here/build/stage"
package="$stage/package/$plugin_id"
mkdir -p "$maven_repo"
maven_repo="$(cd "$maven_repo" && pwd)"

rm -rf "$here/build"
mkdir -p "$package/web/templates"
cp -R "$here/package/$plugin_id/." "$package/"
cp "$here"/src/main/resources/templates/isp-*.html "$package/web/templates/"

case "$mode" in
  jvm)
    (cd "$here" && mvn -B -q -DskipTests -Dmaven.repo.local="$maven_repo" clean package)
    cp "$here/target/$plugin_id.jar" "$package/app/plugin.jar"
    suffix=-jvm
    ;;
  native)
    # Compiled inside the GraalVM image, so the binary links against its glibc (2.34) and runs on
    # the IS container (Debian 12, glibc 2.36). Maven comes from the host.
    docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp/h \
      -v "$here":/src -v "$maven_repo":/tmp/h/repository \
      -v /usr/share/maven:/usr/share/maven:ro -v /usr/share/java:/usr/share/java:ro -v /etc/maven:/etc/maven:ro \
      -w /src --entrypoint /usr/share/maven/bin/mvn "$image" \
      -B -q -Pnative -DskipTests -Dmaven.repo.local=/tmp/h/repository clean native:compile
    binary="$here/target/$plugin_id"
    [ -x "$binary" ] || { echo "native binary not found: $binary" >&2; exit 1; }
    cp "$binary" "$package/app/plugin"
    glibc="$(objdump -T "$binary" | grep -oE 'GLIBC_[0-9.]+' | sed 's/GLIBC_//' | sort -Vu | tail -n 1)"
    python3 - "$package/plugin-manifest.json" "$(uname -m)" "$glibc" <<'PY'
import json, sys
path, arch, glibc = sys.argv[1:4]
manifest = json.load(open(path))
manifest["runtime"] = "native"
manifest["native"] = {"os": "linux", "arch": arch, "glibc_min": glibc}
json.dump(manifest, open(path, "w"), ensure_ascii=False, indent=2)
PY
    suffix=
    ;;
  *)
    echo "usage: $0 native|jvm" >&2; exit 2 ;;
esac

"$repo/scripts/build-ispz.sh" "$stage" >/dev/null
version="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$package/plugin-manifest.json")"
mkdir -p "$here/out"
mv "$stage/out/$plugin_id-$version.ispz" "$here/out/$plugin_id-$version$suffix.ispz"
echo "$here/out/$plugin_id-$version$suffix.ispz ($(du -h "$here/out/$plugin_id-$version$suffix.ispz" | cut -f1))"
