"""Preview, install or check the AI Developer Kit without replacing files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
SOURCE = BASE / "project"
RULES = json.loads((BASE / "discovery.json").read_text(encoding="utf-8"))


def discover(root):
    """Report paths and hints only. Never run repository scripts."""
    def fail(error):
        raise error

    for folder, dirs, files in os.walk(root, onerror=fail):
        directory = Path(folder)
        dirs[:] = sorted(d for d in dirs if d not in RULES["skip"] and not (directory / d).is_symlink())
        for name in sorted(files):
            path = directory / name
            if path.is_symlink() or not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if (name.lower() in RULES["notes"] or rel.lower() == ".ai/project.md"
                    or rel.lower().endswith("docs/architecture.md")):
                print("notes", rel)
            if name in RULES["markers"]:
                print("hint", rel, RULES["markers"][name])
            if name != "package.json" or path.stat().st_size > 2_000_000:
                continue
            try:
                manifest = json.loads(path.read_text(encoding="utf-8"))
            except (ValueError, RecursionError):
                print("Cannot parse", rel)
                continue
            if not isinstance(manifest, dict):
                continue
            deps = set()
            for field in ("dependencies", "devDependencies"):
                if isinstance(manifest.get(field), dict):
                    deps.update(manifest[field])
            print("hint", rel, "Node.js", *sorted(deps.intersection(RULES["packages"])))
            scripts = manifest.get("scripts")
            if isinstance(scripts, dict):
                for key in sorted(scripts):
                    if key in ("check", "lint", "build", "typecheck") or key.split(":")[0] == "test":
                        print("script", rel, json.dumps(key))


def validate_note(root, name):
    if (not isinstance(name, str) or not name.lower().endswith(".md")
            or any(part in ("", ".", "..") for part in name.split("/"))
            or any(c in name for c in "\\:") or any(ord(c) < 32 for c in name)):
        raise ValueError("Expected a relative Markdown path using forward slashes")
    current = root
    for component in name.split("/"):
        current = current / component
        if current.is_symlink():
            raise ValueError("Linked instruction path: " + name)
    if not current.is_file():
        raise ValueError("Missing instruction file: " + name)
    print("custom notes", name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=["claude", "codex", "both"])
    parser.add_argument("repository", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--no-hooks", action="store_true")
    parser.add_argument("--instructions", action="append", default=[], metavar="PATH")
    args = parser.parse_args()
    root = args.repository.expanduser().resolve()
    if not root.is_dir() or root == SOURCE or SOURCE in root.parents:
        parser.error("Choose an existing repository outside the project template.")
    folders = {".ai", "AGENTS.md"}
    if args.tool != "codex":
        folders.update(["CLAUDE.md", ".claude"])
    if args.tool != "claude":
        folders.update([".agents", ".codex"])
    discover(root)
    planned = {}
    for path in sorted(SOURCE.rglob("*")):
        rel = path.relative_to(SOURCE)
        if rel.parts[0] not in folders or path.name == ".DS_Store":
            continue
        if path.is_symlink():
            raise ValueError("Unexpected template link " + str(rel))
        if not path.is_file():
            continue
        if args.no_hooks and rel.as_posix() in (".claude/settings.json", ".codex/hooks.json"):
            continue
        planned[rel.as_posix()] = path.read_bytes()

    registry = root / ".ai/team-sources"
    if ((root / ".ai").is_symlink() or registry.is_symlink()
            or (registry.exists() and not registry.is_dir())):
        raise ValueError("Unsafe context directory")
    for entry in registry.glob("*.json"):
        if entry.is_symlink() or not entry.is_file():
            raise ValueError("Invalid source registration")
        validate_note(root, json.loads(entry.read_text(encoding="utf-8")))
    for name in args.instructions:
        validate_note(root, name)
        key = hashlib.sha256(name.encode()).hexdigest()
        planned[f".ai/team-sources/{key}.json"] = (json.dumps(name, ensure_ascii=False) + "\n").encode()

    pending = []
    review = False
    for name, data in sorted(planned.items()):
        dest = root / name
        for parent in reversed(Path(name).parents):
            folder = root / parent
            if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
                raise ValueError("Unsafe destination " + name)
        if dest.is_symlink() or (dest.exists() and not dest.is_file()):
            raise ValueError("Unsafe destination " + name)
        if dest.exists():
            if dest.read_bytes() != data:
                if name.startswith(".ai/team-sources/"):
                    raise ValueError("Conflicting source registration " + name)
                print("preserve", name)
                if "/skills/" in name or "/agents/" in name or name == ".ai/team-context.md":
                    review = True
        else:
            print("+", name)
            pending.append((dest, data))
    if review:
        print("Review preserved skills, agents or context for compatibility with .ai/team-context.md.")
    if args.check:
        print(len(pending), "missing files")
        return int(bool(pending) or review)
    if args.apply:
        for dest, data in pending:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as stream:
                stream.write(data)
    print(len(pending), "files added" if args.apply else "new files proposed. Use --apply to install.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        sys.exit(str(error))
