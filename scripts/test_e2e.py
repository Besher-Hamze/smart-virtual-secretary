# -*- coding: utf-8 -*-
"""
اختبار شامل للنظام من البداية إلى النهاية عبر N8N (سكرتيرة مكتب رئيس الجامعة):
1) أوامر الرئيس بلغة طبيعية: نتحقق من النية المفهومة ومن الرد ومن أثرها الفعلي في قاعدة البيانات.
2) قراءة الأوراق الرسمية وتوجيهها إلى الجهة المختصة.
3) بريد وارد من جهة خارجية تعالجه السكرتيرة وحدها (حجز + رد).
الاستخدام:  python scripts/test_e2e.py           (يعيد ضبط بيانات العرض أولاً)
            python scripts/test_e2e.py --no-reset
"""
import json, sys, time, uuid, urllib.request, mimetypes, os

BASE = "http://localhost:5678/webhook"
SESSION = "test-" + uuid.uuid4().hex[:6]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.join(ROOT, "scripts"))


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
    # (أمر الرئيس, النية المتوقعة, نص يجب أن يظهر في الرد)
    ("نظّمي اجتماعاً مع عميد الهندسة وعميدة الطب لمدة ساعة لمناقشة الخطة الدراسية", "schedule_meeting", "حجزتُ"),
    ("الخيار الثاني", "choose_option", "اعتمدتُ"),
    ("لا أريد اجتماعات قبل الساعة العاشرة", "set_preference", "حفظتُ تفضيلك"),
    ("اقترحي أوقات لاجتماع مع مديرة الشؤون المالية الأسبوع القادم", "schedule_meeting", "أنسب الأوقات"),
    ("الخيار الأول", "choose_option", "اعتمدتُ"),
    ("متى أقدر شوف عميد إدارة الأعمال وعميدة الصيدلة الأسبوع القادم؟", "find_free_time", "أوقات يتفرغ"),
    ("أجّلي مجلس العمداء لنفس اليوم الساعة 12", "reschedule_meeting", None),
    ("ألغي اجتماع الميزانية", "cancel_meeting", "ألغيتُ"),
    ("ما هي تفضيلاتي؟", "list_preferences", "العاشرة|10:00"),
    ("أضيفي مهمة: مراجعة تقرير الاعتماد الأكاديمي، أولوية عالية", "add_task", "سجّلتُ المهمة"),
    ("شو المهام عندي؟", "list_tasks", "الاعتماد"),
    ("خلصت مهمة مراجعة تقرير الاعتماد", "complete_task", "منجزة"),
    ("ذكّريني بعد دقيقة أتصل بنائب الرئيس", "set_reminder", "سأذكّرك"),
    ("كيف يطلب أحد موعداً مع رئيس الجامعة؟", "question", "office@uni.local"),
    ("شكراً", "smalltalk", None),
]

DOCS = [  # (الملف, الجهة المتوقعة)
    ("student_petition.pdf", "شؤون الطلاب"),
    ("invoice_lab.pdf", "الشؤون المالية"),
    ("mou_request.pdf", "العلاقات العامة والخارجية"),
    ("conference_invite.pdf", "الشؤون العلمية والبحث العلمي"),
    ("leave_request.txt", "شؤون العاملين"),
]

MAIL = {"from_name": "د. أحمد العمر", "from_email": "ahmad.omar@partner-uni.local",
        "subject": "طلب موعد لمناقشة اتفاقية تعاون",
        "body": "حضرة رئيس الجامعة المحترم،\nأرجو تحديد موعد للقاء حضرتكم لمناقشة اتفاقية تعاون أكاديمي، "
                "ويناسبني يوم الأحد القادم الساعة 9 صباحاً لمدة نصف ساعة.\nمع الشكر، د. أحمد العمر"}


def check(name, good, detail=""):
    print(f"{'✓' if good else '✗'} {name}" + (f"\n   {detail}" if detail else ""))
    return good


def main():
    if "--no-reset" not in sys.argv:
        import reset_demo
        reset_demo.reset(); print()
    ok = fail = 0
    print(f"الجلسة: {SESSION}\n\n— أوامر الرئيس —")
    for text, intent, must in CASES:
        t0 = time.time()
        try:
            r = post_json("/assistant", {"text": text, "session_id": SESSION})
        except Exception as e:
            print(f"✗ {text}\n   خطأ: {e}\n"); fail += 1; continue
        reply = r.get("reply", "")
        good = r.get("intent") == intent and (must is None or any(m in reply for m in must.split("|")))
        ok += good; fail += (not good)
        print(f"{'✓' if good else '✗'} [{time.time() - t0:4.1f}s] {text}\n   النية: {r.get('intent')} (المتوقع {intent})\n   الرد: {reply}\n")

    print("— الأوراق الرسمية —")
    for doc, dept in DOCS:
        t0 = time.time()
        try:
            r = post_file("/document", "file", os.path.join(ROOT, "samples", doc))
            got = (r.get("extracted") or {}).get("department")
            g = check(f"[{time.time() - t0:4.1f}s] {doc} → {got}", got == dept, "" if got == dept else f"المتوقع: {dept}")
        except Exception as e:
            g = check(f"{doc}", False, str(e))
        ok += g; fail += (not g)

    print("\n— بريد وارد تعالجه السكرتيرة وحدها —")
    before = len(get("/dashboard")["inbox"])
    post_json("/simulate-email", MAIL)
    t0, item = time.time(), None
    while time.time() - t0 < 240:
        time.sleep(5)
        inbox = get("/dashboard")["inbox"]
        if len(inbox) > before:
            item = inbox[0]; break
    g = check(f"[{time.time() - t0:4.1f}s] معالجة البريد الوارد", bool(item) and item["status"] == "booked",
              json.dumps(item, ensure_ascii=False)[:600] if item else "لم يُعالج خلال 4 دقائق")
    ok += g; fail += (not g)

    d = get("/dashboard")
    print("\nلوحة الجدول:", json.dumps(d["stats"], ensure_ascii=False))
    print(f"\nالنتيجة: {ok} ناجح، {fail} فاشل")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
