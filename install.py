"""Preview, install or check the AI Developer Kit without replacing files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

BASE = Path(__file__).resolve().parent
SOURCE = BASE / "project"
RULES = json.loads((BASE / "discovery.json").read_text(encoding="utf-8"))


def discover(root):
    """Report paths and hints only. Never run repository scripts."""
    def fail(error):
        raise error

    candidates = {}
    for folder, dirs, files in os.walk(root, onerror=fail):
        directory = Path(folder)
        dirs[:] = sorted(d for d in dirs if d not in RULES["skip"] and not (directory / d).is_symlink())
        for name in sorted(files):
            path = directory / name
            if path.is_symlink() or not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if rel.lower().endswith(".md") and not rel.startswith((
                    ".ai/workflows/", ".ai/templates/", ".claude/skills/", ".agents/skills/", ".claude/agents/"
            )) and rel != ".ai/team-context.md":
                known = (name.lower() in RULES["notes"] or rel.lower() == ".ai/project.md"
                         or rel.lower().split("/")[-2:] == ["docs", "architecture.md"])
                if rel in ("AGENTS.md", "CLAUDE.md", ".ai/project.md") and path.read_bytes() == (SOURCE / rel).read_bytes():
                    continue
                candidates[rel] = known
                if known:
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
    return candidates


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


SELECTION = ".ai/team-selection.json"
MODES = {"all", "select", "custom"}


def ask(prompt):
    answer = input(prompt).strip()
    if answer.lower() == "q":
        raise ValueError("Cancelled. Nothing written.")
    return answer


def guided_setup():
    print("AI Developer Kit | Enter q to cancel")
    tools = {"1": "claude", "2": "codex", "3": "both"}
    while True:
        choice = ask("1. Choose 1 Claude Code, 2 Codex or 3 Both: ").lower()
        tool = tools.get(choice, choice)
        if tool in tools.values():
            break
        print("Choose 1, 2 or 3.")
    while True:
        folder = ask("2. Project folder (path to existing repository): ").strip("\"'")
        if folder and Path(folder).expanduser().is_dir():
            return [tool, folder]
        print("Enter an existing folder.")


def confirm(prompt):
    while True:
        answer = ask(prompt + " [y/N] ").lower()
        if answer in ("", "n", "no", "y", "yes"):
            return answer in ("yes", "y")
        print("Enter y or n.")


def choose(mode, candidates):
    ordered = sorted(candidates, key=lambda name: (not candidates[name], name))
    if not ordered:
        raise ValueError("No Markdown files found. Omit the selection option to install defaults.")
    if mode != "all":
        print("Select trusted instructions. * marks recognized notes.")
        for i, name in enumerate(ordered, 1):
            print(i, "*" if candidates[name] else "-", name)
        try:
            if mode == "guided":
                answer = ask("3. Type all for starred notes, numbers (1,3), or Enter for saved/default rules: ").lower()
                if not answer:
                    return None
            else:
                answer = input("Type all for starred notes, file numbers (1,3,5), or q to cancel: ").strip().lower()
        except EOFError:
            raise ValueError("No selection supplied. Use --instructions all or explicit paths.")
        if answer in ("", "q"):
            raise ValueError("Selection cancelled. Nothing written.")
        if answer != "all":
            chosen = set()
            for token in answer.split(","):
                token = token.strip()
                if not token.isascii() or not token.isdigit() or not 1 <= int(token) <= len(ordered):
                    raise ValueError("Invalid selection. Enter file numbers separated by commas.")
                chosen.add(ordered[int(token) - 1])
            return sorted(chosen)
    selected = sorted(name for name in ordered if candidates[name])
    if not selected:
        raise ValueError("No recognized notes found. Try --instructions select.")
    return selected


def selection(root, mode, candidates, checking):
    file = root / SELECTION
    if file.is_symlink() or (file.exists() and not file.is_file()):
        raise ValueError("Unsafe selection file")
    existing = None
    if file.exists():
        existing = json.loads(file.read_text(encoding="utf-8"))
        if (not isinstance(existing, dict) or set(existing) != {"format", "paths"}
                or existing["format"] != "ai-developer-kit/v1"
                or not isinstance(existing["paths"], list) or not existing["paths"]
                or not all(isinstance(name, str) for name in existing["paths"])):
            raise ValueError("Unrecognized selection file. Nothing written.")
    if not mode and not existing:
        return None
    paths = choose(mode, candidates) if mode else existing["paths"]
    if paths is None:
        if not existing:
            print("Using automatic discovery.")
            return None
        paths = existing["paths"]
    for name in paths:
        validate_note(root, name)
    result = {"format": "ai-developer-kit/v1", "paths": paths}
    if result == existing:
        return None
    if checking:
        raise ValueError("Selection differs from saved paths.")
    print("update" if existing else "+", SELECTION)
    return (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=["claude", "codex", "both"])
    parser.add_argument("repository", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--no-hooks", action="store_true")
    parser.add_argument("--instructions", action="append", default=[], metavar="PATH|all|select",
                        help="Repeat paths, use all recognized notes or select by number")
    guided = len(sys.argv) == 1
    args = parser.parse_args(guided_setup() if guided else None)
    root = args.repository.expanduser().resolve()
    if not root.is_dir() or root == SOURCE or SOURCE in root.parents:
        parser.error("Choose an existing repository outside the project template.")
    folders = {".ai", "AGENTS.md"}
    if args.tool != "codex":
        folders.update(["CLAUDE.md", ".claude"])
    if args.tool != "claude":
        folders.update([".agents", ".codex"])
    modes = [item for item in args.instructions if item in MODES]
    if len(modes) > 1:
        parser.error("Choose one selection mode")
    candidates = discover(root)
    if guided:
        if candidates:
            modes.append("guided")
        else:
            print("3. No Markdown files found. Using automatic discovery.")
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
    change = selection(root, modes[0] if modes else None, candidates, args.check)
    if guided:
        args.no_hooks = not confirm("4. Include the optional startup reminder hook?")
        if args.no_hooks:
            for key in (".claude/settings.json", ".codex/hooks.json"):
                planned.pop(key, None)
        print("Preview:", args.tool, "in", root)
    for name in args.instructions:
        if name in MODES:
            continue
        validate_note(root, name)
        key = hashlib.sha256(name.encode()).hexdigest()
        planned[f".ai/team-sources/{key}.json"] = (json.dumps(name, ensure_ascii=False) + "\n").encode()

    pending = []
    replace = set()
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
            original = dest.read_bytes()
            if original != data:
                if (name == ".ai/team-context.md" and modes
                        and hashlib.sha256(original).hexdigest() == RULES["previousContextSha256"]):
                    print("update stock context", name)
                    pending.append((dest, data))
                    replace.add(dest)
                    continue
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
    if change is not None:
        if (root / SELECTION).exists():
            replace.add(root / SELECTION)
        pending.append((root / SELECTION, change))
    if guided:
        if not pending:
            print("No changes needed.")
            return 0
        if not confirm(f"5. Apply {len(pending)} file changes to {root} for {args.tool}?"):
            print("Cancelled. Nothing written.")
            return 0
        args.apply = True
    if args.apply:
        for dest, data in pending:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest in replace:
                with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as temp:
                    temp.write(data)
                os.replace(temp.name, dest)
                continue
            with dest.open("xb") as stream:
                stream.write(data)
    print(len(pending), "files written" if args.apply else "file changes proposed. Use --apply to install.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (EOFError, KeyboardInterrupt):
        sys.exit("Input interrupted.")
    except (OSError, ValueError) as error:
        sys.exit(str(error))
