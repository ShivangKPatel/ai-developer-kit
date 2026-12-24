"""Exercise upgrades against a temporary Git remote without network access."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

KIT = Path(__file__).resolve().parents[1]
TOOLS = [["node", str(KIT/"install.mjs")], [sys.executable, str(KIT/"install.py")]]


def git(root, *args):
    return subprocess.check_output(["git", "-c", "user.name=Kit Tests", "-c",
                                    "user.email=tests@example.invalid", *args], cwd=root)


def run(tool, *args, ok=True):
    result = subprocess.run([*tool, *args], capture_output=True, text=True, env=env, timeout=45)
    assert (result.returncode == 0) == ok, (result.stdout, result.stderr)
    return result.stdout


with tempfile.TemporaryDirectory() as folder:
    base = Path(folder)
    source = base / "remote"
    shutil.copytree(KIT / "project", source / "project")
    (source / "VERSION").write_text("1.2.0\n")
    change = ".ai/workflows/plan.md"
    custom = ".ai/workflows/review.md"
    for name in (change, custom, "AGENTS.md"):
        (source / "project" / name).write_text("new release\n")
    git(source, "init", "-q", "-b", "main")
    git(source, "add", "-f", ".")
    git(source, "commit", "-qm", "Fixture")
    env = dict(os.environ, GIT_ALLOW_PROTOCOL="file", GIT_CONFIG_COUNT="1",
               GIT_CONFIG_KEY_0="url." + source.as_uri() + ".insteadOf",
               GIT_CONFIG_VALUE_0="https://github.com/ShivangKPatel/ai-developer-kit.git")
    for i, tool in enumerate(TOOLS):
        other = TOOLS[1-i]
        for scope in ("team", "personal"):
            repo = base / (str(i) + scope)
            repo.mkdir()
            git(repo, "init", "-q")
            (repo / "AGENTS.md").write_text("custom rules")
            git(repo, "add", "AGENTS.md")
            git(repo, "commit", "-qm", "Start")
            run(tool, "both", repo, "--scope", scope, "--apply")
            assert (KIT / "VERSION").read_text().strip() in run(other, "--version", repo)
            run(other, "--check", repo)
            if scope == "personal":
                assert not git(repo, "status", "--porcelain")
            else:
                git(repo, "add", ".")
                git(repo, "commit", "-qm", "Install")
                clone = base / ("clone" + str(i))
                git(base, "clone", "-q", str(repo), str(clone))
                run(other, "--check", clone)
            (repo / custom).write_text("edited locally")
            run(other, "--update", repo)
            assert (repo / change).read_bytes() == (KIT / "project" / change).read_bytes()
            run(other, "--update", repo, "--apply")
            assert (repo / change).read_text() == "new release\n"
            assert (repo / custom).read_text() == "edited locally"
            assert (repo / "AGENTS.md").read_text() == "custom rules"
            assert "1.2.0" in run(tool, "--version", repo)
            assert custom in run(tool, "--check", repo, ok=False)
            if scope == "personal":
                assert not git(repo, "status", "--porcelain")
            (repo / change).unlink()
            assert change in run(other, "--check", repo, ok=False)
            print(scope, tool[0], "install, update, file preservation, version and health passed")
