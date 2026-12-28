"""Cross-installer fixtures, deterministic routing, metadata and stdio checks."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "project"
TOOLS = [["node", str(ROOT / "install.mjs")], [sys.executable, str(ROOT / "install.py")]]
FINDERS = [["node", ".ai/find.mjs"], [sys.executable, ".ai/find.py"]]
def run(argv, cwd, ok=True):
    res = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=20)
    assert (res.returncode==0) == ok, (argv,res.stdout,res.stderr)
    return res.stdout

index=json.loads((PROJECT/".ai/catalog/index.json").read_text())
assert index["version"] == (ROOT/"VERSION").read_text().strip()
assert len({s["name"] for s in index["skills"]})==len(index["skills"])==32
for item in index["skills"]:
    assert item["description"] and item["version"] and item["keywords"] and item["agents"]
    assert (PROJECT/item["entrypoint"]).is_file()
    for host in [".agents",".claude"]:
        assert ("name: "+item["name"]+"\n") in (PROJECT/host/"skills"/item["name"]/"SKILL.md").read_text()
with tempfile.TemporaryDirectory() as td:
    for i, tool in enumerate(TOOLS):
        project=Path(td)/str(i)
        project.mkdir()
        (project/"package.json").write_text('{"dependencies":{"next":"15","pg":"8"},"devDependencies":{"vitest":"3"}}')
        (project/"requirements.txt").write_text("fastapi==0.1\n")
        run(tool+["both",".","--packs","bad","--apply"],project,False)
        assert not (project/".ai").exists()
        run(tool+["both",".","--packs","recommended","--apply"],project)
        state=json.loads((project/".ai/kit-install.json").read_text())
        assert state["packs"] == ["backend","core","database","frontend","performance","quality"]
        assert not (project/".ai/devops").exists()
        assert not (project/".claude/skills/team-gateway").exists()
        assert not (project/".ai/workflows/bigquery.md").exists()
        run(TOOLS[1-i]+["--check","."],project)
        for query, expected in [("React Next.js PostgreSQL query optimize performance",{"team-query","team-render","team-perf"}),
                                ("playwright browser e2e",{"team-browser"}),("bigquery slots",{"team-bigquery"}),
                                ("idempotency webhook retry",{"team-reliability"}),("rocket potatoes",set())]:
            a,b=[json.loads(run(f+[query],project)) for f in FINDERS]
            assert a==b and (expected <= {row['skill'] for row in a} if expected else not a),a
            if query.startswith("bigquery"):
                assert not a[0]["installed"]
        run(TOOLS[1-i]+["both",".","--packs","google,cloud-ops","--apply"],project)
        assert (project/".ai/devops/ops.py").exists()
        assert (project/".ai/workflows/query.md").exists()
        assert json.loads(run(FINDERS[i]+["bigquery slots"],project))[0]["installed"]
        run(FINDERS[i]+["--reference","../outside"],project,False)
        run(tool+["--check","."],project)
plugin=ROOT/"plugins/engineering-checks"
for marketplace in (ROOT/".claude-plugin/marketplace.json",ROOT/".agents/plugins/marketplace.json"):
    src=json.loads(marketplace.read_text())["plugins"][0]["source"]
    assert (ROOT/(src if isinstance(src,str) else src["path"])).resolve()==plugin
requests=[{"jsonrpc":"2.0","id":i,"method":name,"params":{"name":"engineering_check","arguments":{"skill":arg}}}
          for i,(name,arg) in enumerate([("initialize",""),("tools/list",""),("tools/call","team-query"),("tools/call","../private")])]
result=subprocess.run(["node",str(plugin/"server.mjs")],input="".join(json.dumps(r)+"\n" for r in requests),capture_output=True,text=True,check=True)
messages=list(map(json.loads,result.stdout.splitlines()))
assert len(messages[1]['result']['tools'][0]['inputSchema']['properties']['skill']['enum'])==12
assert "PostgreSQL" in messages[2]["result"]["content"][0]["text"]
assert "error" in messages[3]
print("Catalog, both installers, ranking controls, pack additions, plugin metadata and MCP passed")
