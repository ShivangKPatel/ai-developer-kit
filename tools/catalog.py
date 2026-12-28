"""Regenerate the checked-in skill index, portable skill pack and optional marketplace entries."""
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
project = root / "project"
catalog = project / ".ai/catalog"
plugin = root / "plugins/engineering-checks"
version = (root/"VERSION").read_text().strip()
specialists = json.loads((root/"tools/specialists.json").read_text())
keywords = {
    "plan":"plan planning design requirements clarify architecture",
    "feature":"feature implement build add",
    "refactor":"refactor simplify cleanup restructure",
    "bugfix":"bug fix reproduce broken crash regression",
    "test":"test tests testing coverage unit integration",
    "master":"orchestrate coordinate full-stack multi-agent",
    "review":"review diff pull request pr",
    "perf":"optimize optimization optimise performance profile profiling latency slow speed",
    "ship":"ship release handoff readiness",
    "find":"find discover catalog",
}
def emit(path, data):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False)+"\n" if isinstance(data,dict) else data, encoding="utf8")

finder = dict(name="team-find", description="Find relevant installed workflows and specialist packs for a task without changing the project.", pack="core", version="1.0.0", agents=["team-master"], keywords=keywords["find"].split())
for spec in [finder,*specialists]:
    name=spec["name"]
    key=name[5:]
    data=f"""---
name: {name}
description: {spec['description']}
metadata:
  version: "{spec['version']}"
  category: {spec['pack']}
  publisher: ai-developer-kit
---

First follow .ai/team-context.md. Read .ai/workflows/{key}.md from the project root. Apply it within the requested scope. Report missing inputs and actual evidence. Never assume authorization to publish or deploy.
"""
    for folder in (".claude", ".agents"):
        emit(project/folder/"skills"/name/"SKILL.md",data)
    if spec is not finder:
        body=(project/f'.ai/workflows/{key}.md').read_text().split('\n',1)[1]
        emit(plugin/"skills"/name/"SKILL.md",data.split('First follow')[0]+"Respect the project's existing instructions. Use only authorized local evidence.\n"+body)

entries = []
for path in sorted((project/".agents/skills").glob("*/SKILL.md")):
    name=path.parent.name
    ops=name.startswith("ops-")
    key=name.split("-",1)[1]
    info=next((s.copy() for s in [finder,*specialists] if s["name"]==name),None)
    if info is None:
        desc=re.search(r"^description: (.+)$",path.read_text(),re.M)[1]
        words=keywords.get(key, key+" cloud")
        if ops:
            words={"discover":"inventory cloud discovery repositories","team":"cloud aws azure gcp infrastructure terraform",
                   "release":"cloud deployment pipeline","architecture":"cloud architecture","finops":"billing costs finops budget",
                   "iac":"terraform iac pulumi","iam":"iam identity permissions","observe":"observability alert metrics","incident":"outage incident","verify":"cloud verification"}.get(key,words)
        info=dict(name=name,description=desc,version="1.2.3" if ops else "1.3.0",pack="cloud-ops" if ops else "core",
                  keywords=words.split(),agents=["ops-team"] if ops else ["team-master"])
    info['publisher']="ai-developer-kit"
    info['entrypoint']=f".agents/skills/{name}/SKILL.md" if ops else f".ai/workflows/{key}.md"
    if ops:
        info["claudeEntrypoint"]=f".claude/skills/{name}/SKILL.md"
    assert (project/info['entrypoint']).is_file()
    entries.append(info)
emit(catalog/'index.json',dict(version=version,skills=entries))
author={"name":"ShivangKPatel"}
manifest=dict(name="engineering-checks",version=version,description="Independent engineering checks for UI, APIs, SQL, performance, QA, Google Cloud and releases.",author=author)
emit(plugin/'.claude-plugin/plugin.json',manifest)
emit(plugin/'.codex-plugin/plugin.json',dict(manifest,skills="./skills/"))
emit(root/'.claude-plugin/marketplace.json',dict(name="ai-developer-kit",owner=author,plugins=[dict(manifest,source="./plugins/engineering-checks")]))
emit(root/'.agents/plugins/marketplace.json',dict(name="ai-developer-kit",interface={"displayName":"AI Developer Kit"},plugins=[dict(name=manifest['name'],source=dict(source="local",path="./plugins/engineering-checks"),policy=dict(installation="AVAILABLE",authentication="ON_INSTALL"),category="Productivity")]))
