# -*- coding: utf-8 -*-
"""يلتقط صور شاشة حقيقية للنظام من أجل العرض التقديمي (presentation/screens).
يعتمد على Playwright مع متصفح Edge المثبت على الجهاز.
الاستخدام: python scripts/screenshots.py
"""
import json, os, sys, urllib.parse, urllib.request
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "presentation", "screens")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import reset_demo  # noqa: E402


def shot(page, name):
    page.screenshot(path=os.path.join(OUT, name + ".png"))
    print(name)


def ask(page, text):
    n = page.locator(".msg.bot").count()
    page.fill("#input", text)
    page.click("#send")
    page.wait_for_function(f"document.querySelectorAll('.msg.bot:not(:has(.typing))').length > {n}", timeout=240000)
    page.wait_for_timeout(1500)


def open_last_nlu(page):
    page.locator(".msg.bot details.nlu").last.evaluate("d => d.open = true")
    page.wait_for_timeout(800)


def main():
    reset_demo.reset()
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)
        ctx = b.new_context(viewport={"width": 1500, "height": 860}, device_scale_factor=1.5, locale="ar-SY")
        page = ctx.new_page()
        page.goto("file:///" + ROOT.replace("\\", "/") + "/web/index.html")
        page.wait_for_timeout(1500)

        # 1) تفضيل يحفظه الرئيس بالكلام
        ask(page, "لا أريد اجتماعات قبل الساعة العاشرة")
        open_last_nlu(page)
        shot(page, "12_preference")

        # 2) تنسيق اجتماع متعدد الأطراف: تختار السكرتيرة الوقت الأنسب وتحجز وترسل الدعوات
        ask(page, "نظّمي اجتماعاً مع عميد الهندسة وعميدة الطب لمدة ساعة لمناقشة الخطة الدراسية")
        open_last_nlu(page)
        shot(page, "02_meeting")

        # 3) الجدول
        ask(page, "اجمعي العمداء الأسبوع القادم لمناقشة نتائج الامتحانات")
        ask(page, "أضيفي مهمة: مراجعة تقرير الاعتماد الأكاديمي، أولوية عالية")
        ask(page, "ما هو جدولي بكرا؟")
        page.click(".tab[data-k=meetings]")
        page.wait_for_timeout(1200)
        shot(page, "01_app")

        # 4) قراءة ورقة رسمية وتوجيهها
        n = page.locator(".msg.bot").count()
        page.set_input_files("#file", os.path.join(ROOT, "samples", "mou_request.pdf"))
        page.wait_for_function(f"document.querySelectorAll('.msg.bot:not(:has(.typing))').length > {n}", timeout=300000)
        page.wait_for_timeout(2000)
        open_last_nlu(page)
        shot(page, "04_document")

        # 5) البريد الصادر
        page.click(".tab[data-k=outbox]")
        page.wait_for_timeout(1000)
        page.locator("main#view-chat section.card").nth(1).screenshot(path=os.path.join(OUT, "14_outbox.png"))
        print("14_outbox")

        # 6) بريد وارد تعالجه السكرتيرة وحدها
        page.click("button.view[data-v=inbox]")
        page.wait_for_timeout(1000)
        page.click("#sendMail")
        page.wait_for_function("document.querySelector('#mailMsg').textContent.startsWith('✅')", timeout=300000)
        page.wait_for_timeout(1500)
        shot(page, "06_inbox")

        # 7) جهات الاتصال
        page.click("button.view[data-v=contacts]")
        page.wait_for_timeout(2500)
        shot(page, "11_contacts")

        # 8) دعوة الاجتماع كما تصل بالبريد (Mailpit)
        q = urllib.parse.quote('subject:"دعوة لاجتماع"')
        with urllib.request.urlopen(f"http://localhost:8025/api/v1/search?query={q}&limit=1") as r:
            mid = json.loads(r.read().decode("utf-8"))["messages"][0]["ID"]
        mp = ctx.new_page()
        mp.goto(f"http://localhost:8025/view/{mid}")
        mp.wait_for_timeout(3000)
        shot(mp, "05_mail")

        # 9) محرر N8N
        n8n = ctx.new_page()
        n8n.set_viewport_size({"width": 1700, "height": 900})
        n8n.goto("http://localhost:5678/signin")
        n8n.fill("input[type=email]", "admin@clinic.local")
        n8n.fill("input[type=password]", "Secretary2026!")
        n8n.keyboard.press("Enter")
        n8n.wait_for_timeout(4000)
        for wid, name in [("wfAssistant00001", "03_n8n_main"), ("wfDocuments00001", "07_n8n_documents"),
                          ("wfKnowledge00001", "08_n8n_knowledge"), ("wfReminders00001", "09_n8n_reminders"),
                          ("wfDoctors0000001", "10_n8n_contacts"), ("wfInbox000000001", "13_n8n_inbox")]:
            n8n.goto(f"http://localhost:5678/workflow/{wid}")
            n8n.wait_for_timeout(5000)
            n8n.keyboard.press("Escape")
            n8n.keyboard.press("Shift+1")   # Zoom to fit
            n8n.wait_for_timeout(1500)
            shot(n8n, name)
        b.close()


if __name__ == "__main__":
    main()
