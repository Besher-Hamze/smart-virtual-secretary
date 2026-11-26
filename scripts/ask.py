# -*- coding: utf-8 -*-
import sys, json, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8")
text = open(0, encoding="utf-8").read().strip() if len(sys.argv) < 2 or sys.argv[1] == "-" else sys.argv[1]
sid = sys.argv[2] if len(sys.argv) > 2 else "cli"
t = time.time()
req = urllib.request.Request("http://localhost:5678/webhook/assistant", data=json.dumps({"text": text, "session_id": sid}).encode(), headers={"Content-Type": "application/json"})
r = json.loads(urllib.request.urlopen(req, timeout=600).read())
print(f"[{time.time()-t:.1f}s] {r['intent']}\n{r['reply']}\n{json.dumps({k:v for k,v in r['extracted'].items() if v}, ensure_ascii=False)}")
