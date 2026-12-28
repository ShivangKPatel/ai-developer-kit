"""Offline synthetic tests for the Cloud Ops decision-record gates."""
import copy
import datetime as dt
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import importlib.util
sys.dont_write_bytecode = True

KIT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ops", KIT/"project/.ai/devops/ops.py")
ops = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ops)
TEMPLATE = KIT/"project/.ai/devops/templates/case.json"


def fixture():
    c = json.loads(TEMPLATE.read_text())
    c.update(run_id="test", task="Synthetic request")
    scope = {"provider":"aws","account":"synthetic","region":"mock-region","environment":"sandbox"}
    c["requirements"].update(outcome="Serve mock API", owner="Test owner", environment="sandbox",
        criticality="Test workload", workload="Test HTTP", data_and_compliance="Synthetic only",
        maintenance_and_approval="Local test only", provider_interaction="Single cloud mock",
        confirmation_ref="Synthetic fixture owner", acceptance=[{"id":"AC1","criterion":"Compare feasible paths"}],
        budget={"currency":"USD","basis":"Mock monthly inclusive","monthly_max":150,"one_time_max":100},
        targets={"p95_ms":500,"peak_rps":100,"availability_pct":99.9,"rto_minutes":60,"rpo_minutes":10},
        allowed_providers=["aws"],allowed_scopes=[scope],flows=["Mock API to mock DB"],
        constraints=[{"id":"HC1","description":"Test data only"}],weights={"performance":30,"availability":40,"price":30})
    c["project_memory"] = {"format":"cloud-ops-memory/1","project_id":"a"*32,"project_name":"Synthetic project",
        "owner":"Test owner","revision":1,"allowed_providers":["aws"],"environments":{"sandbox":{
            "allowed_scopes":[copy.deepcopy(scope)],"budget":copy.deepcopy(c["requirements"]["budget"]),
            "targets":copy.deepcopy(c["requirements"]["targets"]),"weights":copy.deepcopy(c["requirements"]["weights"]),
            "constraints":copy.deepcopy(c["requirements"]["constraints"])}},
        "facts":[],"decisions":[],"confirmation_ref":"Synthetic owner confirmation",
        "confirmed_at":"2026-12-28T00:00:00+00:00"}
    c["source_discovery"] = {"confirmation_ref":"Synthetic source map approval","questions":[],
        "sources":[{"id":domain+"-source","domain":domain,"status":"verified",
                    "locator":domain+"-repo:approved-folder","revision":"Synthetic immutable version",
                    "access_ref":"Synthetic permitted evidence","evidence":"Synthetic observed source"} for domain in ops.SOURCE_REQUESTS]}
    c["runtime"].update(revision="mock revision",baseline="Synthetic baseline",load_evidence="Mock load model",
        scaling_and_state="Synthetic stateless",build_and_release="Synthetic build",limits_and_failure_modes="Mock failure",
        entrypoints=["mock:main"],execution_paths=["mock:handler"],dependencies=["mock DB"],
        network_and_data_flows=["mock API→DB"],evidence=["synthetic source"],blocking_unknowns=[])
    for i,(cost,latency,avail) in enumerate([(100,400,99.91),(120,220,99.99),(200,100,99.99)]):
        c["options"].append(dict(id=f"opt-{i}",title=f"Mock path {i}",baseline=i==0,architecture="Synthetic topology",
            tradeoffs="Synthetic tradeoffs",failure_modes="Mock failure",rollback="Mock rollback",scopes=[copy.deepcopy(scope)],
            evidence=["mock evidence"],assumptions=["synthetic numbers only"],metrics={"p95_ms":latency,"capacity_rps":300,
            "availability_pct":avail,"rto_minutes":30,"rpo_minutes":5,"performance_basis":"mock model",
            "availability_basis":"mock dependencies","recovery_basis":"mock restore"},cost={"currency":"USD","as_of":"2026-12-28",
            "source":"mock fixture","coverage":"mock full coverage","items":[{"category":"mock","basis":"mock estimate",
            "monthly_low":cost-10,"monthly_high":cost,"one_time_high":20}]},
            constraint_checks=[{"id":"HC1","result":"pass","evidence":"mock fixture"}]))
    c["selection"] = dict(option_id="opt-1",rationale="Synthetic choice",sensitivity="Mock analysis",
        rejection_reasons="Mock comparison", verification_plan="Mock check",rollback_plan="Mock rollback",
        failure_escalation="Mock owner",design_owner_decision_ref="Synthetic design decision",intent="recommendation",
        artifacts=[],actions=[])
    return c


def reviews(c):
    cd = ops.candidate_digest(c)
    c["reviews"] = [{"role":role,"candidate_digest":cd,"round":c["round"],"status":"PASS","evidence":"Synthetic review","blockers":[]} for role in ops.ROLES]
    c["reviews"][-1]["criteria_evidence"] = {"AC1":"Mock ranking output"}
    c["exchanges"] = [{"sender":sorted(pair)[0],"recipient":sorted(pair)[1],"question":"Synthetic question","reply":"Synthetic reply","resolved":True,"candidate_digest":cd,"round":c["round"]} for pair in ops.PEERS]


class Ops(unittest.TestCase):
    def test_rank(self):
        c = fixture()
        result = ops.rank_options(c)
        self.assertEqual(result[0]["id"], "opt-1")
        self.assertFalse(result[-1]["feasible"])
        self.assertIn("monthly budget exceeded", result[-1]["reasons"])
        self.assertNotIn("score", result[-1])
        ops.selection(c)
        c["selection"]["option_id"] = "opt-2"
        with self.assertRaises(ValueError):
            ops.selection(c)
        c["selection"]["option_id"] = "opt-0"
        with self.assertRaises(ValueError):
            ops.selection(c)

    def test_requirements(self):
        for field, v in [("confirmation_ref",""),("weights",{"performance":100,"availability":100,"price":0}),("allowed_scopes",[])]:
            c = fixture(); c["requirements"][field] = v
            with self.assertRaises(ValueError): ops.discovery(c)
        c = fixture(); c["runtime"]["blocking_unknowns"] = ["Unmapped DB invocation"]
        with self.assertRaises(ValueError): ops.discovery(c)
        c = fixture(); c["options"].pop()
        with self.assertRaises(ValueError): ops.rank_options(c)

    def test_multi_repository_source_gate(self):
        c = fixture()
        self.assertEqual(ops.discovery_questions(c), [])
        ops.discovery(c)
        c["source_discovery"]["sources"].append({"id":"second-service","domain":"application","status":"inaccessible",
                                                 "locator":"another-repo:service","request":"Provide read-only service source"})
        self.assertIn("SRC-second-service", [q["id"] for q in ops.discovery_questions(c)])
        with self.assertRaisesRegex(ValueError, "second-service"): ops.rank_options(c)
        c["source_discovery"]["sources"][-1].update(status="verified",revision="Observed revision",
                                               access_ref="Actual test scope",evidence="Test observed source")
        ops.discovery(c)
        c["source_discovery"]["questions"].append({"id":"Q1","recipient":"Developer","ask":"Which deploy maps the commit?",
                                                  "status":"open","resolution_ref":""})
        with self.assertRaisesRegex(ValueError, "Q1"): ops.discovery(c)
        c["source_discovery"]["questions"][0]["status"]="resolved"
        with self.assertRaisesRegex(ValueError, "Q1"): ops.discovery(c)
        c["source_discovery"]["questions"][0]["resolution_ref"]="Actual synthetic developer reply"
        ops.discovery(c)
        c["source_discovery"]["sources"] = [x for x in c["source_discovery"]["sources"] if x["domain"]!="pricing"]
        with self.assertRaisesRegex(ValueError, "pricing"): ops.discovery(c)
        c["source_discovery"]["sources"].append({"id":"price","domain":"pricing","status":"not_applicable",
                                                 "evidence":"Mock reason","access_ref":"Synthetic owner"})
        with self.assertRaisesRegex(ValueError, "cannot be not_applicable"): ops.discovery(c)
        c = fixture()
        next(x for x in c["source_discovery"]["sources"] if x["domain"]=="infrastructure").update(
            status="not_applicable",evidence="Owner confirmed greenfield",access_ref="Actual synthetic owner decision")
        ops.discovery(c)
        c["source_discovery"]["confirmation_ref"] = ""
        with self.assertRaisesRegex(ValueError, "SRC-CONFIRM"): ops.discovery(c)
        c = fixture(); reviews(c); ops.review(c)
        c["source_discovery"]["sources"][0]["revision"] = "New app revision"
        with self.assertRaisesRegex(ValueError, "stale"): ops.review(c)
        c = fixture(); del c["source_discovery"]
        self.assertTrue(ops.discovery_questions(c))
        with self.assertRaisesRegex(ValueError, "Source discovery blocked"): ops.discovery(c)

    def test_scope_and_constraints(self):
        c = fixture(); c["options"][1]["scopes"][0]["account"] = "other"
        with self.assertRaisesRegex(ValueError, "outside approved"): ops.rank_options(c)
        c = fixture(); c["options"][1]["constraint_checks"][0]["result"]="unknown"
        self.assertFalse(next(x for x in ops.rank_options(c) if x["id"]=="opt-1")["feasible"])
        c = fixture(); c["options"][1]["cost"]["items"][0]["monthly_high"]=float("inf")
        with self.assertRaises(ValueError): ops.rank_options(c)

    def test_project_memory_boundaries(self):
        c = fixture(); c["options"][1]["scopes"][0]["provider"]="gcp"
        with self.assertRaisesRegex(ValueError, "outside approved"): ops.rank_options(c)
        c["options"][1]["infeasible_reason"]="Unverified mock proposal"
        with self.assertRaisesRegex(ValueError, "outside approved"): ops.rank_options(c)
        c = fixture(); c["requirements"]["allowed_providers"]=["aws","azure"]
        c["requirements"]["allowed_scopes"].append({"provider":"azure","account":"other","region":"mock-region","environment":"sandbox"})
        with self.assertRaisesRegex(ValueError, "outside project memory"): ops.discovery(c)
        c = fixture(); c["requirements"]["budget"]["monthly_max"]=151
        with self.assertRaisesRegex(ValueError, "budget"): ops.discovery(c)
        c = fixture(); c["requirements"]["targets"]["availability_pct"]=99.8
        with self.assertRaisesRegex(ValueError, "weakens"): ops.discovery(c)
        c = fixture(); c["requirements"]["constraints"]=[]
        with self.assertRaisesRegex(ValueError, "constraint"): ops.discovery(c)
        c = fixture(); c["requirements"]["weights"]={"performance":40,"availability":30,"price":30}
        with self.assertRaisesRegex(ValueError, "weights"): ops.discovery(c)
        c = fixture(); c["project_memory"]=None
        with self.assertRaises(ValueError): ops.discovery(c)

    def test_permission_and_artifact(self):
        c=fixture(); s=c["selection"]; s["intent"]="change_proposal"
        with self.assertRaises(ValueError): ops.selection(c)
        s["artifacts"]=[{"path_or_reference":"mock","sha256":"a"*64,"check_evidence":"mock check"}]
        s["actions"]=[{"operation":"mock","provider":"aws","account":"synthetic","region":"mock-region","environment":"sandbox",
            "resource":"mock named object","identity":"mock role","conditions":"mock boundary","negative_permissions":"deny escalation",
            "expiry":"short","revoke_or_rollback":"mock rollback","approval_mode":"external_approval_required","permissions":["*"]}]
        with self.assertRaises(ValueError): ops.selection(c)
        s["actions"][0]["permissions"]=["mock scoped operation"]
        ops.selection(c)
        s["actions"][0]["environment"]="production"
        with self.assertRaises(ValueError): ops.selection(c)

    def test_review_and_approval_digest(self):
        c=fixture(); reviews(c); ops.review(c)
        a={"owner":"Test owner","reference":"Synthetic approval","expires_at":(dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=20)).isoformat(),"round":1,"decision_digest":ops.decision_digest(c)}
        c["approval"]=a; ops.approval(c)
        c["reviews"][0]["evidence"]="edited"
        with self.assertRaises(ValueError): ops.approval(c)
        c=fixture(); reviews(c); c["exchanges"].pop()
        with self.assertRaises(ValueError): ops.review(c)
        c=fixture(); reviews(c); c["reviews"][0]["status"]="NOT_APPLICABLE"; c["reviews"][0]["scope_reason"]="mock"
        with self.assertRaises(ValueError): ops.review(c)
        c=fixture(); reviews(c); c["reviews"][-1]["criteria_evidence"]={}
        with self.assertRaises(ValueError): ops.review(c)
        c=fixture(); reviews(c); c["selection"]["rationale"]="changed"
        with self.assertRaises(ValueError): ops.review(c)

    def test_cli_and_integrated_install(self):
        for installer in ([sys.executable, str(KIT/"install.py")],["node",str(KIT/"install.mjs")]):
            with tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp)
                subprocess.run(["git","init","-q",str(p)],check=True)
                subprocess.run([*installer,"both",str(p),"--apply","--no-hooks"],check=True,capture_output=True)
                self.assertTrue((p/".agents/skills/ops-team/SKILL.md").exists())
                self.assertTrue((p/".claude/agents/ops-iam.md").exists())
                self.assertTrue((p/".codex/agents/ops-verifier.toml").exists())
                def call(cmd,*args,ok=True):
                    r=subprocess.run([sys.executable,".ai/devops/ops.py",cmd,"test",*args],cwd=p,capture_output=True,text=True)
                    self.assertEqual(r.returncode==0,ok,r.stdout+r.stderr)
                    return r.stdout
                def memory(*args,ok=True):
                    r=subprocess.run([sys.executable,".ai/devops/ops.py",*args],cwd=p,capture_output=True,text=True)
                    self.assertEqual(r.returncode==0,ok,r.stdout+r.stderr)
                    return r.stdout
                file=p/".ai/runs/ops-test/case.json"
                call("init","Missing project memory",ok=False)
                memory("memory-init","--project","Synthetic project","--owner","Test owner","--provider","aws",
                       "--environment","sandbox","--scope","aws","synthetic","mock-region","--reference","Synthetic owner consent")
                previous=json.loads(memory("memory-show"))
                self.assertEqual(previous["profile"]["allowed_providers"],["aws"])
                self.assertEqual(previous["profile"]["revision"],1)
                memory("memory-init","--project","New profile","--owner","Test owner","--provider","gcp","--reference","Mock",ok=False)
                # A new run uses the saved project memory; no provider is inferred.
                call("init","Synthetic task")
                self.assertEqual(json.loads(file.read_text())["requirements"]["allowed_providers"],["aws"])
                self.assertNotIn("project.json",subprocess.check_output(["git","status","--porcelain","-uall"],cwd=p,text=True))
                call("init","No overwrite",ok=False)
                self.assertIn("BLOCKED",call("status"))
                call("check","--stage","discovery",ok=False)
                pending=json.loads(call("questions"))["pending"]
                self.assertTrue({"application","infrastructure","delivery","business","pricing"}.issubset({q["domain"] for q in pending}))
                c=fixture(); c["project_memory"]=previous["profile"]; reviews(c); file.write_text(json.dumps(c))
                self.assertIn("opt-1",call("rank"))
                packet=json.loads(call("packet","ops-iam","--phase","review"))
                self.assertIn("candidate_digest",packet)
                self.assertEqual(packet["project_memory"]["project_id"],previous["profile"]["project_id"])
                self.assertEqual(packet["source_discovery"],c["source_discovery"])
                c["requirements"]["allowed_providers"]=["aws","gcp"]; file.write_text(json.dumps(c))
                call("packet","ops-iam","--phase","discovery",ok=False)
                c["requirements"]["allowed_providers"]=["aws"]; file.write_text(json.dumps(c))
                call("check","--stage","review")
                exp=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=20)).isoformat()
                call("approve","--owner","Test owner","--reference","Synthetic fixture only","--expires-at",exp)
                call("check","--stage","approval")
                draft=p/"profile-draft.json"
                previous["profile"]["facts"].append({"topic":"synthetic","finding":"Mock fact","evidence":"Mock confirmed evidence"})
                draft.write_text(json.dumps(previous))
                # A wrong owner, stale digest or cross-project ID cannot update the profile.
                memory("memory-set",str(draft),"--owner","Other owner","--reference","Mock","--expected-digest",previous["digest"],ok=False)
                memory("memory-set",str(draft),"--owner","Test owner","--reference","Mock","--expected-digest","0"*64,ok=False)
                copy_id=previous["profile"]["project_id"]; previous["profile"]["project_id"]="b"*32; draft.write_text(json.dumps(previous))
                memory("memory-set",str(draft),"--owner","Test owner","--reference","Mock","--expected-digest",previous["digest"],ok=False)
                previous["profile"]["project_id"]=copy_id; draft.write_text(json.dumps(previous))
                memory("memory-set",str(draft),"--owner","Test owner","--reference","Synthetic updated facts approved","--expected-digest",previous["digest"])
                draft.unlink()
                self.assertEqual(json.loads(memory("memory-show"))["profile"]["revision"],2)
                call("check","--stage","approval",ok=False)
                call("rank",ok=False)
                call("revise","Synthetic project memory update")
                updated=json.loads(file.read_text())
                self.assertEqual(updated["project_memory"]["revision"],2)
                self.assertEqual(updated["requirements"]["confirmation_ref"],"")
                self.assertEqual(updated["requirements"]["allowed_providers"],["aws"])
                self.assertEqual(updated["runtime"]["revision"],"")
                self.assertIsNone(json.loads(file.read_text())["approval"])
                call("check","--stage","approval",ok=False)
                call("revise","Synthetic second update"); call("revise","No fourth round",ok=False)
                self.assertNotIn("ops-test",subprocess.check_output(["git","status","--porcelain","-uall"],cwd=p,text=True))

    def test_separate_session_mailbox(self):
        for installer in ([sys.executable, str(KIT/"install.py"), "both"],
                          [sys.executable, str(KIT/"cloud-ops-kit/install.py")]):
            with tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp)
                subprocess.run(["git", "init", "-q", tmp], check=True)
                subprocess.run([*installer, tmp, "--apply"], check=True, capture_output=True)
                def run(*args, ok=True):
                    r = subprocess.run([sys.executable, ".ai/devops/ops.py", *args], cwd=p,
                                       capture_output=True, text=True)
                    self.assertEqual(r.returncode == 0, ok, r.stdout+r.stderr)
                    return r.stdout
                run("memory-init","--project","Synthetic","--owner","Test owner","--provider","aws",
                    "--environment","sandbox","--scope","aws","synthetic","mock-region","--reference","Test")
                run("init","case","Synthetic task")
                def mail(command,*args,session,phase="discovery",round="1",candidate=None,ok=True):
                    flags = ["--session", session, "--phase", phase, "--round", round]
                    if candidate is not None:
                        flags += ["--candidate", candidate]
                    return run(command,"case",*args,*flags,ok=ok)
                for role, session in (("coordinator","master-session"), ("ops-business","business-session"),
                                      ("ops-runtime","runtime-session")):
                    mail("mail-open",role,session=session)
                mail("mail-open","ops-finops",session="business-session",ok=False)
                mail("mail-send","ops-business","ops-runtime","question",session="runtime-session",ok=False)
                msg = json.loads(mail("mail-send","ops-business","ops-runtime","Actual question",
                                      session="business-session"))
                incoming = json.loads(mail("mail-inbox","ops-runtime",session="runtime-session"))
                self.assertEqual(incoming["messages"],[msg])
                self.assertEqual(json.loads(mail("mail-inbox","ops-business",session="business-session"))["messages"],[])
                mail("mail-send","ops-runtime","ops-business","Bad reply","--kind","reply","--reply-to","wrong",
                     session="runtime-session",ok=False)
                reply = json.loads(mail("mail-send","ops-runtime","ops-business","Actual reply","--kind","reply",
                                        "--reply-to",msg["message_id"],session="runtime-session"))
                self.assertEqual(reply["reply_to"],msg["message_id"])
                self.assertEqual(len(json.loads(mail("mail-log",session="master-session"))["messages"]),2)
                self.assertNotIn("mailbox",subprocess.check_output(["git","status","--porcelain","-uall"],cwd=p,text=True))
                file=p/".ai/runs/ops-case/case.json"
                c=fixture(); c["run_id"]="case"; c["project_memory"]=json.loads(run("memory-show"))["profile"]
                file.write_text(json.dumps(c))
                candidate=run("digest","case").strip()
                mail("mail-open","ops-architect",session="architect-session",phase="review",candidate=candidate)
                mail("mail-open","ops-finops",session="finops-session",phase="review",candidate=candidate)
                mail("mail-send","ops-architect","ops-finops","Review estimate",session="architect-session",
                     phase="review",candidate=candidate)
                c["selection"]["rationale"]="Changed rationale"; file.write_text(json.dumps(c))
                mail("mail-inbox","ops-finops",session="finops-session",phase="review",candidate=candidate,ok=False)
                mail("mail-inbox","ops-finops",session="finops-session",phase="review",
                     candidate=run("digest","case").strip(),ok=False)
                run("revise","case","Actual revision")
                mail("mail-inbox","ops-runtime",session="runtime-session",ok=False)
                mail("mail-inbox","ops-runtime",session="runtime-session",round="2",ok=False)

    def test_standalone_template_parity(self):
        standalone = KIT/"cloud-ops-kit/project"
        for file in standalone.rglob("*"):
            if file.is_file():
                relative = file.relative_to(standalone)
                self.assertEqual(file.read_bytes(), (KIT/"project"/relative).read_bytes(), str(relative))
        self.assertTrue((standalone/".ai/devops/ops.py").is_file())

    def test_interactive_memory_setup(self):
        for installer in ([sys.executable, str(KIT/"install.py")], ["node", str(KIT/"install.mjs")]):
            with tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp)
                subprocess.run(["git", "init", "-q", tmp], check=True)
                def run(args, answer=""):
                    r = subprocess.run(args, cwd=p, input=answer, capture_output=True, text=True, timeout=15)
                    self.assertEqual(r.returncode, 0, r.stdout+r.stderr)
                    return r.stdout
                run([*installer, "both", tmp, "--apply", "--no-hooks"])
                setup = [*installer, "--setup-ops", tmp]
                profile = p/".ai/devops/memory/project.json"
                answer = "Demo project\nTest owner\n1\nstaging\nsynthetic\nap-south-1\n\nTest approval\n"
                run(setup, answer+"no\n")
                self.assertFalse(profile.exists())
                run(setup, "q\n")
                self.assertFalse(profile.exists())
                run(setup, answer+"yes\n")
                m = json.loads(profile.read_text())
                self.assertEqual(m["allowed_providers"], ["aws"])
                self.assertEqual(m["environments"]["staging"]["allowed_scopes"][0]["region"], "ap-south-1")
                self.assertIsNone(m["environments"]["staging"]["budget"])
                self.assertEqual(m["revision"], 1)
                before = profile.read_bytes()
                self.assertIn("Nothing changed", run(setup))
                self.assertEqual(profile.read_bytes(), before)
                subprocess.run(["git", "check-ignore", "-q", str(profile)], cwd=p, check=True)

    def test_checkout_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            parents=Path(tmp)
            profiles=[]
            for name,provider in [("project-a","aws"),("project-b","gcp")]:
                p=parents/name; p.mkdir()
                subprocess.run(["git","init","-q",str(p)],check=True)
                subprocess.run([sys.executable,str(KIT/"install.py"),"both",str(p),"--apply","--no-hooks"],check=True,capture_output=True)
                def run(*args):
                    return subprocess.check_output([sys.executable,".ai/devops/ops.py",*args],cwd=p,text=True)
                run("memory-init","--project",name,"--owner","Test owner","--provider",provider,
                    "--environment","sandbox","--scope",provider,"synthetic","mock-region","--reference","Synthetic confirmation")
                profiles.append(json.loads(run("memory-show"))["profile"])
                run("init","case","Synthetic discovery")
                snapshot=json.loads((p/".ai/runs/ops-case/case.json").read_text())
                self.assertEqual(snapshot["requirements"]["allowed_providers"],[provider])
            self.assertNotEqual(profiles[0]["project_id"],profiles[1]["project_id"])
            self.assertEqual(profiles[0]["allowed_providers"],["aws"])
            self.assertEqual(profiles[1]["allowed_providers"],["gcp"])

if __name__=="__main__":
    unittest.main()
