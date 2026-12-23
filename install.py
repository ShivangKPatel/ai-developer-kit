"""Copy one or both project integrations without replacing existing files."""
import argparse
from pathlib import Path
import sys

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tool", choices=["claude", "codex", "both"])
    parser.add_argument("repository", type=Path)
    parser.add_argument("--apply", action="store_true", help="Write new files after preflight")
    parser.add_argument("--no-hooks", action="store_true")
    args = parser.parse_args()
    root = args.repository.expanduser().resolve()
    source = Path(__file__).resolve().parent / "project"
    if not root.is_dir() or root == source or source in root.parents:
        parser.error("Choose an existing repository outside the project template.")
    folders = {".ai", "AGENTS.md"}
    if args.tool != "codex":
        folders.update(["CLAUDE.md", ".claude"])
    if args.tool != "claude":
        folders.update([".agents", ".codex"])
    pending = []
    issues = []
    for path in sorted(source.rglob("*")):
        rel = path.relative_to(source)
        if rel.parts[0] not in folders or path.name == ".DS_Store":
            continue
        if path.is_symlink():
            parser.error("Unexpected template link " + str(rel))
        if not path.is_file():
            continue
        if args.no_hooks and str(rel.as_posix()) in (".claude/settings.json", ".codex/hooks.json"):
            continue
        dest = root / rel
        if any((root / p).is_symlink() or ((root / p).exists() and not (root / p).is_dir()) for p in rel.parents) or dest.is_symlink():
            issues.append(str(rel))
        elif dest.exists():
            if not dest.is_file() or dest.read_bytes() != path.read_bytes():
                issues.append(str(rel))
        else:
            pending.append((dest, path.read_bytes()))
            print("+", rel)
    if issues:
        print("Nothing written. Review conflicting paths manually:", *issues, sep="\n", file=sys.stderr)
        return 1
    if args.apply:
        for dest, data in pending:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as stream:
                stream.write(data)
    print(len(pending), "files added" if args.apply else "new files proposed. Use --apply to install.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
