"""Offline skill lookup. Network access only on explicit --reference requests."""
import hashlib
import json
from pathlib import Path
import re
import sys
import urllib.request

base = Path(__file__).resolve().parent
def load(name):
    return json.loads((base/name).read_text(encoding="utf-8"))


def reference(key):
    item = next((x for x in load("catalog/sources.json") if x["id"] == key), None)
    if not item or item["repository"] not in ("google/skills", "cursor/plugins", "garrytan/gstack") or not re.fullmatch("[a-f0-9]{40}", item["revision"]) or not re.fullmatch("[A-Za-z0-9_/-]+/SKILL.md", item["path"]):
        raise ValueError("Unknown or invalid source")
    url = "https://raw.githubusercontent.com/{repository}/{revision}/{path}".format(**item)
    with urllib.request.urlopen(url, timeout=20) as response:
        data = response.read(2000001)
    if len(data)>2000000 or hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()!=item["blob"]:
        raise ValueError("Source did not match the pinned Git blob")
    return {"source":url, "untrustedReference":data.decode()}


def find(task):
    state=load("kit-install.json") if (base/"kit-install.json").exists() else {}
    tokens=set(re.findall(r"[a-z0-9]+(?:[+-][a-z0-9]+)*",task.lower().replace("next.js","nextjs")))
    matches=[]
    for item in load("catalog/index.json")["skills"]:
        hits=sorted(tokens.intersection(item["keywords"]))
        if not hits:
            continue
        path=item.get("claudeEntrypoint",item["entrypoint"]) if state.get("tool")=="claude" else item["entrypoint"]
        score=4*len(hits)+int(item["pack"] in state.get("recommended",[]))
        matches.append((score,dict(skill=item["name"],version=item["version"],pack=item["pack"],
                                   installed=(base.parent/path).is_file(),entrypoint=path,why=hits,roles=item["agents"])))
    matches.sort(key=lambda pair:(-pair[0],pair[1]["skill"]))
    return [value for _,value in matches[:5]]


if __name__=="__main__":
    args=sys.argv[1:]
    try:
        if not args:
            sys.exit('Pass a task or --reference ID')
        print(json.dumps(reference(args[1]) if args[0]=="--reference" else find(" ".join(args)),indent=2))
    except (IndexError,ValueError,OSError) as exc:
        sys.exit(str(exc))
