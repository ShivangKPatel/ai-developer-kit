"""Run with python3 tests/installers.py from a checkout with Node available."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

KIT = Path(__file__).resolve().parents[1]
TOOLS = [["node", str(KIT / "install.mjs")], [sys.executable, str(KIT / "install.py")]]


def snapshot(root):
    return {f.relative_to(root).as_posix(): f.read_bytes()
            for f in root.rglob("*") if f.is_file() and not f.is_symlink()}


class Installers(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def command(self, tool, repo, *flags, mode="both", ok=True, answer=""):
        result = subprocess.run([*tool, mode, str(repo), *flags], capture_output=True, text=True, input=answer + "\n", timeout=10)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result.stdout

    def test_guided_install(self):
        for tool in TOOLS:
            for choice, mode in [("1", "claude"), ("2", "codex"), ("3", "both")]:
                repo = self.base / (mode + " " + tool[-1].split(".")[-1])
                repo.mkdir()
                answers = ["1", choice, str(repo)]
                if choice != "1":
                    (repo / "AI-NOTES.md").write_text("existing")
                    (repo / "manual.md").write_text("other")
                    answers.append("all" if choice == "2" else "1,2")
                hooks = choice == "3"
                answers.append("y" if hooks else "")
                before = snapshot(repo)
                for final in ("n", "", "y"):
                    result = subprocess.run(tool, input="\n".join(answers + [final, ""]),
                                            capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn("Preview:", result.stdout)
                    if final != "y":
                        self.assertEqual(snapshot(repo), before)
                self.command(tool, repo, *([] if hooks else ["--no-hooks"]), "--check", mode=mode)
                files = snapshot(repo)
                self.assertEqual("CLAUDE.md" in files, mode != "codex")
                self.assertEqual(".codex/hooks.json" in files, hooks)
                if choice != "1":
                    expected = ["AI-NOTES.md"] + (["manual.md"] if choice == "3" else [])
                    self.assertEqual(json.loads(files[".ai/team-selection.json"])["paths"], expected)
                    answers[3] = ""
                    result = subprocess.run(tool, input="\n".join(answers + [""]), capture_output=True,
                                            text=True, timeout=10)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(snapshot(repo), files)

    def test_selection(self):
        for i, tool in enumerate(TOOLS):
            repo = self.base / str(i)
            notes = ["AGENTS.md", "apps/store/AI-NOTES.md", "docs/team rules.md"]
            for name in notes + ["vendor/sample/CLAUDE.md"]:
                f = repo / name
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("existing")
            before = snapshot(repo)
            pick = ("--instructions", "select")
            for bad in ("0", "q", "", "99", "1,abc"):
                self.command(tool, repo, *pick, "--apply", answer=bad, ok=False)
            self.command(tool, repo, *pick, answer="all")
            self.assertEqual(before, snapshot(repo))
            menu = self.command(tool, repo, *pick, "--apply", answer="3, 2,2")
            self.assertIn("3 - docs/team rules.md", menu)
            self.assertNotIn("vendor/sample", menu)
            file = repo / ".ai/team-selection.json"
            self.assertEqual(json.loads(file.read_text())["paths"], notes[1:])
            self.command(TOOLS[1-i], repo, "--check")
            self.command(tool, repo, "--instructions", "all", "--apply")
            self.assertEqual(json.loads(file.read_text())["paths"], notes[:2])
            installed = snapshot(repo)
            self.command(TOOLS[1-i], repo, *pick, "--apply", answer="all")
            self.command(TOOLS[1-i], repo, "--instructions", "all", "--check")
            self.assertEqual(installed, snapshot(repo))
            for name, data in before.items():
                self.assertEqual(installed[name], data)
            (repo / notes[1]).unlink()
            self.command(tool, repo, "--check", ok=False)
            file.write_text('{"unrelated":true}')
            self.command(tool, repo, "--instructions", "all", "--apply", ok=False)
            self.assertEqual(file.read_text(), '{"unrelated":true}')

    def test_new_installs(self):
        for mode in ("claude", "codex", "both"):
            for flags in ([], ["--no-hooks"]):
                results = []
                for i, tool in enumerate(TOOLS):
                    repo = self.base / f"{mode} {i} {len(flags)}"
                    repo.mkdir()
                    self.command(tool, repo, *flags, mode=mode)
                    self.assertEqual(list(repo.iterdir()), [])
                    self.command(tool, repo, *flags, "--apply", mode=mode)
                    self.command(TOOLS[1-i], repo, *flags, "--check", mode=mode)
                    files = snapshot(repo)
                    results.append(files)
                    self.assertEqual("CLAUDE.md" in files, mode != "codex")
                    self.assertEqual(".codex/hooks.json" in files, not flags and mode != "claude")
                    self.assertEqual(".claude/settings.json" in files, not flags and mode != "codex")
                    wrappers = [v for k, v in files.items() if "/agents/" in k or k.endswith("SKILL.md")]
                    self.assertEqual(len(wrappers), 106 if mode == "both" else 53)
                    for body in wrappers:
                        self.assertIn(b".ai/team-context.md", body)
                self.assertEqual(*results)

    def test_existing_project(self):
        results = []
        for i, tool in enumerate(TOOLS):
            repo = self.base / str(i)
            for name in ["CLAUDE.md", "AGENTS.md", ".ai/project.md", ".claude/CLAUDE.md",
                         ".claude/settings.json", ".codex/hooks.json", "apps/ui/AI-NOTES.md",
                         "apps/ui/AGENTS.override.md", "docs/team rules.md", "manual.md",
                         "node_modules/demo/AGENTS.md"]:
                f = repo / name
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(b'{"leave":"untouched"}\r\n')
            (repo / "apps/ui/package.json").write_text(json.dumps({
                "devDependencies": {"vitest": "1"}, "scripts": {"test:ui": "never-execute"}}))
            before = snapshot(repo)
            flags = ["--instructions", "docs/team rules.md", "--instructions", "manual.md"]
            log = self.command(tool, repo, *flags, "--apply")
            for signal in ("apps/ui/AI-NOTES.md", "AGENTS.override.md", "vitest", "test:ui"):
                self.assertIn(signal, log)
            for private in ("untouched", "never-execute", "node_modules"):
                self.assertNotIn(private, log)
            installed = snapshot(repo)
            for key, data in before.items():
                self.assertEqual(installed[key], data)
            self.assertEqual({json.loads(v) for k, v in installed.items() if "team-sources/" in k},
                             {"manual.md", "docs/team rules.md"})
            self.command(TOOLS[1-i], repo, "--check")
            self.command(tool, repo, *flags, "--apply")
            self.assertEqual(snapshot(repo), installed)
            results.append(installed)
            (repo / "manual.md").unlink()
            self.command(tool, repo, "--check", ok=False)
        self.assertEqual(*results)

    def test_unsafe_and_customized_paths(self):
        for i, tool in enumerate(TOOLS):
            repo = self.base / str(i)
            repo.mkdir()
            for name in ("../outside.md", "missing.md", "/absolute.md", "file.txt"):
                self.command(tool, repo, "--instructions", name, "--apply", ok=False)
            self.command(tool, repo, "--check", ok=False)
            self.assertEqual(list(repo.iterdir()), [])
            if sys.platform != "win32":
                (repo / ".ai").symlink_to(self.base)
                self.command(tool, repo, "--apply", ok=False)
                (repo / ".ai").unlink()
                self.assertEqual(list(repo.iterdir()), [])
            skill = repo / ".agents/skills/team-plan/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("custom skill")
            self.command(tool, repo, "--apply")
            self.assertEqual(skill.read_text(), "custom skill")
            self.command(tool, repo, "--check", ok=False)


if __name__ == "__main__":
    unittest.main()
