# -*- coding: utf-8 -*-
"""أداة تشخيص: تعرض آخر تنفيذ لسير عمل وخطأه.  python scripts/lasterr.py wfDocuments00001"""
import json, sys, urllib.request, http.cookiejar
sys.stdout.reconfigure(encoding="utf-8")
wid = sys.argv[1]
jar = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
B = "http://localhost:5678/rest"
op.open(urllib.request.Request(B + "/login", data=json.dumps({"emailOrLdapLoginId": "admin@clinic.local", "password": "Secretary2026!"}).encode(), headers={"Content-Type": "application/json"}))
q = urllib.parse.quote(json.dumps({"workflowId": wid}))
ex = json.loads(op.open(f"{B}/executions?filter={q}&limit=1").read())["data"]["results"][0]
full = json.loads(op.open(f"{B}/executions/{ex['id']}").read())["data"]
arr = json.loads(full["data"]) if isinstance(full["data"], str) else full["data"]


def rev(v, seen=0):
    if seen > 40: return "..."
    if isinstance(v, str) and v.isdigit() and int(v) < len(arr):
        v = arr[int(v)]
        if isinstance(v, str): return v
    if isinstance(v, dict): return {k: rev(x, seen + 1) for k, x in v.items()}
    if isinstance(v, list): return [rev(x, seen + 1) for x in v]
    return v


root = rev(arr[0])
rd = root.get("resultData", {})
print("execution", ex["id"], ex["status"], "last node:", rd.get("lastNodeExecuted"))
err = rd.get("error")
if err: print("ERROR:", json.dumps({k: err.get(k) for k in ("message", "description", "node")}, ensure_ascii=False, default=str)[:1500])
for name, runs in (rd.get("runData") or {}).items():
    for r in runs:
        if r.get("error"):
            e = r["error"]; print(f"[{name}]", e.get("message"), "|", str(e.get("description"))[:600])
if "-v" in sys.argv:
    for name, runs in (rd.get("runData") or {}).items():
        out = runs[-1].get("data", {}).get("main", [[]])
        first = out[0][0]["json"] if out and out[0] else None
        print(f"--- {name}: {json.dumps(first, ensure_ascii=False, default=str)[:400]}")
