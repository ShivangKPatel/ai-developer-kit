import pathlib
import subprocess
import sys
import tempfile
import unittest

KIT=pathlib.Path(__file__).resolve().parents[1]


class Install(unittest.TestCase):
    def test_guided_setup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            subprocess.run(["git", "init", "-q", tmp], check=True)
            answers = "\n".join([tmp, "3", "yes", "Demo", "Test owner", "1", "staging",
                                  "synthetic", "ap-south-1", "", "Test confirmation", "yes", ""])
            r = subprocess.run([sys.executable, str(KIT/"install.py")], input=answers,
                               capture_output=True, text=True, timeout=15)
            self.assertEqual(r.returncode, 0, r.stdout+r.stderr)
            import json
            m = json.loads((root/".ai/devops/memory/project.json").read_text())
            self.assertEqual(m["allowed_providers"], ["aws"])

    def test_modes_preview_preservation_and_conflict(self):
        for mode in ("claude","codex","both"):
            with tempfile.TemporaryDirectory() as tmp:
                root=pathlib.Path(tmp)
                subprocess.run(["git","init","-q",tmp],check=True)
                original=root/"AGENTS.md"; original.write_text("My rules")
                def run(*args,ok=True):
                    r=subprocess.run([sys.executable,str(KIT/"install.py"),tmp,"--tool",mode,*args],capture_output=True,text=True)
                    self.assertEqual(r.returncode==0,ok,r.stdout+r.stderr)
                run()
                self.assertFalse((root/".ai").exists())
                run("--apply")
                run("--check")
                self.assertEqual(original.read_text(),"My rules")
                self.assertEqual((root/".claude/skills/ops-team/SKILL.md").exists(),mode!="codex")
                self.assertEqual((root/".agents/skills/ops-team/SKILL.md").exists(),mode!="claude")
                f=root/".ai/devops/references/decision-method.md"; f.write_text("custom")
                run("--apply",ok=False); self.assertEqual(f.read_text(),"custom")
                run("--check",ok=False)
                seed=subprocess.run([sys.executable,".ai/devops/ops.py","memory-init","--project","Demo","--owner","Test owner","--provider","aws","--environment","sandbox","--scope","aws","synthetic","mock-region","--reference","Synthetic only"],cwd=root,capture_output=True,text=True)
                self.assertEqual(seed.returncode,0,seed.stdout+seed.stderr)
                r=subprocess.run([sys.executable,".ai/devops/ops.py","init","demo","Synthetic task"],cwd=root,capture_output=True,text=True)
                self.assertEqual(r.returncode,0,r.stdout+r.stderr)
                self.assertFalse(subprocess.run(["git","check-ignore","-q",".ai/runs/ops-demo/case.json"],cwd=root).returncode)

if __name__=="__main__": unittest.main()
