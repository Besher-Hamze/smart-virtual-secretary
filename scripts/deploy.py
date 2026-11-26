# -*- coding: utf-8 -*-
"""يعيد توليد ملفات سير العمل ويرفعها إلى N8N الذي يعمل حالياً ثم ينشرها (Publish).
الاستخدام: python scripts/deploy.py
"""
import json, os, subprocess, sys, urllib.request, http.cookiejar

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "http://localhost:5678/rest"
EMAIL, PASSWORD = "admin@clinic.local", "Secretary2026!"
sys.stdout.reconfigure(encoding="utf-8")

subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_workflows.py")], check=True)
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def call(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    try:
        return json.loads(op.open(req, timeout=60).read() or b"{}")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> {e.code}: {e.read().decode()[:500]}")


call("POST", "/login", {"emailOrLdapLoginId": EMAIL, "password": PASSWORD})
for fn in sorted(os.listdir(os.path.join(ROOT, "workflows"))):
    path = os.path.join(ROOT, "workflows", fn)
    wf = json.load(open(path, encoding="utf-8"))
    existing = {w["id"] for w in call("GET", "/workflows")["data"]}
    if wf["id"] not in existing:   # سير عمل جديد: نستورده أولاً بنفس المعرّف
        subprocess.run(["n8n.cmd", "import:workflow", f"--input={path}"], check=True, capture_output=True,
                       env=dict(os.environ, N8N_USER_FOLDER=os.path.join(ROOT, "data")))
        print(f"+ imported {fn}")
    cur = call("GET", f"/workflows/{wf['id']}")["data"]
    upd = call("PATCH", f"/workflows/{wf['id']}", {"name": wf["name"], "nodes": wf["nodes"], "connections": wf["connections"],
                                                     "settings": wf["settings"], "versionId": cur["versionId"]})["data"]
    act = call("POST", f"/workflows/{wf['id']}/activate", {"versionId": upd["versionId"]})["data"]
    print(f"✓ {fn}: active={act.get('active')}")
