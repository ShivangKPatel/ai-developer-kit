"""POSIX terminal smoke test for keyboard navigation in both installers."""
import os
import pty
import select
import subprocess
import tempfile
import time
from pathlib import Path
import sys
import json

kit = Path(__file__).resolve().parents[1]
for command in (["node", "install.mjs"], [sys.executable, "install.py"]):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(["git", "init", "-q", tmp], check=True)
        (root / "AGENTS.md").write_text("my own notes")
        (root / "AI-NOTES.md").write_text("extra")
        master, slave = pty.openpty()
        process = subprocess.Popen(command, stdin=slave, stdout=slave, stderr=slave,
                                   env={**os.environ, "TERM": "xterm"}, cwd=kit)
        os.close(slave)
        buf = b""

        def step(marker, keys):
            global buf
            end = time.monotonic() + 6
            while marker not in buf:
                if not select.select([master], [], [], max(end-time.monotonic(), 0))[0]:
                    raise AssertionError((marker, buf[-500:]))
                try:
                    buf += os.read(master, 8192)
                except OSError:
                    raise AssertionError((marker, buf[-500:]))
            buf = buf.split(marker, 1)[1]
            os.write(master, keys)

        down = b"\x1b[B"
        try:
            step(b"Install or configure", b"\r")
            step(b"Personal |", down + b"\r")
            step(b"Claude Code", b"\x1b[A\r")
            step(b"Project folder", os.fsencode(tmp) + b"\r")
            step(b"Choose packs", b"\r")
            step(b"Select individual files", down + b"\r")
            step(b"0 selected", down + b" \r")
            step(b"Skip optional hook", b"\r")
            step(b"Review the preview", b"\r")
            step(b"Apply reviewed changes", down + b"\r")
            step(b"files written", b"")
            assert process.wait(timeout=4) == 0
            meta = json.loads((root / ".ai/kit-install.json").read_text())
            assert meta["scope"] == "personal" and meta["tool"] == "both"
            assert json.loads((root / ".ai/team-selection.json").read_text())["paths"] == ["AI-NOTES.md"]
            assert (root / "AGENTS.md").read_text() == "my own notes"
            status = subprocess.check_output(["git", "status", "--porcelain"], cwd=root).decode()
            assert sorted(status.splitlines()) == ["?? AGENTS.md", "?? AI-NOTES.md"], status
            print(command, "keyboard, selection and personal Git visibility passed")
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            os.close(master)
