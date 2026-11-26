# -*- coding: utf-8 -*-
"""يلتقط صور شاشة حقيقية للنظام من أجل العرض التقديمي (presentation/screens).
يعتمد على Playwright مع متصفح Edge المثبت على الجهاز.
الاستخدام: python scripts/screenshots.py
"""
import os, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "presentation", "screens")
os.makedirs(OUT, exist_ok=True)
PSQL = r"C:\Program Files\PostgreSQL\18\bin\psql.exe"


def reset():
    env = dict(os.environ, PGPASSWORD="secretary_pass", PGCLIENTENCODING="UTF8")
    subprocess.run([PSQL, "-U", "secretary", "-h", "localhost", "-d", "secretary", "-q", "-f",
                    os.path.join(ROOT, "db", "04_reset_demo.sql")], env=env, check=True)


def ask(page, text):
    n = page.locator(".msg.bot").count()
    page.fill("#input", text)
    page.click("#send")
    page.wait_for_function(f"document.querySelectorAll('.msg.bot:not(:has(.typing))').length > {n}", timeout=240000)
    page.wait_for_timeout(1500)


def main():
    reset()
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)
        ctx = b.new_context(viewport={"width": 1500, "height": 860}, device_scale_factor=1.5, locale="ar-SY")
        page = ctx.new_page()
        page.goto("file:///" + ROOT.replace("\\", "/") + "/web/index.html")
        page.wait_for_timeout(1500)

        # مواعيد الغد حتى لا يعتمد الالتقاط على ساعة التشغيل
        ask(page, "احجزي لمريم حسن عند دكتورة الأطفال بكرا الساعة 11 الصبح")
        ask(page, "أضيفي مهمة: طلب مواد تعقيم من المورد، أولوية عالية")
        ask(page, "احجزي موعد للمريض أحمد محمد مع دكتور الأسنان بكرا الساعة 10 صباحاً")
        page.locator(".msg.bot details.nlu").last.evaluate("d => d.open = true")
        page.wait_for_timeout(800)
        page.screenshot(path=os.path.join(OUT, "02_booking.png"))
        print("02_booking")

        ask(page, "احجزي لسارة علي عند دكتور الأسنان بكرا الساعة 10")
        page.screenshot(path=os.path.join(OUT, "12_conflict.png"))
        print("12_conflict")
        ask(page, "احجزي لخالد إبراهيم عند دكتور الأسنان بكرا الساعة 12")
        ask(page, "ما هي مواعيد بكرا؟")
        page.screenshot(path=os.path.join(OUT, "01_app.png"))
        print("01_app")

        n = page.locator(".msg.bot").count()
        page.set_input_files("#file", os.path.join(ROOT, "samples", "lab_result.pdf"))
        page.wait_for_function(f"document.querySelectorAll('.msg.bot:not(:has(.typing))').length > {n}", timeout=300000)
        page.wait_for_timeout(2000)
        page.locator(".msg.bot details.nlu").last.evaluate("d => d.open = true")
        page.wait_for_timeout(800)
        page.screenshot(path=os.path.join(OUT, "04_document.png"))
        print("04_document")

        # صفحة الأطباء
        page.click("button.view[data-v=doctors]")
        page.wait_for_timeout(2500)
        page.screenshot(path=os.path.join(OUT, "11_doctors.png"))
        print("11_doctors")

        # محرر N8N
        n8n = ctx.new_page()
        n8n.set_viewport_size({"width": 1700, "height": 900})
        n8n.goto("http://localhost:5678/signin")
        n8n.fill("input[type=email]", "admin@clinic.local")
        n8n.fill("input[type=password]", "Secretary2026!")
        n8n.keyboard.press("Enter")
        n8n.wait_for_timeout(4000)
        for wid, name in [("wfAssistant00001", "03_n8n_main"), ("wfDocuments00001", "07_n8n_documents"),
                          ("wfKnowledge00001", "08_n8n_knowledge"), ("wfReminders00001", "09_n8n_reminders"),
                          ("wfDoctors0000001", "10_n8n_doctors")]:
            n8n.goto(f"http://localhost:5678/workflow/{wid}")
            n8n.wait_for_timeout(5000)
            n8n.keyboard.press("Escape")
            n8n.keyboard.press("Shift+1")   # Zoom to fit
            n8n.wait_for_timeout(1500)
            n8n.screenshot(path=os.path.join(OUT, name + ".png"))
            print(name)
        b.close()


if __name__ == "__main__":
    main()
