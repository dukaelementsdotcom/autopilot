"""Record every open OWNER decision issue ('approve: NAME' / 'decline: NAME') in rm/approvals.json (Dec 21 fix, see owner_decision.yml).
usage: python3 sweep_decisions.py ISSUES_JSON TODO_JSON   (issues already filtered to the repository owner as creator; this re-checks owner + association)"""
import json, os, re, sys, time
owner = os.environ["OWNER"]; iss = json.load(open(sys.argv[1])); p = "rm/approvals.json"; d = json.load(open(p))
have = {int(x["issue"]) for k in ("approve", "decline") for x in d.get(k, []) if str(x.get("issue") or "").isdigit()}
todo = []
for it in sorted(iss, key=lambda i: i["createdAt"]):
    t = it["title"].strip(); kind, _, name = t.partition(":"); kind = kind.strip().lower(); name = name.strip()
    if kind not in ("approve", "decline"): continue
    if (it.get("author") or {}).get("login") != owner or it.get("authorAssociation") != "OWNER": continue
    if int(it["number"]) in have: todo.append([it["number"], it["title"], None]); continue                  # recorded earlier: only needs closing
    if not re.fullmatch(r"[A-Za-z0-9_.:\-]{1,60}", name): print("bad title", t); continue
    at = time.strftime("%Y-%m-%d %H:%M", time.strptime(it["createdAt"], "%Y-%m-%dT%H:%M:%SZ"))              # the moment he pressed the button
    d.setdefault(kind, []).append({"name": name, "at": at, "issue": int(it["number"])}); todo.append([it["number"], it["title"], kind]); print(kind, name, at)
json.dump(d, open(p, "w"), indent=1); json.dump({"todo": todo}, open(sys.argv[2], "w"))
