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
TEXT_SUFFIXES = {".html", ".htm", ".js", ".mjs", ".cjs", ".css", ".py", ".jinja", ".j2", ".php", ".twig"}
# The runtimes the IS knows today. "external" runs nowhere in the IS: the customer deploys it (EXTERNAL.md).
SUPPORTED_RUNTIMES = {"python", "jvm", "native", "node", "php", "external"}
HOST_ONLY_RUNTIMES = {"node", "php"}
JAVA_RUNTIMES = {"jvm", "native"}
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
    runtime = m.get("runtime") or "jvm"   # no runtime is a JVM app, as in the agent-apps
    if runtime not in SUPPORTED_RUNTIMES:
        errors.append(f'runtime {runtime!r}: the IS knows "python", "jvm", "native", "node", "php" and "external" (POD_CONTRACT.md)')
    if runtime in HOST_ONLY_RUNTIMES:
        warnings.append(f'runtime "{runtime}" runs only on an app host: install with -host <host> ({runtime.upper()}.md)')
    if runtime == "python":
        check_python(root, m, errors, warnings)
    elif runtime == "php":
        check_php(root, m, errors)
    elif runtime == "node":
        check_node(root, m, errors, warnings)
    elif runtime in JAVA_RUNTIMES:
        check_java(root, m, runtime, errors)
    elif runtime == "external":
        check_external(root, m, errors, warnings)
    heap = (m.get("resources") or {}).get("max_heap_mb")
    if runtime != "external" and (not isinstance(heap, int) or heap <= 0):
        warnings.append("resources.max_heap_mb not set: measure the RSS of the app and set it with headroom")

    check_files(root, errors, warnings, runtime)
    return report(errors, warnings)


def check_external(root, m, errors, warnings):
    """An app the customer deploys (EXTERNAL.md): manifest and permissions only, and the identity
    choice stated. What the IS does not support yet is refused here, as the IS refuses it."""
    external = m.get("external")
    choice = external.get("verifies_identity") if isinstance(external, dict) else None
    if not isinstance(choice, bool):
        errors.append("external.verifies_identity must be true or false: the customer's choice, stated (EXTERNAL.md, section 5)")
    if isinstance(external, dict) and external.get("calls_is") is True:
        errors.append("external.calls_is true is not supported by the IS yet: use false (EXTERNAL.md)")
    if (root / "app").exists():
        errors.append("app/: an external package carries no code; the app runs where the customer deployed it")
    if not (root / "config" / "plugin-permissions.json").is_file():
        errors.append("config/plugin-permissions.json is missing")
    warnings.append(f"external app: install with -url https://<app>, or set it with setappurl -app {m.get('plugin_id', '<id>')} "
                    "-url https://<app> -confirm (EXTERNAL.md, section 3)")
    if choice is False:
        warnings.append("external.verifies_identity is false: whoever opens the app's own URL directly skips the IS login")
    elif choice is True:
        warnings.append("external.verifies_identity is true: plugininstall shows the app's key once; it goes to "
                        "IS_APP_IDENTITY_KEY where the app runs (EXTERNAL.md, section 5)")


def check_java(root, m, runtime, errors):
    """The agent-apps package of a Spring Boot app: what ExtensionPackageService of the IS requires."""
    if runtime == "jvm" and not (root / "app" / "plugin.jar").is_file():
        errors.append("app/plugin.jar is missing (build it with the pod's scripts/build.sh jvm)")
    if runtime == "native":
        if not (root / "app" / "plugin").is_file():
            errors.append("app/plugin is missing (build it with the pod's scripts/build.sh native)")
        native = m.get("native") or {}
        if native.get("os") != "linux" or native.get("arch") not in ("x86_64", "aarch64") or not native.get("glibc_min"):
            errors.append('native must be {"os": "linux", "arch": "x86_64", "glibc_min": "<from the binary>"}')
    if not (root / "app" / "launch.properties").is_file():
        errors.append("app/launch.properties is missing")
    if runtime == "jvm" and not m.get("entrypoint"):
        errors.append("entrypoint (the main class) is missing")
    web = m.get("web") or {}
    if web.get("thymeleaf") is not True or web.get("local_assets_only") is not True:
        errors.append("web.thymeleaf and web.local_assets_only must be true")
    for template in ("isp-index.html", "isp-status.html"):
        if not (root / "web" / "templates" / template).is_file():
            errors.append(f"web/templates/{template} is missing")
    templates = root / "web" / "templates"
    if templates.is_dir():
        for t in templates.iterdir():
            if t.is_file() and not t.name.startswith("isp-"):
                errors.append(f"web/templates/{t.name}: template names start with isp-")


def check_node(root, m, errors, warnings):
    """The IS does not run npm: the package carries app/node_modules (the pod's scripts/build.sh)."""
    entry = (m.get("node") or {}).get("entrypoint", "")
    file = entry.split("#")[0]
    if not file or not (root / "app" / file).is_file():
        errors.append('node.entrypoint must be "<file relative to app/>#<export>", and the file must exist')
    for required in ("package.json", "package-lock.json"):
        if not (root / "app" / required).is_file():
            errors.append(f"app/{required} is missing")
    package_json = root / "app" / "package.json"
    if package_json.is_file():
        dependencies = json.loads(package_json.read_text(encoding="utf-8")).get("dependencies") or {}
        if dependencies and not (root / "app" / "node_modules").is_dir():
            errors.append("app/node_modules is missing: the IS does not run npm; build with the pod's "
                          "scripts/build.sh (npm ci --omit=dev in the Node image)")
    if any((root / "app").rglob("*.node")):
        warnings.append("compiled Node modules (.node) in the package: they must be built for linux x86_64")


def check_php(root, m, errors):
    php = m.get("php") or {}
    docroot = php.get("document_root", "")
    front = php.get("front_controller", "")
    if not docroot or not (root / "app" / docroot).is_dir():
        errors.append("php.document_root must name a folder under app/ (usually public)")
    elif not front or not (root / "app" / docroot / front).is_file():
        errors.append(f"php.front_controller must be a file in app/{docroot}/ (usually index.php)")
    composer = root / "app" / "composer.json"
    if composer.is_file():
        require = json.loads(composer.read_text(encoding="utf-8")).get("require") or {}
        packages = [r for r in require if r != "php" and not r.startswith("ext-")]
        if packages and not (root / "app" / "vendor" / "autoload.php").is_file():
            errors.append("app/vendor/autoload.php is missing: the IS does not run Composer; run "
                          "composer install --no-dev --optimize-autoloader before packaging")


def check_python(root, m, errors, warnings):
    entry = (m.get("python") or {}).get("entrypoint", "")
    if ":" not in entry:
        errors.append('python.entrypoint must be "module:attribute", relative to app/')
    else:
        module = entry.split(":")[0].replace(".", "/")
        if not ((root / "app" / f"{module}.py").is_file() or (root / "app" / module / "__init__.py").is_file()):
            errors.append(f"python.entrypoint {entry!r}: neither app/{module}.py nor app/{module}/__init__.py exists")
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


def check_files(root, errors, warnings, runtime):
    allowed_top = {"app", "config", "plugin-manifest.json", "checksums.sha256"}
    if runtime in JAVA_RUNTIMES:
        allowed_top.add("web")
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        top = rel.split("/")[0]
        if top not in allowed_top:
            errors.append(f"{rel}: only app/, config/ and plugin-manifest.json go in the package "
                          "(an app host gets app/ only)")
        if "__pycache__" in rel or rel.endswith(".pyc"):
            errors.append(f"{rel}: compiled Python in the package")
        third_party = "/vendor/" in rel or "/node_modules/" in rel
        if path.suffix.lower() in TEXT_SUFFIXES and not third_party:
            text = path.read_text(encoding="utf-8", errors="replace")
            for n, line in enumerate(text.splitlines(), 1):
                if ABSOLUTE_PATH.search(line):
                    errors.append(f"{rel}:{n}: absolute URL path; use a relative one (POD_CONTRACT.md, Prefixo)")
                if EXTERNAL.search(line):
                    errors.append(f"{rel}:{n}: resource from another site (CDN, fonts); vendor it under app/")
                if SECRET.search(line):
                    errors.append(f"{rel}:{n}: what looks like a credential in the code; it comes from the environment")
        if path.suffix == ".py" and rel.startswith("app/") and leaves_app(path, rel):
            warnings.append(f"{rel}: reads something outside app/ (../ or Path(__file__).parent...): "
                            "only app/ exists on an app host")


FILE_PARENTS = re.compile(r"Path\(__file__\)(?:\.resolve\(\))?((?:\.parent)+)")
UP_IN_STRING = re.compile(r"""["'][^"'\n]*\.\./""")


def leaves_app(path, rel):
    """True when the module climbs above app/: Path(__file__) with more .parent than its depth in
    app/ allows (app/main.py may use one, app/pkg/mod.py two), or "../" inside a string."""
    text = path.read_text(encoding="utf-8", errors="replace")
    allowed = rel.count("/")          # app/main.py -> 1, app/pkg/mod.py -> 2
    for match in FILE_PARENTS.finditer(text):
        if match.group(1).count(".parent") > allowed:
            return True
    return bool(UP_IN_STRING.search(text))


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
