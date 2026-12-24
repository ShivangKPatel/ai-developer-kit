"""Local run ledger and A2A v1 text relay. Execute from the project root."""
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import uuid

ROOT = Path.cwd()
FLOW = json.loads(Path(__file__).with_name("flow.json").read_text())
SIDES = ("frontend", "backend")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 8000


def read(file):
    require(file.is_file() and not file.is_symlink(), "Missing or unsafe " + file.name)
    return json.loads(file.read_text(encoding="utf-8"))


def save(file, data):
    temp = file.with_name(str(uuid.uuid4()) + ".tmp")
    with temp.open("x", encoding="utf-8") as out:
        json.dump(data, out, ensure_ascii=False, indent=2)
    os.replace(temp, file)


def fingerprint():
    """Hash the working files Git can see, including non-ignored new files."""
    names = subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard", "-z"])
    digest = hashlib.sha256()
    for name in sorted(set(names.split(b"\0")) - {b""}):
        if name.startswith(b".ai/runs/"):
            continue
        file = Path(os.fsdecode(name))
        digest.update(name + b"\0")
        if file.is_symlink():
            digest.update(b"L" + os.fsencode(os.readlink(file)))
        elif file.is_file():
            digest.update(b"X" if file.stat().st_mode & 0o111 else b"F")
            with file.open("rb") as stream:
                for chunk in iter(lambda: stream.read(65536), b""):
                    digest.update(chunk)
        else:
            digest.update(b"-")
        digest.update(b"\0")
    return digest.hexdigest()


def summary(s):
    roles = FLOW[s["phase"]]
    pending = [r for r in roles if r not in s["reports"]]
    return {k: s[k] for k in ("id", "round", "phase", "brief", "plan", "reports", "revision")} | {
        "next": pending, "reason": s.get("reason"), "lastEvent": s["events"][-1], "messages": len(s["messages"])}


def update(action, args):
    lock = folder / "writing"
    lock.mkdir()
    try:
        file = folder / "state.json"
        if action == "start":
            require(not file.exists() and not (folder / "plan.json").exists(), "Run already exists")
            require(len(args) == 1 and text(args[0]), "Provide a quoted brief")
            s = dict(id=run, brief=args[0], phase="planning", round=1, plan=None,
                     reports={}, revision=None, events=[], messages=[])
            save(folder / "plan.json", dict(questions=[], criteria={"AC1": ""}, contract="",
                                           frontend="", backend=""))
        else:
            s = read(file)
        phase, reports = s["phase"], s["reports"]
        if action in ("ready", "integrate", "qa", "verify", "approve", "rework", "replan"):
            require(args and args[0] == str(s["round"]), "Supply current round after action")
            args = args[1:]
        if action == "approve":
            require(phase == "planning" and len(args) == 1 and text(args[0]), "Need planning phase and approval reference")
            plan = read(folder / "plan.json")
            require(plan.get("questions") == [] and all(text(plan.get(k)) for k in ("contract", *SIDES)),
                    "Resolve questions and specify contract and both scopes")
            criteria = plan.get("criteria")
            require(isinstance(criteria, dict) and criteria and all(
                re.fullmatch(r"AC[1-9][0-9]*", k) and text(v) for k, v in criteria.items()), "Need AC1 etc. with observable outcomes")
            s.update(plan=plan, phase="building")
        elif action in ("ready", "qa"):
            build = action == "ready"
            require(phase == ("building" if build else "qa"), "Wrong phase")
            require(len(args) == 2 and text(args[1]), "Provide role and evidence")
            role = "team-" + args[0]
            require(role in FLOW[phase] and role not in reports, "Unexpected or duplicate role")
            if not build:
                require(fingerprint() == s["revision"], "Candidate changed. Request rework.")
            reports[role] = args[1]
            if all(r in reports for r in FLOW[phase]):
                s["phase"] = "integration" if build else "verification"
        elif action == "integrate":
            require(phase == "integration" and len(args) == 1 and text(args[0]), "Need both handoffs and integration evidence")
            reports["team-master"] = args[0]
            s.update(phase="qa", revision=fingerprint())
        elif action == "verify":
            require(phase == "verification" and len(args) == 1, "Both QA reports required")
            evidence = json.loads(args[0])
            require(isinstance(evidence, dict) and evidence.keys() == s["plan"]["criteria"].keys()
                    and all(text(v) for v in evidence.values()), "Map every approved criterion to evidence")
            require(fingerprint() == s["revision"], "Candidate changed. Request rework.")
            reports["team-planner"] = evidence
            s["phase"] = "human-review"
        elif action in ("rework", "replan"):
            require(s["plan"] and len(args) == 1 and text(args[0]), "Provide a reason after plan approval")
            s.update(reason=args[0], phase="planning" if action == "replan" else "building", reports={},
                     revision=None, round=s["round"] + 1)
            if action == "replan":
                s["plan"] = None
        elif action == "delivery":
            msg = args[0]
            require(msg["contextId"] == run, "Wrong run")
            for old in s["messages"]:
                if old["messageId"] == msg["messageId"]:
                    require(old == msg, "Message ID reused")
                    return "already delivered"
            require(phase == "building" and msg["metadata"]["round"] == s["round"], "Wrong round or phase")
            require("team-" + msg["metadata"]["to"] not in reports, "Recipient signed off. Reopen work first.")
            s["messages"].append(msg)
            save(file, s)
            return "delivered"
        elif action != "start":
            raise ValueError("Unknown action")
        event = {"action": action, "round": s["round"], "args": args, "revision": s["revision"]}
        if action == "approve":
            event["plan"] = s["plan"]
        s["events"].append(event)
        save(file, s)
        return summary(s)
    finally:
        lock.rmdir()


def deliver(body):
    m = body["message"]
    meta = m["metadata"]
    require(m["role"] == "ROLE_USER" and text(m["messageId"]) and
            {meta["from"], meta["to"]} == set(SIDES) and len(m["parts"]) == 1
            and text(m["parts"][0]["text"]), "Expected one text message between builders")
    clean = dict(messageId=m["messageId"], contextId=m["contextId"], role="ROLE_USER",
                 metadata={k: meta[k] for k in ("from", "to", "round")}, parts=[{"text": m["parts"][0]["text"]}])
    result = update("delivery", [clean])
    return {"message": dict(role="ROLE_AGENT", messageId=str(uuid.uuid4()), contextId=run, parts=[{"text": result}])}


class Handler(BaseHTTPRequestHandler):
    timeout = 8
    def log_message(self, *args):
        pass

    def reply(self, status, data):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json" if self.command == "GET" else "application/a2a+json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path != "/.well-known/agent-card.json":
            return self.reply(404, {})
        self.reply(200, card(self.server.server_port))

    def do_POST(self):
        if self.path != "/message:send":
            return self.reply(404, {})
        if self.headers.get("Authorization") != "Bearer " + self.server.token:
            return self.reply(401, {"error": "Unauthorized"})
        try:
            size = int(self.headers["Content-Length"])
            require(0 < size <= 65536 and self.headers.get("A2A-Version") == "1.0", "Invalid size or version")
            self.reply(200, deliver(json.loads(self.rfile.read(size))))
        except (ValueError, KeyError, TypeError, IndexError, OSError):
            self.reply(400, {"error": "Invalid handoff, busy run or stale phase"})


def card(port):
    data = read(Path(__file__).with_name("agent-card.json"))
    data["supportedInterfaces"][0]["url"] = f"http://127.0.0.1:{port}"
    return data


def serve():
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.token = secrets.token_hex(32)
        save(folder / "relay.json", {"port": server.server_port, "token": server.token})
        print("Listening on 127.0.0.1", server.server_port, flush=True)
        try:
            server.serve_forever()
        finally:
            if read(folder / "relay.json")["token"] == server.token:
                (folder / "relay.json").unlink()


def send(s, current, sender, note):
    require(current == str(s["round"]), "Wrong round")
    require(sender in SIDES and text(note), "Use send frontend|backend 'text'")
    config = read(folder / "relay.json")
    peer = SIDES[1 - SIDES.index(sender)]
    message = dict(role="ROLE_USER", messageId=str(uuid.uuid4()), contextId=run,
                   metadata={"from": sender, "to": peer, "round": s["round"]}, parts=[{"text": note}])
    client = http.client.HTTPConnection("127.0.0.1", int(config["port"]), timeout=6)
    client.request("POST", "/message:send", json.dumps({"message": message}), {
        "A2A-Version": "1.0", "Content-Type": "application/a2a+json", "Authorization": "Bearer " + config["token"]})
    response = client.getresponse()
    require(response.status == 200, "Relay rejected delivery. Check status and retry.")
    return json.loads(response.read())


def main():
    global run, folder
    run, action, *args = sys.argv[1:]
    require(re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", run), "Invalid run ID")
    require(subprocess.check_output(["git", "rev-parse", "--show-toplevel"]).decode().strip() == str(ROOT), "Use the Git root")
    folder = ROOT / ".ai/runs" / run
    require(not any(p.is_symlink() for p in [ROOT / ".ai", folder.parent, folder]), "Unsafe run directory")
    require(subprocess.run(["git", "check-ignore", "-q", str(folder / "state.json")]).returncode == 0,
            "Run files must be ignored by Git")
    require(action != "delivery", "Use the A2A endpoint")
    if action == "start":
        require(len(args) == 1 and text(args[0]), "Provide a quoted brief")
        folder.mkdir(mode=0o700)
    if action in ("status", "serve", "send", "inbox", "packet"):
        s = read(folder / "state.json")
        if action == "serve":
            serve()
            return
        if action == "send":
            return send(s, *args)
        if action == "inbox":
            require(len(args) == 1 and args[0] in SIDES, "Specify frontend or backend")
            return [m for m in s["messages"] if m["metadata"]["to"] == args[0] and m["metadata"]["round"] == s["round"]]
        result = summary(s)
        if s["revision"] and s["revision"] != fingerprint():
            result.update(phase="stale", next=["rework"])
        if action == "packet":
            require(len(args) == 1 and args[0] in result["next"] and args[0].startswith("team-"), "Role is not pending")
            result["role"] = args[0]
            if s["phase"] == "building":
                result["reports"] = {}
            if s["phase"] == "qa":
                result["reports"] = {k:v for k,v in s["reports"].items() if not k.startswith("team-qa")}
            result.pop("lastEvent")
        return result
    return update(action, args)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), ensure_ascii=False, indent=2))
    except KeyboardInterrupt:
        pass
    except (ValueError, TypeError, OSError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
