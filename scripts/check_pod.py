#!/usr/bin/env python3
"""Checks an Agent Pod package against the rules of POD_CONTRACT.md before it is zipped.

    python3 scripts/check_pod.py <pod>/package/<plugin_id>

Errors stop the build: the IS would refuse the package, or the app would break once it runs under
/api/plugins/<id>/ or on an app host. Warnings are printed and do not stop it. Standard library only.
"""

import json
import re
import sys
from pathlib import Path

PLUGIN_ID = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
VERSION = re.compile(r"^\d+\.\d+\.\d+$")
TEXT_SUFFIXES = {".html", ".htm", ".js", ".mjs", ".css", ".py", ".jinja", ".j2"}
# An absolute URL path in a page, script or template: it ignores the prefix the IS serves the app at.
ABSOLUTE_PATH = re.compile(r"""(?:href|src|action)\s*=\s*["']/(?!/)|fetch\(\s*[`"']/(?!/)|EventSource\(\s*[`"']/(?!/)""")
EXTERNAL = re.compile(r"""(?:href|src)\s*=\s*["'](?:https?:)?//(?!www\.w3\.org)|@import\s+url\(\s*["']?https?://|fetch\(\s*[`"']https?://""")
SECRET = re.compile(r"""(?i)(password|passwd|secret|api[_-]?key|token)\s*=\s*["'][^"'\s]{6,}["']""")


def main(package):
    errors, warnings = [], []
    root = Path(package)
    manifest_file = root / "plugin-manifest.json"
    if not manifest_file.is_file():
        return report([f"{manifest_file} not found"], [])
    m = json.loads(manifest_file.read_text(encoding="utf-8"))
    pid = m.get("plugin_id", "")

    if not PLUGIN_ID.match(pid):
        errors.append(f"plugin_id {pid!r}: lowercase letters, digits and dashes")
    if root.name != pid:
        errors.append(f"the package folder is {root.name!r} but plugin_id is {pid!r}: they must be the same")
    if not VERSION.match(str(m.get("version", ""))):
        errors.append("version must be X.Y.Z")
    if m.get("base_path") != f"/api/plugins/{pid}":
        errors.append(f"base_path must be /api/plugins/{pid}")
    for flag in ("requires_host_authentication", "requires_host_authorization", "requires_host_datasource"):
        if m.get(flag) is not True:
            errors.append(f"{flag} must be true (the IS refuses the package otherwise, even if the app uses no database)")
    for flag in ("allows_own_user_store", "allows_own_datasource"):
        if m.get(flag) is not False:
            errors.append(f"{flag} must be false")
    if m.get("runtime") != "python":
        errors.append('runtime must be "python": it is the only pod runtime the IS runs today (POD_CONTRACT.md)')
    entry = (m.get("python") or {}).get("entrypoint", "")
    if ":" not in entry:
        errors.append('python.entrypoint must be "module:attribute", relative to app/')
    else:
        module = entry.split(":")[0].replace(".", "/")
        if not ((root / "app" / f"{module}.py").is_file() or (root / "app" / module / "__init__.py").is_file()):
            errors.append(f"python.entrypoint {entry!r}: neither app/{module}.py nor app/{module}/__init__.py exists")
    heap = (m.get("resources") or {}).get("max_heap_mb")
    if not isinstance(heap, int) or heap <= 0:
        warnings.append("resources.max_heap_mb not set: measure the RSS of the app and set it with headroom")

    req = root / "app" / "requirements.txt"
    if not req.is_file():
        errors.append("app/requirements.txt is missing")
    else:
        lines = [l.split("#")[0].strip().lower() for l in req.read_text(encoding="utf-8").splitlines()]
        names = {re.split(r"[<>=!~\[; ]", l)[0] for l in lines if l}
        if "uvicorn" not in names:
            errors.append("app/requirements.txt must include uvicorn: the launcher serves the app with it")
        for own in ("infinitestack_app", "infinitestack-app"):
            if own in names:
                errors.append("do not list infinitestack_app: the IS ships the SDK with the launcher")
        if "xgboost" in names:
            warnings.append("xgboost pulls the CUDA NCCL wheel (~200 MB) on Linux: use xgboost-cpu unless the app needs a GPU")
        if "fastapi" in names and not any(re.match(r"fastapi\s*>=\s*0\.(1[1-9]\d|109)", l) or
                                          re.match(r"fastapi\s*>=\s*[1-9]", l) for l in lines):
            warnings.append("pin fastapi>=0.109: older Starlette does not route by root_path")

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        top = rel.split("/")[0]
        if top not in ("app", "config", "plugin-manifest.json", "checksums.sha256"):
            errors.append(f"{rel}: only app/, config/ and plugin-manifest.json go in the package "
                          "(an app host gets app/ only)")
        if "__pycache__" in rel or rel.endswith(".pyc"):
            errors.append(f"{rel}: compiled Python in the package")
        if path.suffix.lower() in TEXT_SUFFIXES and "/vendor/" not in rel:
            text = path.read_text(encoding="utf-8", errors="replace")
            for n, line in enumerate(text.splitlines(), 1):
                if ABSOLUTE_PATH.search(line):
                    errors.append(f"{rel}:{n}: absolute URL path; use a relative one (POD_CONTRACT.md, Prefixo)")
                if EXTERNAL.search(line):
                    errors.append(f"{rel}:{n}: resource from another site (CDN, fonts); vendor it under app/")
                if SECRET.search(line):
                    errors.append(f"{rel}:{n}: what looks like a credential in the code; it comes from the environment")
        if re.search(r"""\.\./|parent\s*/\s*["']""", path.read_text(encoding="utf-8", errors="replace")
                     if path.suffix == ".py" else ""):
            warnings.append(f"{rel}: reads something above its folder (../ or .parent /): only app/ exists on an app host")

    return report(errors, warnings)


def report(errors, warnings):
    for w in warnings:
        print(f"warning: {w}")
    for e in errors:
        print(f"error:   {e}")
    if errors:
        print(f"{len(errors)} error(s): the package was not built")
        return 1
    print("pod rules: ok")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__.strip())
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
