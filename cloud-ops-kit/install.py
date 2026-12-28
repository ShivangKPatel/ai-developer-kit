"""Install Cloud Ops templates, or upgrade unchanged stock files after review."""
import argparse
import hashlib
import runpy
import json
import os
import tempfile
from pathlib import Path
import subprocess
import sys

SOURCE = Path(__file__).resolve().parent / "project"
SHARED_CONTEXT = {".ai/team-context.md", ".ai/runs/.gitignore"}


def configure_memory(root):
    # Execute the reviewed kit's own wizard, not arbitrary target repository code.
    previous = Path.cwd()
    try:
        os.chdir(root)
        ops = runpy.run_path(str(SOURCE / ".ai/devops/ops.py"))
        ops["setup_memory"](ops["memory_path"]())
        return 0
    finally:
        os.chdir(previous)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repository", nargs="?", help="Git checkout root (omit for guided setup)")
    p.add_argument("--tool", choices=("both", "claude", "codex"), default="both")
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--apply", action="store_true")
    modes.add_argument("--check", action="store_true")
    p.add_argument("--upgrade", action="store_true", help="Upgrade only files matching the prior stock kit hashes")
    p.add_argument("--setup-ops", action="store_true", help="Configure local project memory (can combine with --apply)")
    a = p.parse_args()
    try:
        guided = a.repository is None
        if guided:
            if len(sys.argv) != 1:
                p.error("Supply the project folder or run without arguments for guided setup.")
            print("Cloud Ops Kit | Enter q to cancel")
            folder = input("Project folder (existing Git checkout): ").strip().strip("\"'")
            if not folder or folder.lower() == "q":
                return 0
            a.repository = folder
            selected = input("Assistant: 1 Claude Code, 2 Codex, 3 Both [3]: ").strip().lower()
            if selected == "q":
                return 0
            a.tool = {"1":"claude", "2":"codex", "3":"both", "":"both"}.get(selected, selected)
            if a.tool not in {"claude", "codex", "both"}:
                raise ValueError("Choose 1, 2 or 3")
            a.setup_ops = True
        if a.setup_ops and a.check:
            p.error("--setup-ops cannot be used with --check")
        root = Path(a.repository).expanduser().resolve(strict=True)
        actual = subprocess.run(["git","rev-parse","--show-toplevel"],cwd=root,capture_output=True,text=True,check=True).stdout.strip()
        if Path(actual).resolve() != root or root == SOURCE or SOURCE in root.parents or root == SOURCE.parent:
            raise ValueError("Use the root of a different Git checkout")
        allowed = {".ai"}
        if a.tool in {"both","claude"}: allowed.add(".claude")
        if a.tool in {"both","codex"}: allowed.update({".agents",".codex"})
        pending, conflicts, preserved = [], [], []
        baselines = [json.loads((SOURCE.parent/name).read_text()) for name in
                     ("upgrade-v1.json", "upgrade-v1.2.1.json")] if a.upgrade else []
        for src in sorted(SOURCE.rglob("*")):
            if src.is_symlink(): raise ValueError("Linked template: "+str(src))
            if not src.is_file(): continue
            rel = src.relative_to(SOURCE)
            if rel.parts[0] not in allowed: continue
            dst = root / rel
            for part in (dst, *dst.parents):
                if part == root: break
                if part.is_symlink(): raise ValueError("Unsafe linked destination: "+str(rel))
                if part != dst and part.exists() and not part.is_dir(): raise ValueError("Parent path is not a directory: "+str(part))
            data = src.read_bytes()
            if dst.exists():
                if not dst.is_file(): raise ValueError("Destination is not a file: "+str(rel))
                original = dst.read_bytes()
                if original == data: continue
                if rel.as_posix() in SHARED_CONTEXT:
                    preserved.append(str(rel))
                elif any(baseline.get(rel.as_posix()) == hashlib.sha256(original).hexdigest() for baseline in baselines):
                    pending.append((rel,dst,data,original))
                else:
                    conflicts.append(str(rel))
            else:
                pending.append((rel,dst,data,None))
        for rel in preserved: print("Preserve shared context (review compatibility):",rel)
        for rel in conflicts: print("Conflict (no files written):",rel)
        for rel,_,_,old in pending: print("Missing/old:" if a.check else ("Add:" if old is None else "Upgrade stock:"),rel)
        if conflicts or (a.check and pending): return 1
        if a.check:
            ignored = subprocess.run(["git","check-ignore","-q","--",".ai/runs/ops-install-check/case.json"],cwd=root)
            if ignored.returncode: raise ValueError("Ops run records are not Git-ignored; review .ai/runs/.gitignore")
            memory_ignored = subprocess.run(["git","check-ignore","-q","--",".ai/devops/memory/project.json"],cwd=root)
            if memory_ignored.returncode: raise ValueError("Project memory is not Git-ignored; check .ai/devops/memory/.gitignore")
            print("Template check passed. Review preserved context and assistant permissions separately.")
            return 0
        if guided:
            a.apply = input("Apply reviewed template changes? Type yes to install: ").strip().lower() == "yes"
            if not a.apply:
                print("Cancelled. Nothing written.")
                return 0
        if not a.apply:
            if a.setup_ops and not pending:
                return configure_memory(root)
            if a.setup_ops:
                print("Install or update templates with --apply first.")
                return 1
            print("Preview only. Use --apply to add missing files.")
            return 0
        # Preflight is complete; exclusive creation prevents replacing concurrent edits.
        for rel,dst,data,old in pending:
            dst.parent.mkdir(parents=True,exist_ok=True)
            if old is None:
                with dst.open("xb") as f: f.write(data)
            else:
                if dst.is_symlink() or dst.read_bytes() != old:
                    raise ValueError("File changed after preview: "+str(rel))
                fd,tmp=tempfile.mkstemp(dir=dst.parent,prefix=".upgrade-")
                try:
                    with os.fdopen(fd,"wb") as f: f.write(data)
                    os.chmod(tmp,dst.stat().st_mode & 0o777)
                    os.replace(tmp,dst)
                finally:
                    if os.path.exists(tmp): os.unlink(tmp)
        print("Wrote",len(pending),"files. Run --check; review Git visibility and tool trust.")
        if a.setup_ops:
            return configure_memory(root)
        return 0
    except (EOFError, KeyboardInterrupt):
        print("Input cancelled.")
        return 1
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print("BLOCKED:",e,file=sys.stderr)
        return 1


if __name__ == "__main__": sys.exit(main())
