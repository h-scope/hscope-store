"""Check the store's extension listings and build index.json.

    python tools/store.py check    validate every extensions/<id>/extension.json
    python tools/store.py index    validate, then write index.json

Checking downloads each listed file from GitHub at the pinned commit, verifies
its SHA-256 and that Python files compile. It never runs extension code.
"""

import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT_DIR = ROOT / "extensions"
INDEX = ROOT / "index.json"

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,39}$")
REPO_RE = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
VERSION_RE = re.compile(r"^\d+(\.\d+){0,3}$")
REQ_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*(\[[A-Za-z0-9,._-]+\])?(==|>=|~=)[A-Za-z0-9._*+!-]+$")
MAX_FILES = 50
MAX_TOTAL = 5 * 1024 * 1024
FIELDS = {
    "id": str, "name": str, "author": str, "description": str, "version": str,
    "repo": str, "commit": str, "files": list, "entry": str,
}
OPTIONAL = {"homepage": str, "root": str, "requirements": list}


def safe_rel(path: str) -> bool:
    parts = path.replace("\\", "/").split("/")
    return bool(path) and not path.startswith("/") and ":" not in path and all(p not in ("", ".", "..") for p in parts)


def fetch(repo: str, commit: str, path: str) -> bytes:
    url = f"https://raw.githubusercontent.com/{repo}/{commit}/{path}"
    req = urllib.request.Request(url, headers={"User-Agent": "hscope-store-check"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read(MAX_TOTAL + 1)


def check_one(folder: Path) -> tuple[dict, list[str]]:
    errors = []
    try:
        m = json.loads((folder / "extension.json").read_text(encoding="utf-8"))
    except Exception as e:
        return {}, [f"extension.json is not valid JSON: {e}"]
    if not isinstance(m, dict):
        return {}, ["extension.json must be an object"]

    for key, kind in FIELDS.items():
        if not isinstance(m.get(key), kind) or (kind is str and not m[key].strip()):
            errors.append(f"'{key}' is missing or not a {kind.__name__}")
    for key, kind in OPTIONAL.items():
        if key in m and not isinstance(m[key], kind):
            errors.append(f"'{key}' must be a {kind.__name__}")
    unknown = set(m) - set(FIELDS) - set(OPTIONAL)
    if unknown:
        errors.append(f"unknown fields: {', '.join(sorted(unknown))}")
    if errors:
        return m, errors

    if m["id"] != folder.name or not ID_RE.match(m["id"]):
        errors.append(f"'id' must equal the folder name ({folder.name}) and use a-z, 0-9 and '-'")
    if len(m["name"]) > 40:
        errors.append("'name' is longer than 40 characters")
    if len(m["description"]) > 200:
        errors.append("'description' is longer than 200 characters")
    if not VERSION_RE.match(m["version"]):
        errors.append("'version' must look like 1.2.3")
    if not REPO_RE.match(m["repo"]):
        errors.append("'repo' must be owner/name on GitHub")
    if not COMMIT_RE.match(m["commit"]):
        errors.append("'commit' must be a full 40-character commit hash")
    if "homepage" in m and not m["homepage"].startswith("https://"):
        errors.append("'homepage' must be an https:// link")
    for req in m.get("requirements", []):
        if not isinstance(req, str) or not REQ_RE.match(req):
            errors.append(f"requirement {req!r} must be a package with a version, e.g. g-python==0.1.6")

    root = m.get("root", "").strip("/")
    if root and not safe_rel(root):
        errors.append("'root' must be a plain folder path inside the repo")
    files = m["files"]
    if not files or len(files) > MAX_FILES:
        errors.append(f"'files' must list 1 to {MAX_FILES} files")
    installed = []
    for f in files:
        if not isinstance(f, dict) or not isinstance(f.get("path"), str) or not isinstance(f.get("sha256"), str):
            errors.append("each file needs 'path' and 'sha256'")
            continue
        p = f["path"]
        if not safe_rel(p) or (root and not p.startswith(root + "/")):
            errors.append(f"file {p!r} must be a plain path inside '{root or '.'}'")
            continue
        if not SHA_RE.match(f["sha256"]):
            errors.append(f"file {p!r}: 'sha256' must be 64 lowercase hex characters")
        installed.append(p[len(root) + 1:] if root else p)
    if m["entry"] not in installed or not m["entry"].endswith(".py"):
        errors.append("'entry' must be one of the listed .py files (relative to 'root')")
    if errors:
        return m, errors

    total = 0
    for f in files:
        try:
            data = fetch(m["repo"], m["commit"], f["path"])
        except Exception as e:
            errors.append(f"cannot download {f['path']} at {m['commit'][:7]}: {e}")
            continue
        total += len(data)
        if hashlib.sha256(data).hexdigest() != f["sha256"]:
            errors.append(f"{f['path']}: SHA-256 does not match the file at {m['commit'][:7]}")
        if f["path"].endswith(".py"):
            try:
                compile(data, f["path"], "exec")
            except SyntaxError as e:
                errors.append(f"{f['path']}: Python syntax error: {e}")
    if total > MAX_TOTAL:
        errors.append("files add up to more than 5 MB")
    return m, errors


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd not in ("check", "index"):
        print(__doc__)
        return 2
    listings, failed = [], False
    for folder in sorted(p for p in EXT_DIR.iterdir() if p.is_dir()):
        m, errors = check_one(folder)
        if errors:
            failed = True
            print(f"FAIL {folder.name}")
            for e in errors:
                print(f"  - {e}")
        else:
            print(f"ok   {folder.name} {m['version']}")
            listings.append(m)
    if failed:
        return 1
    if cmd == "index":
        listings.sort(key=lambda m: m["name"].lower())
        INDEX.write_text(json.dumps({"format": 1, "extensions": listings}, indent=2) + "\n", encoding="utf-8")
        print(f"wrote index.json ({len(listings)} extensions)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
