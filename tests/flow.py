"""Exercise both installed runtimes and both directions of the A2A HTTP binding."""
import json
from pathlib import Path
import subprocess
import tempfile
import sys
import http.client
import signal
import select
import os

kit = Path(__file__).resolve().parents[1]
commands = [["node", ".ai/team.mjs"], [sys.executable, ".ai/team.py"]]


def call(*args, fail=False, tool=0):
    result = subprocess.run([*commands[tool], "ticket-1", *args], cwd=root, capture_output=True, text=True, timeout=15)
    assert (result.returncode != 0) == fail, (args, result.stdout, result.stderr)
    if not fail:
        return json.loads(result.stdout)


def messaging(host):
    proc = subprocess.Popen([*commands[host], "ticket-1", "serve"], cwd=root, stdout=subprocess.PIPE, text=True)
    try:
        assert select.select([proc.stdout], [], [], 7)[0] and proc.stdout.readline().startswith("Listening")
        data = json.loads((folder / "relay.json").read_text())

        def request(body=None, auth=True):
            client = http.client.HTTPConnection("127.0.0.1", data["port"], timeout=5)
            headers = {"A2A-Version":"1.0", "Content-Type":"application/a2a+json"}
            if auth:
                headers["Authorization"] = "Bearer " + data["token"]
            if body is None:
                client.request("GET", "/.well-known/agent-card.json")
            else:
                client.request("POST", "/message:send", json.dumps(body), headers)
            res = client.getresponse()
            return res.status, json.loads(res.read())
        assert request()[1]["supportedInterfaces"][0]["protocolBinding"] == "HTTP+JSON"
        msg = {"message":{"contextId":"ticket-1", "messageId":str(host), "role":"ROLE_USER",
                          "metadata":{"from":"backend", "to":"frontend", "round":1}, "parts":[{"text":"ok"}]}}
        assert request(msg, False)[0] == 401
        assert request(msg)[0] == 200
        assert request(msg)[1]["message"]["parts"][0]["text"] == "already delivered"
        msg["message"]["contextId"] = "wrong"
        assert request(msg)[0] == 400
        call("send", "1", "frontend", "Confirm empty list", tool=1-host)
        call("send", "1", "backend", "Return []", tool=1-host)
        assert call("inbox", "frontend", tool=host)[-1]["parts"][0]["text"] == "Return []"
        assert call("inbox", "backend", tool=1-host)[-1]["parts"][0]["text"] == "Confirm empty list"
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
            proc.wait(timeout=6)


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run([sys.executable, str(kit / "install.py"), "both", str(root), "--apply"], check=True, stdout=subprocess.PIPE)
    folder = root / ".ai/runs/ticket-1"
    call("start", "Filter orders")
    call("start", "do not replace", fail=True, tool=1)
    call("approve", "1", "owner", fail=True)
    plan = dict(questions=["what if empty?"], criteria={"AC1":"empty result","AC2":"filtered pages"},
                frontend="web/", backend="api/", contract="GET /orders")
    (folder / "plan.json").write_text(json.dumps(plan))
    call("approve", "1", "owner", fail=True, tool=1)
    plan["questions"] = []
    (folder / "plan.json").write_text(json.dumps(plan))
    call("approve", "1", "Owner confirms []", tool=1)
    assert call("packet", "team-frontend")["plan"] == plan
    for i in (0, 1):
        messaging(i)
    assert len(call("inbox", "frontend")) == 4
    call("ready", "1", "frontend", "ui check")
    call("qa", "1", "qa-ui", "too early", fail=True, tool=1)
    call("integrate", "1", "too early", fail=True)
    call("ready", "1", "backend", "api check", tool=1)
    call("integrate", "1", "contract check")
    call("qa", "1", "qa-ui", "browser check", tool=1)
    assert "team-qa-ui" not in call("packet","team-qa-api")["reports"]
    call("verify", "1", "{}", fail=True)
    (root / "file.txt").write_text("changed")
    call("qa", "1", "qa-api", "stale", fail=True)
    assert call("status", tool=1)["phase"] == "stale"
    call("rework", "1", "fix page boundary")
    assert not call("inbox", "backend")
    call("ready", "1", "backend", "late", fail=True)
    for tool, role in enumerate(["frontend","backend"]):
        call("ready","2",role,"checked",tool=tool)
    call("integrate","2","checked",tool=1)
    for tool, role in enumerate(["qa-ui","qa-api"]):
        call("qa","2",role,"observed checks",tool=tool)
    call("verify","2",'{"AC1":"browser"}',fail=True)
    assert call("verify","2",'{"AC1":"browser","AC2":"API test"}',tool=1)["phase"] == "human-review"
    assert call("status")["phase"] == "human-review"
    assert call("replan","2","new criterion")["phase"] == "planning"
    assert ".ai/runs/ticket-1" not in subprocess.check_output(["git","status","--porcelain","-uall"],cwd=root,text=True)
    print("Cross-runtime workflow, A2A, review gates and resumption passed")
