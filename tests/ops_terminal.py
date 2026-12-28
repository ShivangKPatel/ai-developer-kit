"""POSIX PTY smoke tests for the keyboard-driven Cloud Ops setup and standalone installer."""
import json
import os
from pathlib import Path
import pty
import select
import subprocess
import sys
import tempfile
import time

KIT = Path(__file__).resolve().parents[1]
UP, DOWN, ENTER = b"\x1b[A", b"\x1b[B", b"\r"


class Terminal:
    def __init__(self, command, cwd):
        self.master, slave = pty.openpty()
        self.process = subprocess.Popen(command, stdin=slave, stdout=slave, stderr=slave,
                                        cwd=cwd, env={**os.environ, "TERM": "xterm"})
        os.close(slave)
        self.buffer = b""

    def step(self, marker, keys=b""):
        marker = marker.encode()
        end = time.monotonic() + 10
        while marker not in self.buffer:
            if not select.select([self.master], [], [], max(end-time.monotonic(), 0))[0]:
                raise AssertionError((marker, self.buffer[-1000:]))
            try:
                chunk = os.read(self.master, 8192)
                if not chunk:
                    raise EOFError
                self.buffer += chunk
            except (OSError, EOFError):
                raise AssertionError((marker, self.buffer[-1000:]))
        self.buffer = self.buffer.split(marker, 1)[1]
        if keys:
            os.write(self.master, keys)

    def finish(self):
        assert self.process.wait(timeout=5) == 0

    def close(self):
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait()
        os.close(self.master)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def memory_setup(terminal, multi=False, cancel=False):
    terminal.step("Project name [", b"Example project" + ENTER)
    terminal.step("Confirm actual project owner", b"Test owner" + ENTER)
    terminal.step("2/5  Approved cloud providers", (DOWN+b" "+DOWN+b" " if multi else b" ") + ENTER)
    terminal.step("3/5  Approved environment scopes", ENTER)
    terminal.step("3/5  Environment", (UP if multi else DOWN) + ENTER)
    if multi:
        terminal.step("Exact approved environment name", b"custom-prod" + ENTER)
        terminal.step("3/5  Scope provider", DOWN + ENTER)
        terminal.step("Approved Azure subscription alias", b"test-subscription" + ENTER)
    else:
        terminal.step("Approved AWS account alias", b"staging-account" + ENTER)
    terminal.step("Approved region or location", b"test-region" + ENTER)
    terminal.step("3/5  Approved environment scopes", ENTER)
    terminal.step("Actual owner approval/decision reference", b"Synthetic owner approval" + ENTER)
    terminal.step("Review the profile above", ENTER)
    terminal.step("5/5  Confirm project memory", (b"" if cancel else DOWN) + ENTER)
    terminal.step("Cancelled. No project memory written." if cancel else "Project memory saved:")
    terminal.finish()


def verify(root, providers, env, provider):
    profile = json.loads((root/".ai/devops/memory/project.json").read_text())
    assert profile["allowed_providers"] == providers, profile
    assert profile["environments"][env]["allowed_scopes"][0]["provider"] == provider, profile
    assert profile["environments"][env]["allowed_scopes"][0]["region"] == "test-region", profile
    subprocess.run(["git", "check-ignore", "-q", ".ai/devops/memory/project.json"], cwd=root, check=True)


def integrated():
    for installer in ([sys.executable, str(KIT/"install.py")], ["node", str(KIT/"install.mjs")]):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", tmp], check=True)
            subprocess.run([*installer, "both", tmp, "--no-hooks", "--apply"], check=True, capture_output=True)
            with Terminal(installer, KIT) as session:
                session.step("Configure Cloud Ops project memory", UP+ENTER)
                session.step("Project folder", os.fsencode(tmp)+ENTER)
                memory_setup(session)
            verify(root, ["aws"], "staging", "aws")
            print(installer[0], "guided Cloud Ops setup keyboard navigation passed")


def standalone():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(["git", "init", "-q", tmp], check=True)
        standalone_kit = KIT/"cloud-ops-kit"
        installer = [sys.executable, str(standalone_kit/"install.py")]
        with Terminal(installer, standalone_kit) as session:
            session.step("Install or configure", ENTER)
            session.step("Coding assistant", UP+ENTER)
            session.step("Project folder", os.fsencode(tmp)+ENTER)
            session.step("Review the preview above", ENTER)
            session.step("Confirm Cloud Ops installation", DOWN+ENTER)
            session.step("Configure Cloud Ops project memory now", ENTER)
            memory_setup(session, multi=True)
        verify(root, ["gcp","azure"], "custom-prod", "azure")
        assert (root/".claude/skills/ops-team/SKILL.md").is_file()
        assert (root/".agents/skills/ops-team/SKILL.md").is_file()
        with Terminal(installer, standalone_kit) as session:
            session.step("Check installation", DOWN+DOWN+ENTER)
            session.step("Coding assistant", UP+ENTER)
            session.step("Project folder", os.fsencode(tmp)+ENTER)
            session.step("Template check passed.")
            session.finish()
        print("standalone keyboard installation, multi-provider memory and check passed")


def cancel():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(["git", "init", "-q", tmp], check=True)
        subprocess.run([sys.executable, str(KIT/"install.py"), "both", tmp, "--no-hooks", "--apply"],
                       check=True, capture_output=True)
        cmd = [sys.executable, ".ai/devops/ops.py", "setup"]
        with Terminal(cmd, root) as session:
            session.step("Project name [", ENTER)
            session.step("Confirm actual project owner", b"Test owner"+ENTER)
            session.step("2/5  Approved cloud providers", b"q")
            session.step("Cancelled. No project memory written.")
            session.finish()
        assert not (root/".ai/devops/memory/project.json").exists()
        with Terminal(cmd, root) as session:
            memory_setup(session, cancel=True)
        assert not (root/".ai/devops/memory/project.json").exists()
        print("Q cancellation and cancel-by-default review preserved missing project memory")


if __name__ == "__main__":
    integrated()
    standalone()
    cancel()
