"""Versioned installation records, Git-local exclusions and template updates."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

VERSION = Path(__file__).with_name("VERSION").read_text().strip()
STATE = ".ai/kit-install.json"
REMOTE = "https://github.com/ShivangKPatel/ai-developer-kit.git"
USER_FILES = {"AGENTS.md", "CLAUDE.md", ".ai/project.md", ".claude/settings.json", ".codex/hooks.json"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(folder, *args, data=None):
    result = subprocess.run(["git", *args], cwd=folder, input=data, capture_output=True,
                            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, timeout=90)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace") or "Git operation failed")
    return result.stdout


def read_state(root):
    file = root / STATE
    if (root / ".ai").is_symlink() or file.is_symlink():
        raise ValueError("Unsafe installation record")
    if not file.exists():
        return None
    state = json.loads(file.read_text(encoding="utf-8"))
    if (not isinstance(state, dict) or state.get("format") != "ai-kit/1"
            or state.get("scope") not in ("team", "personal")
            or state.get("tool") not in ("claude", "codex", "both")
            or not isinstance(state.get("hooks"), bool)
            or not isinstance(state.get("files"), dict)
            or not re.fullmatch(r"\d+\.\d+\.\d+", str(state.get("version")))):
        raise ValueError("Unrecognized installation record. Nothing written.")
    print("Installed:", state["version"], state["scope"], state["tool"])
    return state


def fetch_templates(planned):
    """Only read blobs for recognized templates. Never run downloaded scripts."""
    with tempfile.TemporaryDirectory() as tmp:
        git(tmp, "clone", "--no-checkout", "--depth=1", "--branch=main", REMOTE, "kit")
        folder = Path(tmp) / "kit"
        version = git(folder, "show", "HEAD:VERSION").decode().strip()
        if not re.fullmatch(r"\d+\.\d+\.\d+", version):
            raise ValueError("Invalid remote version")
        print("Fetched", version, git(folder, "rev-parse", "HEAD").decode().strip())
        for name in planned:
            planned[name] = git(folder, "show", "HEAD:project/" + name)
        return version


def local_only(root, names, apply=False):
    if not (root / ".git").is_dir() or (root / ".git").is_symlink():
        raise ValueError("Personal mode needs a Git checkout root with a .git directory. Run git init in a new folder first.")
    info = root / ".git/info"
    exclude = info / "exclude"
    if info.is_symlink() or exclude.is_symlink() or (exclude.exists() and not exclude.is_file()):
        raise ValueError("Unsafe Git exclusion file")
    tracked = git(root, "ls-files", "-z", "--", *names)
    if tracked:
        raise ValueError("Personal files are already tracked by Git. Use a separate checkout.")
    old = exclude.read_bytes() if exclude.exists() else b""
    lines = old.splitlines()
    missing = [("/" + name).encode() for name in names if ("/" + name).encode() not in lines]
    if missing and apply:
        info.mkdir(exist_ok=True)
        with exclude.open("ab") as f:
            f.write(b"\n# AI Developer Kit - local only\n" + b"\n".join(missing) + b"\n")
    if not missing or apply:
        paths = b"".join(n.encode() + b"\0" for n in names)
        ignored = git(root, "check-ignore", "--stdin", "-z", data=paths)
        if set(ignored.split(b"\0")) != set(paths.split(b"\0")):
            raise ValueError("Git ignore rules expose personal files. Check .gitignore.")
    return len(missing)
