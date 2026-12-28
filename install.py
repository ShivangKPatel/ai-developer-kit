"""Preview, install or check the AI Developer Kit without replacing files."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import sys
import subprocess
import tempfile

sys.dont_write_bytecode = True
from menu import TTY, menu
from kit_state import VERSION, STATE, USER_FILES, digest, read_state, fetch_templates, local_only

BASE = Path(__file__).resolve().parent
SOURCE = BASE / "project"
RULES = json.loads((BASE / "discovery.json").read_text(encoding="utf-8"))


def discover(root, signals):
    """Report paths and hints only. Never run repository scripts."""
    def fail(error):
        raise error

    candidates = {}
    for folder, dirs, files in os.walk(root, onerror=fail):
        directory = Path(folder)
        dirs[:] = sorted(d for d in dirs if d not in RULES["skip"] and (directory / d) != root / ".ai/runs" and not (directory / d).is_symlink())
        for name in sorted(files):
            path = directory / name
            if path.is_symlink() or not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if rel.lower().endswith(".md") and not rel.startswith((
                    ".ai/workflows/", ".ai/templates/", ".ai/devops/", ".claude/skills/", ".agents/skills/", ".claude/agents/"
            )) and rel != ".ai/team-context.md":
                known = (name.lower() in RULES["notes"] or rel.lower() == ".ai/project.md"
                         or rel.lower().split("/")[-2:] == ["docs", "architecture.md"])
                if rel in ("AGENTS.md", "CLAUDE.md", ".ai/project.md") and path.read_bytes() == (SOURCE / rel).read_bytes():
                    continue
                candidates[rel] = known
                if known:
                    print("notes", rel)
            signals.add(name)
            if name in ("requirements.txt", "pyproject.toml") and path.stat().st_size <= 2_000_000:
                signals.update(re.findall(r"[a-z][a-z0-9_-]*", path.read_text(errors="replace").lower()))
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
            signals.update(deps)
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
    print("AI Developer Kit", VERSION, "| Q to cancel")
    action, scope = 0, "team"
    if TTY:
        action = menu("Start", ["Install or configure", "Update from GitHub", "Check installation", "Show installed version", "Configure Cloud Ops project memory"])
        if not action:
            scope = ["team", "personal"][menu("Sharing", ["Team | share through Git", "Personal | exclude new files locally"])]
            tool = ["claude", "codex", "both"][menu("Coding assistant", ["Claude Code", "Codex", "Both"])]
    else:
        sharing = ask("Sharing: 1 Team, 2 Personal [1]: ").lower()
        if sharing not in ("", "1", "team", "2", "personal"):
            raise ValueError("Choose team or personal.")
        scope = "personal" if sharing in ("2", "personal") else "team"
        tools = {"1": "claude", "2": "codex", "3": "both"}
        choice = ask("Choose 1 Claude Code, 2 Codex or 3 Both: ").lower()
        tool = tools.get(choice, choice)
        if tool not in tools.values():
            raise ValueError("Choose 1, 2 or 3.")
    while True:
        folder = ask("Project folder (path to existing repository): ").strip("\"'")
        if folder and Path(folder).expanduser().is_dir():
            if action:
                return [["--update", "--check", "--version", "--setup-ops"][action - 1], folder]
            return [tool, folder, "--scope", scope]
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
    if mode == "guided" and TTY:
        options = ["Keep saved choices or automatic discovery", "Select individual files"]
        if any(candidates.values()):
            options.append("All recognized notes")
        choice = menu("Project instructions", options)
        if choice == 0:
            return None
        if choice == 1:
            selected = menu("Choose notes", [("* " if candidates[n] else "  ") + n for n in ordered], True)
            return sorted(ordered[i] for i in selected)
        mode = "all"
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


def select_packs(args, state, configure, signals):
    catalog = SOURCE / ".ai/catalog"
    packs = json.loads((catalog / "packs.json").read_text())
    skills = json.loads((catalog / "index.json").read_text())["skills"]
    recommended = sorted({"core"} | {name for name, spec in packs.items()
                          if signals.intersection(spec["files"] + spec["packages"])})
    print("Recommended packs:", ", ".join(recommended))
    saved = (state or {}).get("packs", [])
    requested = args.packs or ("saved" if saved else "all")
    if configure and TTY:
        choices = ["Recommended | " + ", ".join(recommended), "Choose packs", "All packs", "Core only"]
        if saved:
            choices.insert(0, "Keep installed packs")
        index = menu("Skill packs", choices)
        if saved:
            index -= 1
        requested = ["recommended", "custom", "all", "core", "saved"][index]
        if requested == "custom":
            names = sorted(packs)
            picks = menu("Add packs | core always included", [
                ("* " if n in recommended else "  ") + n for n in names], True)
            requested = ",".join(names[i] for i in picks)
    selected = {"core", *saved}
    if state and not saved:
        selected.add("cloud-ops")
    if requested == "all":
        selected.update(packs)
    elif requested == "recommended":
        selected.update(recommended)
    elif requested != "saved":
        selected.update(requested.split(","))
    if selected.difference(packs):
        raise ValueError("Unknown pack. Choose from " + ", ".join(packs))
    print("Selected packs:", ", ".join(sorted(selected)))
    excluded = {item["name"] for item in skills if item["pack"] not in selected}

    def include(name):
        if "cloud-ops" not in selected and (name.startswith(".ai/devops/") or "/ops-" in name):
            return False
        if "/skills/" in name:
            return name.split("/skills/")[1].split("/")[0] not in excluded
        if name.startswith(".ai/workflows/"):
            return "team-" + Path(name).stem not in excluded
        return True
    return sorted(selected), recommended, include


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="Run without arguments for guided setup. Maintenance: --update PATH [--apply], --update-local PATH [--apply], --check PATH, --version [PATH].")
    parser.add_argument("tool", nargs="?", choices=["claude", "codex", "both"])
    parser.add_argument("--packs", help="all, recommended, core or comma-separated packs")
    parser.add_argument("--scope", choices=["team", "personal"])
    parser.add_argument("--update", action="store_true", help="Fetch template updates from GitHub")
    parser.add_argument("--update-local", action="store_true", help="Update from this reviewed local kit (no network)")
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--setup-ops", action="store_true", help="Guide project-specific Cloud Ops memory setup after installation")
    parser.add_argument("repository", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--check", action="store_true")
    parser.add_argument("--no-hooks", action="store_true")
    parser.add_argument("--instructions", action="append", default=[], metavar="PATH|all|select",
                        help="Repeat paths, use all recognized notes or select by number")
    guided = len(sys.argv) == 1
    args = parser.parse_args(guided_setup() if guided else None)
    if sum([args.update, args.update_local, args.check]) > 1:
        parser.error("Choose update, update-local or check")
    root = args.repository.expanduser().resolve()
    if not root.is_dir() or root == SOURCE or SOURCE in root.parents:
        parser.error("Choose an existing repository outside the project template.")
    if args.setup_ops:
        if args.tool or args.apply or args.check or args.update or args.update_local or args.version:
            parser.error("Use --setup-ops PATH on its own, after installing the kit.")
        runner = SOURCE / ".ai/devops/ops.py"
        installed = root / ".ai/devops/ops.py"
        if any(part.is_symlink() for part in (installed, installed.parent, installed.parent.parent)) or not installed.is_file() or installed.read_bytes() != runner.read_bytes():
            parser.error("Install or update Cloud Ops to the reviewed kit version first.")
        return subprocess.call([sys.executable, str(runner), "setup"], cwd=root)
    state = read_state(root)
    if args.version:
        print("Installer:", VERSION)
        if not state:
            print("No recorded installation")
        return 0
    if (args.update or args.update_local) or not args.tool:
        if not state or not (args.update or args.update_local or args.check):
            parser.error("Install or configure the project first to record its version.")
        args.tool = state["tool"]
        args.no_hooks = not state["hooks"]
    scope = args.scope or (state["scope"] if state else "team")
    if state and scope != state["scope"]:
        parser.error("Scope differs from this installation. Use a separate checkout.")
    configure = guided and not (args.update or args.update_local or args.check)
    print("Scope:", scope, "| Tool:", args.tool)
    folders = {".ai", "AGENTS.md"}
    if args.tool != "codex":
        folders.update(["CLAUDE.md", ".claude"])
    if args.tool != "claude":
        folders.update([".agents", ".codex"])
    modes = [item for item in args.instructions if item in MODES]
    if len(modes) > 1:
        parser.error("Choose one selection mode")
    signals = set()
    candidates = discover(root, signals)
    packs, recommended, include = select_packs(args, state, configure, signals)
    if configure:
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
        if include(rel.as_posix()):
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
    if configure:
        args.no_hooks = (menu("Startup reminder", ["Skip optional hook", "Include reminder"]) == 0
                         if TTY else not confirm("Include the optional startup reminder hook?"))
        if args.no_hooks:
            for key in (".claude/settings.json", ".codex/hooks.json"):
                planned.pop(key, None)
        print("Preview:", args.tool, "in", root)
    hooks = not args.no_hooks
    version = fetch_templates(planned) if args.update else VERSION
    for name in args.instructions:
        if name in MODES:
            continue
        validate_note(root, name)
        key = hashlib.sha256(name.encode()).hexdigest()
        planned[f".ai/team-sources/{key}.json"] = (json.dumps(name, ensure_ascii=False) + "\n").encode()

    previous = state["files"] if state else {}
    hashes = dict(previous)
    owned = set(state.get("local", [])) if state else set()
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
            if args.check and name in previous:
                if previous[name] != digest(original):
                    print("Local change:", name)
                    if name not in USER_FILES:
                        review = True
                continue
            if (args.update or args.update_local) and name not in USER_FILES and previous.get(name) == digest(original) and original != data:
                print("update", name)
                pending.append((dest, data))
                replace.add(dest)
                hashes[name] = digest(data)
                continue
            if original != data:
                if args.update_local and (name.startswith(".ai/devops/") or name == ".ai/workflows/ops-team.md"
                        or "/ops-" in name):
                    raise ValueError("Customized or unrecorded Cloud Ops file; review before upgrading: " + name)
                if (name == ".ai/team-context.md" and modes
                        and hashlib.sha256(original).hexdigest() == RULES["previousContextSha256"]):
                    hashes[name] = digest(data)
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
                hashes[name] = digest(data)
        else:
            hashes[name] = digest(data)
            print("+", name)
            pending.append((dest, data))
    if review:
        print("Review preserved skills, agents or context for compatibility with .ai/team-context.md.")
    if change is not None:
        if (root / SELECTION).exists():
            replace.add(root / SELECTION)
        pending.append((root / SELECTION, change))
    if scope == "personal":
        for dest, _ in pending:
            name = dest.relative_to(root).as_posix()
            if dest.exists() and name not in owned:
                raise ValueError("Personal mode cannot change existing " + name)
            owned.add(name)
        owned.add(STATE)
        allowed = set(planned) | {STATE, SELECTION}
        allowed.update(p.relative_to(SOURCE).as_posix() for p in SOURCE.rglob("*")
                       if p.is_file() and not p.is_symlink())
        if any(n not in allowed and not re.fullmatch(r"\.ai/team-sources/[0-9a-f]{64}\.json", n)
               for n in owned):
            raise ValueError("Check the personal installation with its original tools and hooks.")
    exclusions = local_only(root, sorted(owned)) if scope == "personal" else 0
    if exclusions:
        print("Local Git exclusions to add:", exclusions)
    if args.check:
        if state and state.get("selection") and not (root / SELECTION).exists():
            print("Missing saved selection:", SELECTION)
            review = True
        for name in previous:
            if re.fullmatch(r"\.ai/team-sources/[0-9a-f]{64}\.json", name) and not (root / name).is_file():
                print("Missing registration:", name)
                review = True
        if not state:
            print("No version record. Rerun setup.")
        print(len(pending), "missing files")
        failed = bool(pending) or review or bool(exclusions) or not state
        print("Needs review" if failed else "Health check passed")
        return int(failed)
    if state and not (args.update or args.update_local) and state["version"] != VERSION:
        raise ValueError("Installer and project versions differ. Use Update or download a matching kit.")
    record = {"format": "ai-kit/1", "version": version, "scope": scope,
              "tool": args.tool, "hooks": hooks, "files": dict(sorted(hashes.items())),
              "packs": packs, "recommended": recommended,
              "local": sorted(owned), "selection": bool(change or (root / SELECTION).exists())}
    if record != state:
        if state:
            replace.add(root / STATE)
        pending.append((root / STATE, (json.dumps(record, indent=2) + "\n").encode()))
        print("record", STATE, version)
    if guided:
        if not pending and not exclusions:
            print("No changes needed.")
            return 0
        print("Preview:", root, scope, args.tool, "|", len(pending), "file changes")
        if TTY:
            ask("Review the preview above. Press Enter to continue or Q to quit: ")
            args.apply = menu("Confirm " + scope + " setup", ["Cancel without changes", "Apply reviewed changes"]) == 1
        else:
            args.apply = confirm("Apply these changes?")
        if not args.apply:
            print("Cancelled. Nothing written.")
            return 0
    if args.apply:
        if scope == "personal":
            local_only(root, sorted(owned), True)
        for dest, data in pending:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest in replace:
                with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as temp:
                    temp.write(data)
                os.replace(temp.name, dest)
                continue
            with dest.open("xb") as stream:
                stream.write(data)
    if args.apply:
        print("Review git status and commit the kit through a PR." if scope == "team"
              else "Personal files excluded locally. Do not force-add them.")
    print(len(pending), "files written" if args.apply else "file changes proposed. Use --apply to install.")
    return 0


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["--version"]:
            print(VERSION)
            sys.exit(0)
        sys.exit(main())
    except (EOFError, KeyboardInterrupt):
        sys.exit("Input interrupted.")
    except (OSError, ValueError) as error:
        sys.exit(str(error))
