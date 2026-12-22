# -*- coding: utf-8 -*-
"""يعيد النظام إلى حالة العرض: قاعدة بيانات نظيفة ببيانات تجريبية، صندوق بريد فارغ، وقاعدة معرفة محدّثة.
الاستخدام:  python scripts/reset_demo.py
"""
import json, os, subprocess, sys, urllib.request

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PSQL = r"C:\Program Files\PostgreSQL\18\bin\psql.exe"


def reset():
    env = dict(os.environ, PGPASSWORD="secretary_pass", PGCLIENTENCODING="UTF8")
    subprocess.run([PSQL, "-U", "secretary", "-h", "localhost", "-d", "secretary", "-q", "-v", "ON_ERROR_STOP=1",
                    "-f", os.path.join(ROOT, "db", "04_reset_demo.sql")], env=env, check=True,
                   stdout=subprocess.DEVNULL)
    print("✓ قاعدة البيانات: بيانات تجريبية جديدة")
    try:   # تفريغ صندوق البريد التجريبي
        urllib.request.urlopen(urllib.request.Request("http://localhost:8025/api/v1/messages", method="DELETE"), timeout=10)
        print("✓ Mailpit: صندوق البريد فارغ")
    except Exception as e:
        print("! تعذر تفريغ Mailpit:", e)
    try:   # إعادة بناء قاعدة المعرفة (RAG) لتشمل جهات الاتصال الحالية
        with urllib.request.urlopen("http://localhost:5678/webhook/ingest", timeout=600) as r:
            print("✓ قاعدة المعرفة:", json.loads(r.read().decode("utf-8")))
    except Exception as e:
        print("! تعذر تحديث قاعدة المعرفة:", e)


if __name__ == "__main__":
    reset()
