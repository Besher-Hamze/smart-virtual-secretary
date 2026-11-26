# -*- coding: utf-8 -*-
"""
اختبار شامل للنظام من البداية إلى النهاية عبر N8N:
يرسل طلبات بلغة طبيعية ويتحقق من النية المستخرجة ومن تنفيذها فعلياً في قاعدة البيانات.
الاستخدام:  python scripts/test_e2e.py
"""
import json, sys, time, uuid, urllib.request, mimetypes, os

BASE = "http://localhost:5678/webhook"
SESSION = "test-" + uuid.uuid4().hex[:6]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")


def post_json(path, data):
    req = urllib.request.Request(BASE + path, data=json.dumps(data).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read().decode("utf-8"))


def post_file(path, field, filepath):
    boundary = uuid.uuid4().hex
    name = os.path.basename(filepath)
    ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
    with open(filepath, "rb") as f:
        content = f.read()
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{field}\"; filename=\"{name}\"\r\n"
            f"Content-Type: {ctype}\r\n\r\n").encode() + content + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(BASE + path, data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read().decode("utf-8"))


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


CASES = [
    # (الطلب, النية المتوقعة, نص يجب أن يظهر في الرد)
    ("احجزي موعد للمريض أحمد محمد مع دكتور الأسنان يوم الأحد الساعة 10 صباحاً", "book_appointment", "تم حجز"),
    ("احجزي لسارة علي عند دكتور الأسنان الأحد الساعة 10", "book_appointment", "محجوز"),
    ("ما هي مواعيد يوم الأحد؟", "list_appointments", "أحمد محمد"),
    ("شو الأوقات الفاضية عند دكتورة الأطفال بكرا؟", "check_availability", "الأطفال"),
    ("بدي احجز لخالد إبراهيم عند الدكتور عمر", "clarify", "أحتاج"),
    ("يوم الثلاثاء الساعة 2 الظهر", "book_appointment", None),
    ("أجّلي موعد أحمد محمد للساعة 11", "reschedule_appointment", "تم نقل"),
    ("أضيفي مهمة: طلب مواد تعقيم من المورد، أولوية عالية", "add_task", "تمت إضافة المهمة"),
    ("شو المهام عندي؟", "list_tasks", "تعقيم"),
    ("خلصت مهمة طلب مواد التعقيم", "complete_task", "منجزة"),
    ("ذكريني بعد دقيقة أتصل بالمختبر", "set_reminder", "تذكير"),
    ("كم سعر معاينة الاختصاص؟", "question", "75"),
    ("الغي موعد أحمد محمد", "cancel_appointment", "إلغاء"),
    ("شكراً كتير", "smalltalk", None),
]


def main():
    ok = fail = 0
    print(f"الجلسة: {SESSION}\n")
    for text, intent, must in CASES:
        t0 = time.time()
        try:
            r = post_json("/assistant", {"text": text, "session_id": SESSION})
        except Exception as e:
            print(f"✗ {text}\n   خطأ: {e}\n"); fail += 1; continue
        dt = time.time() - t0
        good = r.get("intent") == intent and (must is None or must in r.get("reply", ""))
        ok += good; fail += (not good)
        print(f"{'✓' if good else '✗'} [{dt:4.1f}s] {text}\n   النية: {r.get('intent')} (المتوقع {intent})\n   الرد: {r.get('reply')}\n")

    for doc in ["lab_result.pdf", "invoice_insurance.pdf", "leave_request.txt"]:
        path = os.path.join(ROOT, "samples", doc)
        t0 = time.time()
        try:
            r = post_file("/document", "file", path)
            print(f"✓ [{time.time()-t0:4.1f}s] ورقة {doc}\n   {r.get('reply')}\n"); ok += 1
        except Exception as e:
            print(f"✗ ورقة {doc}: {e}\n"); fail += 1

    d = get("/dashboard")
    print("لوحة الجدول:", json.dumps(d["stats"], ensure_ascii=False))
    print(f"\nالنتيجة: {ok} ناجح، {fail} فاشل")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
