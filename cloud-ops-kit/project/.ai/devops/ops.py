#!/usr/bin/env python3
"""Local decision-record checker. Never calls a cloud API or executes a plan."""
import argparse
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import uuid

ROLES = (
    "ops-business", "ops-runtime", "ops-architect", "ops-network", "ops-iam",
    "ops-infrastructure", "ops-platform", "ops-release", "ops-data",
    "ops-observability", "ops-sre", "ops-finops", "ops-verifier",
)
CORE = {"ops-business", "ops-runtime", "ops-architect", "ops-iam", "ops-sre", "ops-finops", "ops-verifier"}
PEERS = (
    {"ops-architect", "ops-finops"}, {"ops-runtime", "ops-sre"}, {"ops-iam", "ops-architect"},
)
PROVIDERS = {"aws", "gcp", "azure", "onprem"}
LIMIT = 3


def require(condition, message):
    if not condition:
        raise ValueError(message)


def obj(value, label):
    require(isinstance(value, dict), label + " must be an object")
    return value


def arr(value, label, *, nonempty=False):
    require(isinstance(value, list) and (not nonempty or bool(value)), label + " must be a list" + (" (nonempty)" if nonempty else ""))
    return value


def string(value, label):
    require(isinstance(value, str) and bool(value.strip()) and value.strip().lower() not in {"unknown", "tbd", "todo", "n/a", "none", "?"}, label + " must be resolved")
    return value


def fields(value, names, label):
    value = obj(value, label)
    for name in names:
        string(value.get(name), label + "." + name)
    return value


def number(value, label, *, minimum=0, positive=False, maximum=None):
    require(type(value) in (int, float) and math.isfinite(value) and value >= minimum and (not positive or value > 0) and (maximum is None or value <= maximum), label + " must be a finite number within bounds")
    return value


def texts(value, label, *, nonempty=True):
    for item in arr(value, label, nonempty=nonempty):
        string(item, label)
    return value


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def candidate_digest(case):
    return digest({k: v for k, v in case.items() if k not in {"reviews", "exchanges", "approval", "history"}})


def decision_digest(case):
    return digest({"candidate": candidate_digest(case), "reviews": case.get("reviews"), "exchanges": case.get("exchanges")})


def unique(items, label):
    require(len(set(items)) == len(items), label + " contains duplicates")


def git(*args):
    result = subprocess.run(["git", *args], capture_output=True, text=True, timeout=10)
    require(result.returncode == 0, "Git check failed: " + " ".join(args[:2]))
    return result.stdout.strip()


def project_root():
    root = Path.cwd().resolve()
    require(Path(git("rev-parse", "--show-toplevel")).resolve() == root, "Run at the Git repository root")
    return root


def safe_path(run):
    require(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", run), "Use a short lowercase run ID")
    root = project_root()
    path = root / ".ai" / "runs" / ("ops-" + run) / "case.json"
    for parent in (path, *path.parents):
        if parent == root:
            break
        require(not parent.is_symlink(), "Refusing linked run path")
    relative = path.relative_to(root).as_posix()
    git("check-ignore", "-q", "--", relative)
    require(not git("ls-files", "--", str(path.parent.relative_to(root))), "Run directory contains tracked files; stop and remove sensitive records through your normal process")
    return path


def load(path, run):
    require(path.is_file(), "Run does not exist; use init")
    require(path.stat().st_size <= 2_000_000, "Case is too large; use sanitized references")
    case = obj(json.loads(path.read_text(encoding="utf-8")), "case")
    require(case.get("format") == "cloud-ops/1" and case.get("run_id") == run, "Unexpected case format or run ID")
    require(type(case.get("round")) is int and 1 <= case["round"] <= LIMIT, "Invalid round")
    return case


def write(path, case, *, first=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(case, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    if first:
        with path.open("x", encoding="utf-8") as f:
            os.chmod(path, 0o600)
            f.write(data)
        return
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".case-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


SCOPE_FIELDS = ("provider", "account", "region", "environment")
MEMORY_FIELDS = {"format", "project_id", "project_name", "owner", "revision", "allowed_providers",
                 "environments", "facts", "decisions", "confirmation_ref", "confirmed_at"}


def memory_path():
    root = project_root()
    path = root / ".ai" / "devops" / "memory" / "project.json"
    for part in (path, *path.parents):
        if part == root:
            break
        require(not part.is_symlink(), "Refusing linked project memory path")
    rel = path.relative_to(root).as_posix()
    git("check-ignore", "-q", "--", rel)
    require(not git("ls-files", "--", rel), "Project memory is tracked; stop and protect it")
    return path


def scope_key(scope):
    fields(scope, SCOPE_FIELDS, "scope")
    require(all("*" not in scope[k] and "?" not in scope[k] for k in SCOPE_FIELDS),
            "Wildcard scope not allowed")
    return tuple(scope[k] for k in SCOPE_FIELDS)


def validate_budget(b):
    fields(b, ("currency", "basis"), "budget")
    require(re.fullmatch(r"[A-Z]{3}", b["currency"]), "Use a 3-letter currency")
    number(b.get("monthly_max"), "monthly_max", positive=True)
    number(b.get("one_time_max"), "one_time_max")


def validate_targets(t):
    obj(t, "targets")
    for key in ("p95_ms", "peak_rps", "availability_pct"):
        number(t.get(key), key, positive=True)
    require(t["availability_pct"] < 100, "Availability target must be below 100%")
    for key in ("rto_minutes", "rpo_minutes"):
        number(t.get(key), key)


def validate_weights(w):
    obj(w, "weights")
    require(set(w) == {"performance", "availability", "price"}, "Weights must cover performance, availability and price")
    require(math.isclose(sum(number(v, "weight") for v in w.values()), 100, abs_tol=1e-7), "Weights must total 100")


def validate_memory(m):
    m = fields(m, ("format", "project_id", "project_name", "owner", "confirmation_ref", "confirmed_at"), "project memory")
    require(set(m) == MEMORY_FIELDS, "Unexpected or missing project memory fields")
    require(m["format"] == "cloud-ops-memory/1", "Unknown project memory version")
    require(re.fullmatch(r"[0-9a-f]{32}", m["project_id"]), "Invalid project ID")
    require(type(m.get("revision")) is int and m["revision"] >= 1, "Invalid memory revision")
    date = dt.datetime.fromisoformat(m["confirmed_at"].replace("Z", "+00:00"))
    require(date.tzinfo is not None and date.utcoffset() == dt.timedelta(0), "Memory needs UTC confirmation time")
    providers = texts(m.get("allowed_providers"), "project allowed_providers")
    unique(providers, "project providers")
    require(set(providers) <= PROVIDERS, "Unknown project cloud provider")
    environments = obj(m.get("environments"), "project environments")
    for env, profile in environments.items():
        string(env, "environment")
        profile = obj(profile, "environment profile")
        require(set(profile) == {"allowed_scopes", "budget", "targets", "weights", "constraints"}, "Unexpected environment profile fields")
        scopes = arr(profile.get("allowed_scopes"), env + " approved scopes", nonempty=True)
        keys = [scope_key(s) for s in scopes]
        unique(keys, "environment scopes")
        require(all(z[0] in providers and z[3] == env for z in keys), "Environment scope outside project provider/environment boundary")
        if profile["budget"] is not None:
            validate_budget(profile["budget"])
        if profile["targets"] is not None:
            validate_targets(profile["targets"])
        if profile["weights"] is not None:
            validate_weights(profile["weights"])
        cs = arr(profile["constraints"], "project constraints")
        unique([fields(c, ("id", "description"), "constraint")["id"] for c in cs], "project constraint IDs")
    for section, names in (("facts", ("topic", "finding", "evidence")), ("decisions", ("decision", "rationale", "reference"))):
        for i in arr(m.get(section), section):
            fields(i, names, section)
            require(set(i) == set(names), "Unknown " + section + " fields; keep memory sanitized")
    return m


def read_json(path):
    require(path.is_file() and not path.is_symlink(), "Expected a regular JSON file")
    require(path.stat().st_size <= 500_000, "Project memory must be a small sanitized record")
    return obj(json.loads(path.read_text(encoding="utf-8")), "JSON")


def load_memory():
    path = memory_path()
    require(path.exists(), "Project memory missing: run setup to confirm owner/providers")
    return validate_memory(read_json(path))


def profile_seed(memory, environment=None):
    r = {"owner": memory["owner"], "allowed_providers": list(memory["allowed_providers"])}
    if environment is None and len(memory["environments"]) == 1:
        environment = next(iter(memory["environments"]))
    if environment is not None:
        require(environment in memory["environments"], "Environment not registered in project memory")
        profile = memory["environments"][environment]
        r.update(environment=environment, allowed_scopes=profile["allowed_scopes"],
                 allowed_providers=sorted({s["provider"] for s in profile["allowed_scopes"]}),
                 constraints=profile["constraints"])
        for name in ("budget", "targets", "weights"):
            if profile[name] is not None:
                r[name] = profile[name]
    return r


def memory_boundary(case, requirements):
    m = validate_memory(case.get("project_memory"))
    r = requirements
    require(r["owner"] == m["owner"], "Case owner differs from project memory")
    require(set(r["allowed_providers"]) <= set(m["allowed_providers"]), "Case provider outside project memory")
    env = r["environment"]
    require(env in m["environments"], "Environment not registered: obtain owner confirmation and update project memory")
    profile = m["environments"][env]
    require({scope_key(s) for s in r["allowed_scopes"]} <= {scope_key(s) for s in profile["allowed_scopes"]},
            "Case scope outside project memory environment")
    if profile["budget"] is not None:
        b, mb = r["budget"], profile["budget"]
        require(b["currency"] == mb["currency"] and b["monthly_max"] <= mb["monthly_max"]
                and b["one_time_max"] <= mb["one_time_max"], "Case budget exceeds or conflicts with project budget")
    if profile["targets"] is not None:
        t, mt = r["targets"], profile["targets"]
        require(all(t[k] <= mt[k] for k in ("p95_ms", "rto_minutes", "rpo_minutes"))
                and all(t[k] >= mt[k] for k in ("peak_rps", "availability_pct")),
                "Case weakens project service targets")
    if profile["weights"] is not None:
        require(r["weights"] == profile["weights"], "Case weights conflict with project-approved priorities")
    actual = {c["id"]: c["description"] for c in r["constraints"]}
    require(all(actual.get(c["id"]) == c["description"] for c in profile["constraints"]),
            "Case omits or changes a project constraint")


def check_partial_scope(case):
    # Discovery may have unanswered task questions, but cannot relay an expanded scope.
    m = validate_memory(case.get("project_memory"))
    r = obj(case.get("requirements"), "requirements")
    require(r.get("owner") == m["owner"], "Case owner differs from project memory")
    providers = texts(r.get("allowed_providers"), "task providers")
    require(set(providers) <= set(m["allowed_providers"]), "Task provider outside project memory")
    scopes = arr(r.get("allowed_scopes"), "task scopes")
    env = r.get("environment")
    if env:
        require(env in m["environments"], "Unregistered task environment: update project memory with owner confirmation")
        profile = m["environments"][env]
        require({scope_key(s) for s in scopes} <= {scope_key(s) for s in profile["allowed_scopes"]},
                "Task scope outside project memory")
        require(set(providers) <= {s["provider"] for s in profile["allowed_scopes"]},
                "Task providers outside project environment")
    else:
        require(not scopes, "Select a registered task environment before supplying scopes")


def ensure_current_memory(case, active):
    require(case.get("project_memory") == active, "Project memory missing or changed: revise the run or start a new one; old reviews/approval are stale")


def setup_memory(path):
    """Collect a minimal, owner-confirmed project boundary without cloud access."""
    if path.exists():
        m = load_memory()
        print("Existing project memory:", m["project_name"], "| providers:", ", ".join(m["allowed_providers"]),
              "| revision:", m["revision"])
        print("Nothing changed. Use memory-show and memory-set for explicitly approved updates.")
        return
    ui = runpy.run_path(str(Path(__file__).with_name("ops_menu.py")))
    tty, menu = ui["TTY"], ui["menu"]
    print("Cloud Ops project setup | Q to cancel. Do not enter credentials or secrets.")
    if tty:
        print("\n1/5  Project identity")
        print("This is the checkout that owns the local Ops record. Name the project and the person who can approve its scope.")
    def ask(prompt, default=None, optional=False):
        while True:
            v = input(prompt).strip()
            if v.lower() == "q":
                raise EOFError
            if not v and default is not None:
                v = default
            if not v and optional:
                return ""
            try:
                return string(v, "Answer")
            except ValueError as e:
                print(e)

    project = ask("Project name [" + Path.cwd().name + "]: ", Path.cwd().name)
    owner = ask("Confirm actual project owner: ")
    names = ["aws", "gcp", "azure", "onprem"]
    provider_labels = ["AWS | Amazon Web Services", "GCP | Google Cloud Platform",
                       "Azure | Microsoft Azure", "On-premises | approved private infrastructure"]
    if tty:
        selected = menu("2/5  Approved cloud providers", provider_labels, multi=True,
                        description="Mark only providers explicitly approved for this project. Space marks a provider; Enter accepts selected providers. AWS-only means AWS-only designs.")
        providers = [names[i] for i in selected]
    else:
        print("Allowed providers: 1 AWS, 2 GCP, 3 Azure, 4 On-premises")
        while True:
            tokens = [x.strip().lower() for x in ask("Select provider(s), comma-separated numbers or names: ").split(",")]
            providers = [dict(zip("1234", names)).get(x, x) for x in tokens]
            if set(providers) <= PROVIDERS and len(providers) == len(set(providers)):
                break
            print("Select one or more distinct allowed providers.")
    print("Approved providers:", ", ".join(providers))
    environments = {}
    while True:
        if tty:
            if environments:
                more = menu("3/5  Approved environment scopes",
                            ["Finish scope registration", "Add another environment/account/region"],
                            description="Each scope binds a provider to one actual environment, account/project/subscription and region. Add only explicitly approved scopes.")
                if more == 0:
                    break
            elif menu("3/5  Approved environment scopes",
                      ["Register an approved scope", "Skip for now | scope must be confirmed during discovery"],
                      description="Register exact environments and cloud boundaries. If they are unknown, skip rather than inventing a scope.") == 1:
                break
            envs = ["dev", "staging", "production", "test"]
            choice = menu("3/5  Environment",
                          ["Development (dev)", "Staging (staging)", "Production (production)", "Test (test)", "Custom environment name"],
                          description="Select the exact environment name used by your project, or choose Custom to enter another value. No environment is granted access by this record.")
            env = envs[choice] if choice < len(envs) else ask("Exact approved environment name: ")
            provider = (providers[0] if len(providers) == 1 else
                        providers[menu("3/5  Scope provider", [provider_labels[names.index(p)] for p in providers],
                                       description="Choose the approved provider for this particular environment scope.")])
            account_prompt = {"aws":"AWS account alias", "gcp":"GCP project alias",
                              "azure":"Azure subscription alias", "onprem":"Approved site/account alias"}[provider]
            print("\n3/5  Scope |", env, "|", provider)
            print("Enter a stable non-secret alias and the exact authorized region/location; no access keys, tokens or wildcard values.")
            account = ask("Approved " + account_prompt + ": ")
            region = ask("Approved region or location (exact identifier): ")
        else:
            env = ask("Approved environment name (Enter to finish/skip scope): ", optional=True)
            if not env:
                break
            while True:
                provider = providers[0] if len(providers) == 1 else ask("Provider (" + ", ".join(providers) + "): ").lower()
                if provider in providers:
                    break
                print("Provider is outside the approved project boundary.")
            account = ask("Approved account/project/subscription alias (not a secret): ")
            region = ask("Approved region or location: ")
        scope = dict(provider=provider, account=account, region=region, environment=env)
        try:
            scope_key(scope)
        except ValueError as e:
            print(e)
            continue
        profile = environments.setdefault(env, {"allowed_scopes": [], "budget": None,
                                                "targets": None, "weights": None, "constraints": []})
        if scope in profile["allowed_scopes"]:
            print("Scope already registered.")
        else:
            profile["allowed_scopes"].append(scope)
            print("Registered for review:", env, "|", provider, "|", account, "|", region)
        if not tty:
            print("Add another environment or scope, or press Enter at the next environment prompt.")
    if tty:
        print("\n4/5  Owner confirmation")
        print("Enter the actual approval or decision reference for the provider and scope boundaries. Do not invent an approval.")
    reference = ask("Actual owner approval/decision reference: ")
    m = {"format": "cloud-ops-memory/1", "project_id": uuid.uuid4().hex, "project_name": project,
         "owner": owner, "revision": 1, "allowed_providers": providers, "environments": environments,
         "facts": [], "decisions": [], "confirmation_ref": reference,
         "confirmed_at": dt.datetime.now(dt.timezone.utc).isoformat()}
    validate_memory(m)
    if tty:
        # Review the whole profile on the normal terminal before the final choice.
        def safe(value):
            return "".join(c if c.isprintable() else "?" for c in str(value))
        print("\n5/5  Review Cloud Ops project memory")
        print("Project:           ", safe(project))
        print("Owner:             ", safe(owner))
        print("Allowed providers: ", ", ".join(providers))
        print("Approved scopes:")
        if not environments:
            print("  Not registered yet — scope must be confirmed in discovery.")
        for env, profile in environments.items():
            for scope in profile["allowed_scopes"]:
                print("  " + " | ".join(safe(scope[key]) for key in ("environment", "provider", "account", "region")))
        print("Owner reference:   ", safe(reference))
        print("Local memory:       .ai/devops/memory/project.json (Git-ignored)")
        print("Budget, SLOs and source locations/revisions will be requested when needed during discovery.")
        print("No cloud calls or permissions are granted. Existing memory is never overwritten.")
        ask("Review the profile above. Press Enter to continue or Q to cancel: ", optional=True)
        confirmed = menu("5/5  Confirm project memory",
                         ["Cancel without saving", "Save owner-confirmed project memory"],
                         description="Save only if the actual owner confirms the reviewed provider and environment boundaries.") == 1
    else:
        print(json.dumps(m, indent=2, ensure_ascii=False))
        print("Budget, SLOs, code execution and unresolved scopes must be confirmed in discovery before planning.")
        confirmed = input("Owner confirms this exact profile? Type yes to save: ").strip().lower() == "yes"
    if not confirmed:
        print("Cancelled. No project memory written.")
        return
    # Validate again at the point of use; exclusive creation protects existing memory.
    require(memory_path() == path, "Memory path changed")
    m["confirmed_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    write(path, m, first=True)
    print("Project memory saved:", path.relative_to(Path.cwd()), "| allowed providers:", ", ".join(providers))
    print("Local record only; no cloud access or execution is authorized.")


def memory_command(a):
    path = memory_path()
    if a.command == "setup":
        try:
            setup_memory(path)
        except (EOFError, KeyboardInterrupt):
            if path.exists():
                print("\nInput interrupted; a project memory file exists. Inspect it with memory-show before continuing.")
            else:
                print("\nCancelled. No project memory written.")
        return
    if a.command == "memory-show":
        m = load_memory()
        print(json.dumps({"digest": digest(m), "profile": m}, indent=2))
        return
    if a.command == "memory-init":
        require(not path.exists(), "Project memory already exists; use memory-show and memory-set")
        require(bool(a.environment) == bool(a.scope), "Supply both --environment and --scope, or neither")
        environments = {}
        if a.environment:
            environments[a.environment] = {
                "allowed_scopes": [dict(provider=z[0], account=z[1], region=z[2], environment=a.environment) for z in a.scope],
                "budget": None, "targets": None, "weights": None, "constraints": [],
            }
        m = {"format": "cloud-ops-memory/1", "project_id": uuid.uuid4().hex,
             "project_name": a.project, "owner": a.owner, "revision": 1,
             "allowed_providers": a.provider, "environments": environments, "facts": [], "decisions": [],
             "confirmation_ref": a.reference, "confirmed_at": dt.datetime.now(dt.timezone.utc).isoformat()}
        validate_memory(m)
        write(path, m, first=True)
    else:
        old = load_memory()
        require(a.owner == old["owner"], "Memory update owner differs from confirmed project owner")
        require(a.expected_digest == digest(old), "Memory changed since inspection; refresh and reconfirm")
        draft = read_json(Path(a.file).expanduser())
        m = draft.get("profile", draft)
        obj(m, "draft profile")
        require(all(m.get(k) == old[k] for k in ("format", "project_id", "project_name", "owner", "revision")),
                "Memory identity or revision mismatch; do not mix projects")
        m.update(revision=old["revision"] + 1, confirmation_ref=string(a.reference, "owner decision reference"),
                 confirmed_at=dt.datetime.now(dt.timezone.utc).isoformat())
        validate_memory(m)
        require(load_memory() == old, "Concurrent project memory change; refresh")
        write(path, m)
    print("Project memory saved:", path.relative_to(Path.cwd()), "revision", m["revision"], "digest", digest(m))
    print("Project memory is local evidence, not cloud authorization. Existing runs must use the current revision.")


SOURCE_REQUESTS = {
    "application": ("Developer / application owner",
        "Where are the relevant application repositories and exact folders, branches/revisions, entrypoints, workers and build/dependency files? Provide authorized read-only access or a revision-bound sanitized runtime map."),
    "infrastructure": ("Infrastructure maintainer",
        "Where are the IaC repositories, modules, deployment manifests and environment-specific configuration? Identify exact paths/revisions, approved account/region and current baseline or confirm greenfield."),
    "delivery": ("Developer / release owner",
        "Where are CI/CD and deployment pipelines, image/build definitions and artifact-to-infrastructure mappings? Give exact paths/revisions or explicitly confirm there is no existing pipeline."),
    "business": ("Project / business owner",
        "Confirm business outcome, expected workload and growth, users, critical flows, data/compliance, availability, performance, recovery targets and acceptance criteria. Identify approved requirements or owner references."),
    "pricing": ("Budget owner / FinOps",
        "Confirm budget currency, monthly and one-time limits, usage assumptions, current spend if authorized, contracts, discounts, tax basis, and approved region-specific price sources or sanitized billing estimates; do not send credentials or raw billing exports."),
}
OPTIONAL_SOURCE_DOMAINS = {"operations", "data", "network", "security"}
SOURCE_STATUSES = {"verified", "missing", "inaccessible", "not_applicable"}
N_A_DOMAINS = {"application", "infrastructure", "delivery", *OPTIONAL_SOURCE_DOMAINS}


def source_discovery_record(case):
    # Old run records intentionally fail the new discovery gate until reconfirmed.
    return obj(case.get("source_discovery", {"confirmation_ref": "", "sources": [], "questions": []}),
               "source_discovery")


def source_questions(case):
    """Return structured requests for missing evidence. Never follows a source locator."""
    record = source_discovery_record(case)
    sources = arr(record.get("sources"), "source inventory")
    questions = arr(record.get("questions"), "developer questions")
    covered = set()
    pending = []
    ids = []
    for src in sources:
        fields(src, ("id", "domain", "status"), "source")
        ident, domain, status = src["id"], src["domain"], src["status"]
        ids.append(ident)
        require(domain in set(SOURCE_REQUESTS) | OPTIONAL_SOURCE_DOMAINS, "Unknown source domain: " + domain)
        require(status in SOURCE_STATUSES, "Invalid source status: " + status)
        covered.add(domain)
        if status in {"missing", "inaccessible"}:
            pending.append({"id": "SRC-" + ident, "domain": domain,
                "recipient": SOURCE_REQUESTS.get(domain, ("Relevant technical owner", ""))[0],
                "ask": src.get("request") or ("Provide the exact approved locator, revision and scoped read-only access or sanitized evidence for " + ident),
                "status": status})
        elif status == "verified":
            for key in ("locator", "revision", "access_ref", "evidence"):
                if not resolved(src.get(key)):
                    pending.append({"id": "SRC-" + ident + "-" + key,
                        "domain": domain, "recipient": SOURCE_REQUESTS.get(domain, ("Relevant technical owner", ""))[0],
                        "ask": "Supply confirmed " + key + " for " + ident + "; do not assume an unverified source is accessible.",
                        "status": "missing"})
        else:
            require(domain in N_A_DOMAINS, "Business requirements and pricing evidence cannot be not_applicable")
            if not resolved(src.get("evidence")) or not resolved(src.get("access_ref")):
                pending.append({"id": "SRC-" + ident, "domain": domain, "recipient": "Project owner",
                    "ask": "Confirm why " + ident + " genuinely does not exist or is inapplicable, with an actual approval reference.",
                    "status": "missing"})
    unique(ids, "source IDs")
    for domain, (recipient, ask) in SOURCE_REQUESTS.items():
        if domain not in covered:
            pending.append({"id": "SRC-" + domain, "domain": domain, "recipient": recipient,
                            "ask": ask, "status": "missing"})
    qids = []
    for q in questions:
        fields(q, ("id", "ask", "recipient", "status"), "developer question")
        qids.append(q["id"])
        require(q["status"] in {"open", "resolved"}, "Invalid developer question status")
        if q["status"] == "open" or not resolved(q.get("resolution_ref")):
            pending.append({"id": q["id"], "domain": "clarification", "recipient": q["recipient"],
                "ask": q["ask"], "status": "open"})
    unique(qids, "developer question IDs")
    if not resolved(record.get("confirmation_ref")):
        pending.append({"id": "SRC-CONFIRM", "domain": "source_map", "recipient": "Developer / relevant source owner",
                        "ask": "Confirm the complete scoped source inventory and cross-repository relationships with an actual decision reference.",
                        "status": "missing"})
    return pending


def resolved(value):
    try:
        string(value, "value")
        return True
    except ValueError:
        return False


def discovery_questions(case):
    pending = source_questions(case)
    r = obj(case.get("requirements"), "requirements")
    budget = r.get("budget")
    targets = r.get("targets")
    for key, recipient, ask, test in (
        ("BUDGET", "Budget owner / FinOps", "Confirm currency, monthly cap, one-time cap and cost basis.", lambda: validate_budget(budget)),
        ("TARGETS", "Business / service owner", "Confirm p95 latency, peak throughput, availability, RTO and RPO targets.", lambda: validate_targets(targets)),
        ("WEIGHTS", "Project owner", "Agree performance, availability and price weights totaling 100.", lambda: validate_weights(r.get("weights"))),
    ):
        try:
            test()
        except (ValueError, KeyError, TypeError):
            pending.append({"id": key, "domain": "requirements", "recipient": recipient, "ask": ask, "status": "missing"})
    for key in ("outcome", "environment", "criticality", "workload", "data_and_compliance", "maintenance_and_approval", "provider_interaction", "confirmation_ref"):
        if not resolved(r.get(key)):
            pending.append({"id": "REQ-" + key, "domain": "requirements", "recipient": "Project / business owner",
                "ask": "Confirm " + key.replace("_", " ") + " using actual evidence and owner input.", "status": "missing"})
    if not r.get("allowed_scopes"):
        pending.append({"id": "REQ-scope", "domain": "requirements", "recipient": "Project / cloud owner",
                        "ask": "Confirm approved environment, provider, account and region in project memory; never widen scope implicitly.",
                        "status": "missing"})
    if not r.get("acceptance"):
        pending.append({"id": "REQ-acceptance", "domain": "requirements", "recipient": "Project / business owner",
                        "ask": "Confirm measurable acceptance criteria.", "status": "missing"})
    if not r.get("flows"):
        pending.append({"id": "REQ-flows", "domain": "requirements", "recipient": "Developer / cloud owner",
                        "ask": "Confirm runtime dependencies, provider interactions and data flows.", "status": "missing"})
    x = obj(case.get("runtime"), "runtime")
    missing = [k for k in ("revision", "baseline", "load_evidence", "scaling_and_state", "build_and_release", "limits_and_failure_modes",
                            "entrypoints", "execution_paths", "dependencies", "network_and_data_flows", "evidence") if not x.get(k)]
    if missing or x.get("blocking_unknowns"):
        pending.append({"id": "RUNTIME", "domain": "runtime", "recipient": "Developer / runtime owner",
                        "ask": "Supply verified runtime evidence for: " + ", ".join(missing + list(x.get("blocking_unknowns", []))),
                        "status": "missing"})
    return pending


def discovery(case):
    pending = source_questions(case)
    require(not pending, "Source discovery blocked; ask the developer/owners using questions <run-id>: " +
            ", ".join(q["id"] for q in pending))
    r = fields(case.get("requirements"), ("outcome", "owner", "environment", "criticality", "workload", "data_and_compliance", "maintenance_and_approval", "provider_interaction", "confirmation_ref"), "requirements")
    texts(r.get("non_goals"), "non_goals", nonempty=False)
    ac = arr(r.get("acceptance"), "acceptance", nonempty=True)
    ids = [fields(a, ("id", "criterion"), "acceptance")["id"] for a in ac]
    unique(ids, "acceptance IDs")
    validate_budget(r.get("budget"))
    validate_targets(r.get("targets"))
    providers = texts(r.get("allowed_providers"), "allowed_providers")
    unique(providers, "providers")
    require(set(providers) <= PROVIDERS, "Unknown provider")
    scopes = arr(r.get("allowed_scopes"), "allowed_scopes", nonempty=True)
    seen = set()
    for s in scopes:
        fields(s, ("provider", "account", "region", "environment"), "scope")
        require(s["provider"] in providers, "Scope provider not allowed")
        require(all("*" not in s[k] and "?" not in s[k] for k in ("account", "region", "environment")), "Wildcard scope not allowed")
        require(s["environment"] == r["environment"], "Scope environment differs")
        key = tuple(s[k] for k in ("provider", "account", "region", "environment"))
        require(key not in seen, "Duplicate scope")
        seen.add(key)
    require({s["provider"] for s in scopes} == set(providers), "Every allowed provider needs a confirmed scope")
    texts(r.get("flows"), "provider/data flows")
    constraints = arr(r.get("constraints"), "constraints")
    unique([fields(c, ("id", "description"), "constraint")["id"] for c in constraints], "constraint IDs")
    validate_weights(r.get("weights"))
    memory_boundary(case, r)
    x = fields(case.get("runtime"), ("revision", "baseline", "load_evidence", "scaling_and_state", "build_and_release", "limits_and_failure_modes"), "runtime")
    for key in ("entrypoints", "execution_paths", "dependencies", "network_and_data_flows", "evidence"):
        texts(x.get(key), "runtime." + key)
    require(x.get("blocking_unknowns") == [], "Resolve runtime blocking unknowns")
    texts(x.get("assumptions"), "runtime assumptions", nonempty=False)
    return r


def clip(x):
    return max(0, min(1, x))


def rank_options(case):
    r = discovery(case)
    b, t, w = r["budget"], r["targets"], r["weights"]
    expected = {c["id"] for c in r["constraints"]}
    options = arr(case.get("options"), "options", nonempty=True)
    require(len(options) >= 3, "Compare at least three materially different paths")
    unique([fields(o, ("id", "title", "architecture", "tradeoffs", "failure_modes", "rollback"), "option")["id"] for o in options], "option IDs")
    require(any(o.get("baseline") is True for o in options) or bool(string(case.get("baseline_exception"), "baseline exception")), "Include baseline or explain why impossible")
    results = []
    for o in options:
        oid = o["id"]
        sources = texts(o.get("evidence"), oid + " evidence")
        texts(o.get("assumptions"), oid + " assumptions", nonempty=False)
        scopes = arr(o.get("scopes"), oid + " scopes", nonempty=True)
        require({scope_key(s) for s in scopes} <= {scope_key(a) for a in r["allowed_scopes"]},
                oid + ": option outside approved project/task cloud scope; remove and recompute alternatives")
        if o.get("infeasible_reason"):
            reason = string(o["infeasible_reason"], oid + " infeasibility")
            results.append({"id": oid, "feasible": False, "reasons": [reason], "evidence": sources})
            continue
        reasons = []
        metrics = fields(o.get("metrics"), ("performance_basis", "availability_basis", "recovery_basis"), oid + " metrics")
        p = number(metrics.get("p95_ms"), oid + " p95", positive=True)
        capacity = number(metrics.get("capacity_rps"), oid + " capacity", positive=True)
        availability = number(metrics.get("availability_pct"), oid + " availability", maximum=100)
        rto = number(metrics.get("rto_minutes"), oid + " RTO")
        rpo = number(metrics.get("rpo_minutes"), oid + " RPO")
        for fail, message in ((p > t["p95_ms"], "latency"), (capacity < t["peak_rps"], "capacity"), (availability < t["availability_pct"], "availability"), (rto > t["rto_minutes"], "RTO"), (rpo > t["rpo_minutes"], "RPO")):
            if fail:
                reasons.append(message + " target missed")
        cost = fields(o.get("cost"), ("currency", "as_of", "source", "coverage"), oid + " cost")
        require(cost["currency"] == b["currency"], oid + " currency mismatch")
        dt.date.fromisoformat(cost["as_of"])
        low = high = one = 0
        items = arr(cost.get("items"), oid + " cost items", nonempty=True)
        for item in items:
            fields(item, ("category", "basis"), oid + " cost item")
            lo = number(item.get("monthly_low"), "monthly_low")
            hi = number(item.get("monthly_high"), "monthly_high", minimum=lo)
            low += lo
            high += hi
            one += number(item.get("one_time_high"), "one_time_high")
        if high > b["monthly_max"]:
            reasons.append("monthly budget exceeded")
        if one > b["one_time_max"]:
            reasons.append("one-time budget exceeded")
        checks = arr(o.get("constraint_checks"), oid + " constraint checks")
        cids = [fields(c, ("id", "evidence"), "constraint check")["id"] for c in checks]
        unique(cids, "constraint check IDs")
        require(set(cids) == expected, oid + " must cover every custom constraint")
        for c in checks:
            require(c["result"] in {"pass", "fail", "unknown"}, "Invalid constraint result")
            if c["result"] != "pass":
                reasons.append(c["id"] + " " + c["result"])
        row = {"id": oid, "feasible": not reasons, "reasons": reasons, "monthly_low": low, "monthly_high": high, "one_time_high": one, "p95_ms": p, "capacity_rps": capacity, "availability_pct": availability, "rto_minutes": rto, "rpo_minutes": rpo}
        if not reasons:
            scores = {
                "performance": (clip(1 - p / t["p95_ms"]) + clip(1 - t["peak_rps"] / capacity)) / 2,
                "availability": clip(1 - (100 - availability) / (100 - t["availability_pct"])),
                "price": clip(1 - high / b["monthly_max"]),
            }
            row["headroom"] = scores
            row["score"] = sum(scores[k] * w[k] for k in w)
        results.append(row)
    feasible = [x for x in results if x["feasible"]]
    for x in feasible:
        x["dominated"] = any(all(y["headroom"][k] >= x["headroom"][k] for k in w) and any(y["headroom"][k] > x["headroom"][k] for k in w) for y in feasible if y is not x)
    return sorted(results, key=lambda x: (not x["feasible"], -x.get("score", 0), x["id"]))


def selection(case):
    ranked = rank_options(case)
    feasible = [o for o in ranked if o["feasible"]]
    require(bool(feasible), "No feasible option: revisit constraints with owner")
    s = fields(case.get("selection"), ("option_id", "rationale", "sensitivity", "rejection_reasons", "verification_plan", "rollback_plan", "failure_escalation", "design_owner_decision_ref"), "selection")
    require(s["option_id"] in {o["id"] for o in feasible}, "Selected option is not feasible")
    if s["option_id"] != feasible[0]["id"]:
        string(s.get("override_reason"), "non-top-ranked decision reason")
    require(s.get("intent") in {"recommendation", "change_proposal"}, "Invalid selection intent")
    artifacts = arr(s.get("artifacts"), "artifacts")
    actions = arr(s.get("actions"), "proposed actions")
    if s["intent"] == "change_proposal":
        require(bool(artifacts) and bool(actions), "Change proposal requires artifact and scoped action evidence")
    for a in artifacts:
        fields(a, ("path_or_reference", "sha256", "check_evidence"), "artifact")
        require(re.fullmatch(r"[0-9a-f]{64}", a["sha256"]), "Invalid artifact SHA-256")
    option = next(o for o in case["options"] if o["id"] == s["option_id"])
    for a in actions:
        fields(a, ("operation", "provider", "account", "region", "environment", "resource", "identity", "conditions", "negative_permissions", "expiry", "revoke_or_rollback", "approval_mode"), "action")
        permissions = texts(a.get("permissions"), "minimum permissions")
        require(all("*" not in p and "?" not in p for p in permissions) and a["resource"].strip() != "*", "Wildcard permission or unbounded resource")
        require(any(all(a[k] == z[k] for k in ("provider", "account", "region", "environment")) for z in option["scopes"]), "Action outside selected option scope")
        require(a["approval_mode"] in {"read_only", "external_approval_required", "denied"}, "No automatic mutation approval")
    return ranked


def review(case):
    selection(case)
    cd = candidate_digest(case)
    seen = set()
    for r in arr(case.get("reviews"), "reviews"):
        fields(r, ("role", "status", "candidate_digest", "evidence"), "review")
        role = r["role"]
        require(role in ROLES and role not in seen, "Unexpected or duplicate review role")
        seen.add(role)
        require(r.get("round") == case["round"] and r["candidate_digest"] == cd, role + " stale review")
        require(r["status"] == "PASS" or (r["status"] == "NOT_APPLICABLE" and role not in CORE), role + " blocked or required review missing")
        if r["status"] == "NOT_APPLICABLE":
            string(r.get("scope_reason"), role + " non-applicable justification")
        require(r.get("blockers") == [], role + " has blockers")
        if role == "ops-verifier":
            evidence = obj(r.get("criteria_evidence"), "verifier criteria evidence")
            require(set(evidence) == {a["id"] for a in case["requirements"]["acceptance"]}, "Verifier must cover every acceptance criterion")
            for v in evidence.values():
                string(v, "criterion evidence")
    require(seen == set(ROLES), "Missing role dispositions: " + ", ".join(sorted(set(ROLES) - seen)))
    peer_pairs = []
    for e in arr(case.get("exchanges"), "peer exchanges"):
        fields(e, ("sender", "recipient", "question", "reply", "candidate_digest"), "exchange")
        require(e["sender"] in ROLES and e["recipient"] in ROLES and e["sender"] != e["recipient"], "Invalid peer exchange")
        require(e.get("round") == case["round"] and e["candidate_digest"] == cd, "Stale peer exchange")
        require(e.get("resolved") is True, "Unresolved peer challenge")
        peer_pairs.append({e["sender"], e["recipient"]})
    require(all(p in peer_pairs for p in PEERS), "Missing required cross-discipline exchanges")
    return cd


def expiry(value):
    string(value, "expiry")
    # Accept a UTC-only ISO timestamp on Python 3.9+.
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(parsed.tzinfo is not None and parsed.utcoffset() == dt.timedelta(0), "Use a UTC ISO-8601 expiry")
    require(parsed > dt.datetime.now(dt.timezone.utc), "Approval has expired")
    return parsed


def approval(case):
    review(case)
    a = fields(case.get("approval"), ("owner", "reference", "expires_at", "decision_digest"), "approval")
    require(a["decision_digest"] == decision_digest(case) and a.get("round") == case["round"], "Approval stale")
    require(a["owner"] == case["requirements"]["owner"], "Approver must match confirmed owner")
    expiry(a["expires_at"])


MAIL_ROLES = ("coordinator", *ROLES)
MAIL_PHASES = ("discovery", "comparison", "review")


def mailbox_path(path, case, args):
    """Bind local session records to the current run, memory revision and phase."""
    require(args.round == case["round"], "Stale mailbox round")
    check_partial_scope(case)
    if args.phase != "discovery":
        discovery(case)
    candidate = None
    if args.phase == "review":
        selection(case)
        candidate = candidate_digest(case)
        require(args.candidate == candidate, "Stale or missing mailbox candidate digest")
    else:
        require(args.candidate is None, "Candidate digest is only used during review")
    context = dict(run_id=case["run_id"], round=case["round"], phase=args.phase,
                   memory_digest=digest(case["project_memory"]), candidate_digest=candidate)
    folder = path.parent / "mailbox" / digest(context)
    return folder, context


def mail_path(folder, *parts):
    path = folder.joinpath(*parts)
    root = project_root()
    for p in (path, *path.parents):
        if p == root:
            break
        require(not p.is_symlink(), "Refusing linked mailbox path")
    git("check-ignore", "-q", "--", path.relative_to(root).as_posix())
    return path


def mail_records(folder, directory):
    base = mail_path(folder, directory)
    if not base.exists():
        return []
    require(base.is_dir(), "Mailbox path is not a directory")
    files = sorted(base.glob("*.json"))
    require(len(files) <= 500, "Mailbox record limit reached; revise the run or use an approved native conversation")
    return [read_json(mail_path(folder, directory, f.name)) for f in files]


def mailbox(case, path, a):
    folder, context = mailbox_path(path, case, a)
    sessions = mail_records(folder, "sessions")
    require(all(s.get("context") == context and s.get("role") in MAIL_ROLES for s in sessions),
            "Invalid mailbox session records")
    unique([s["role"] for s in sessions], "mailbox roles")
    unique([s["session"] for s in sessions], "mailbox session identifiers")
    registered = {s["role"]: s["session"] for s in sessions}
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", a.session),
            "Use a sanitized external session identifier, not a credential")
    if a.command == "mail-open":
        require(a.role not in registered, "Role already registered for this mailbox context")
        require(a.session not in registered.values(), "Assign each role a different real session")
        target = mail_path(folder, "sessions", a.role + ".json")
        write(target, dict(context=context, role=a.role, session=a.session), first=True)
        print("Registered session:", a.role, a.session)
        return
    role = a.sender if a.command == "mail-send" else a.role if a.command == "mail-inbox" else "coordinator"
    require(registered.get(role) == a.session, "Unknown or stale role/session; ask the coordinator to register it")
    messages = mail_records(folder, "messages")
    require(all(m.get("context") == context and m.get("sender") in registered and
                m.get("recipient") in registered and m.get("sender_session") == registered[m["sender"]] and
                m.get("recipient_session") == registered[m["recipient"]] for m in messages),
            "Invalid mailbox message context/session")
    if a.command == "mail-send":
        require(a.recipient in registered and a.recipient != role, "Recipient must be a different registered session")
        text = string(a.message, "message")
        require(len(text) <= 8000, "Use short sanitized messages (8000 characters max)")
        require(len(messages) < 500, "Mailbox record limit reached")
        if a.kind == "reply":
            matches = [m for m in messages if m["message_id"] == a.reply_to and m["kind"] == "question"
                       and m["sender"] == a.recipient and m["recipient"] == role]
            require(len(matches) == 1, "Reply must reference an actual question addressed to this session")
        else:
            require(a.reply_to is None, "Only replies can reference a question")
        msg = dict(context=context, message_id=uuid.uuid4().hex, sender=role, recipient=a.recipient,
                   sender_session=a.session, recipient_session=registered[a.recipient], kind=a.kind,
                   reply_to=a.reply_to, text=text, created_at=dt.datetime.now(dt.timezone.utc).isoformat())
        # Independent message files avoid shared read-modify-write and become visible atomically.
        write(mail_path(folder, "messages", msg["message_id"] + ".json"), msg)
        print(json.dumps(msg, indent=2))
        return
    if a.command == "mail-inbox":
        messages = [m for m in messages if m["recipient"] == role]
    print(json.dumps({"context": context, "role": role,
                      "messages": sorted(messages, key=lambda m: (m["created_at"], m["message_id"]))}, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("setup", help="Interactive project memory setup (no cloud access)")
    mi = sub.add_parser("memory-init", help="Initialize owner-confirmed checkout-specific cloud memory")
    for name in ("project", "owner", "reference"):
        mi.add_argument("--" + name, required=True)
    mi.add_argument("--provider", action="append", choices=sorted(PROVIDERS), required=True)
    mi.add_argument("--environment")
    mi.add_argument("--scope", nargs=3, action="append", metavar=("PROVIDER", "ACCOUNT_ALIAS", "REGION"))
    sub.add_parser("memory-show", help="Show the current project profile and digest")
    ms = sub.add_parser("memory-set", help="Store an explicitly owner-confirmed updated profile")
    ms.add_argument("file")
    for name in ("owner", "reference", "expected-digest"):
        ms.add_argument("--" + name, required=True)
    for cmd in ("init", "status", "questions", "rank", "digest", "check", "approve", "revise", "packet"):
        p = sub.add_parser(cmd)
        p.add_argument("run_id")
        if cmd == "init":
            p.add_argument("task")
            p.add_argument("--environment")
        if cmd == "check":
            p.add_argument("--stage", choices=("discovery", "selection", "review", "approval"), required=True)
        if cmd == "revise":
            p.add_argument("reason")
        if cmd == "packet":
            p.add_argument("role", choices=ROLES)
            p.add_argument("--phase", choices=("discovery", "comparison", "review"), required=True)
        if cmd == "approve":
            for opt in ("owner", "reference", "expires-at"):
                p.add_argument("--" + opt, required=True)
    for cmd in ("mail-open", "mail-send", "mail-inbox", "mail-log"):
        p = sub.add_parser(cmd, help="Scoped local cross-session mailbox")
        p.add_argument("run_id")
        p.add_argument("--phase", required=True, choices=MAIL_PHASES)
        p.add_argument("--round", required=True, type=int)
        p.add_argument("--candidate", help="Exact candidate digest (required during review)")
        p.add_argument("--session", required=True, help="Registered actual session identifier")
        if cmd in ("mail-open", "mail-inbox"):
            p.add_argument("role", choices=MAIL_ROLES)
        if cmd == "mail-send":
            p.add_argument("sender", choices=MAIL_ROLES)
            p.add_argument("recipient", choices=MAIL_ROLES)
            p.add_argument("message")
            p.add_argument("--kind", choices=("question", "reply", "evidence"), default="question")
            p.add_argument("--reply-to", help="Message ID of question being answered")
    a = parser.parse_args()
    try:
        if a.command in {"setup", "memory-init", "memory-show", "memory-set"}:
            memory_command(a)
            return 0
        active = load_memory()
        path = safe_path(a.run_id)
        if a.command == "init":
            template = Path(__file__).with_name("templates") / "case.json"
            case = json.loads(template.read_text(encoding="utf-8"))
            case.update(run_id=a.run_id, task=string(a.task, "task"), project_memory=active)
            case["requirements"].update(profile_seed(active, a.environment))
            write(path, case, first=True)
            print(path.relative_to(Path.cwd()))
            return 0
        case = load(path, a.run_id)
        if a.command != "revise":
            ensure_current_memory(case, active)
        if a.command.startswith("mail-"):
            mailbox(case, path, a)
        elif a.command == "questions":
            print(json.dumps({"run_id": a.run_id, "round": case["round"], "pending": discovery_questions(case)}, indent=2))
        elif a.command == "digest":
            print(candidate_digest(case))
        elif a.command == "rank":
            print(json.dumps(rank_options(case), indent=2))
        elif a.command == "check":
            {"discovery": discovery, "selection": selection, "review": review, "approval": approval}[a.stage](case)
            print(a.stage + " record checks passed; not cloud authorization or verified truth")
        elif a.command == "status":
            print("Run", case["run_id"], "round", case["round"], "candidate", candidate_digest(case))
            for stage, fn in (("discovery", discovery), ("selection", selection), ("review", review), ("approval", approval)):
                try:
                    fn(case)
                    print(stage + ": record checks passed")
                except (ValueError, KeyError, TypeError) as e:
                    print(stage + ": BLOCKED - " + str(e))
                    break
        elif a.command == "packet":
            check_partial_scope(case)
            if a.phase != "discovery":
                discovery(case)
            if a.phase == "review":
                selection(case)
            data = {k: case[k] for k in ("run_id", "round", "task", "requirements", "runtime", "project_memory")}
            data["source_discovery"] = source_discovery_record(case)
            if a.phase in ("comparison", "review"):
                data["options"] = case["options"]
            if a.phase == "review":
                data.update(selection=case["selection"], candidate_digest=candidate_digest(case))
            print(json.dumps({"role": a.role, "phase": a.phase, **data}, indent=2))
        elif a.command == "revise":
            require(case["round"] < LIMIT, "Round limit reached; stop and escalate to owner")
            case["history"].append({"round": case["round"], "candidate_digest": candidate_digest(case), "reason": string(a.reason, "reason")})
            case["round"] += 1
            if case.get("project_memory") != active:
                old_env = case["requirements"].get("environment")
                template = Path(__file__).with_name("templates") / "case.json"
                fresh = json.loads(template.read_text(encoding="utf-8"))
                case["requirements"] = fresh["requirements"]
                case["runtime"] = fresh["runtime"]
                case["source_discovery"] = fresh["source_discovery"]
                case["requirements"].update(profile_seed(active, old_env if old_env in active["environments"] else None))
            case["project_memory"] = active
            case["requirements"]["confirmation_ref"] = ""
            case["source_discovery"] = source_discovery_record(case)
            case["source_discovery"]["confirmation_ref"] = ""
            case.update(options=[], selection={}, reviews=[], exchanges=[], approval=None, baseline_exception="")
            write(path, case)
            print("New round", case["round"], "- reconfirm requirements, compare and obtain fresh reviews")
        elif a.command == "approve":
            review(case)
            require(a.owner == case["requirements"]["owner"], "Approver differs from confirmed owner")
            e = expiry(a.expires_at)
            require(e <= dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=24), "Record approval expiry must be within 24 hours")
            case["approval"] = {"owner": string(a.owner, "owner"), "reference": string(a.reference, "decision ref"), "expires_at": a.expires_at, "round": case["round"], "decision_digest": decision_digest(case)}
            write(path, case)
            print("Owner decision recorded. This is not authorization to execute cloud operations.")
        return 0
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as e:
        print("BLOCKED:", str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
