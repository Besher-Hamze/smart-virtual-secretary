# السكرتيرة الافتراضية الذكية — دليل التشغيل

> **Smart Virtual Secretary** — an Arabic AI clinic secretary built on **N8N**, a local LLM via **Ollama**, and **RAG** (Qdrant + bge-m3). It understands free-form Arabic text and speech, books and manages appointments, tasks and reminders, and reads incoming documents and routes them to the right department. Everything runs locally.

سكرتيرة آلية على **N8N** تفهم الطلبات المكتوبة والمنطوقة بالعربية (فصحى وعامية) وتنفذها تلقائياً:
إدارة الأطباء من صفحة خاصة، وحجز المواعيد وإلغاؤها وتعديلها، عرض الجدول والأوقات المتاحة، المهام، التذكيرات بالبريد، الإجابة عن أسئلة العيادة عبر RAG، وقراءة الأوراق وتوجيهها للقسم المختص.
كل شيء يعمل **محلياً** على الجهاز.

## التثبيت على جهاز جديد

المتطلبات: Windows، و [Node.js 24+](https://nodejs.org)، و [Ollama](https://ollama.com)، و [PostgreSQL](https://www.postgresql.org/download/windows/)، و Python 3.

```powershell
git clone https://github.com/Besher-Hamze/smart-virtual-secretary.git
cd smart-virtual-secretary
powershell -ExecutionPolicy Bypass -File setup.ps1
```

يثبّت السكربت N8N، وينزّل النماذج (حوالي 6GB) وأدوات Qdrant وMailpit وWhisper، وينشئ قاعدة البيانات (يسألك عن كلمة مرور `postgres`)، ويستورد سير العمل وينشرها، ثم يبني قاعدة المعرفة ويشغّل النظام.

> كلمات المرور في المشروع (`Secretary2026!` لمحرر N8N و`secretary_pass` لقاعدة البيانات) للعرض المحلي فقط، وكل الخدمات تعمل على `localhost`. غيّرها إذا شغّلت النظام على شبكة.

## التشغيل

انقر بزر الفأرة الأيمن على `start-all.ps1` ← **Run with PowerShell**
(أو من الطرفية: `powershell -ExecutionPolicy Bypass -File start-all.ps1`)

يشغّل السكربت كل الخدمات ثم يفتح الواجهة.

| الخدمة | الرابط |
|---|---|
| واجهة السكرتيرة (مع الميكروفون) | افتح الملف `web/index.html` |
| واجهة السكرتيرة عبر N8N (بدون ميكروفون) | http://localhost:5678/webhook/app |
| محرر N8N | http://localhost:5678 — الحساب: `admin@clinic.local` / `Secretary2026!` |
| صندوق البريد المحلي (التذكيرات والأوراق) | http://localhost:8025 |
| العرض التقديمي | افتح `presentation/index.html` (الأسهم للتنقل، F لملء الشاشة) |

> أول طلب بعد التشغيل يأخذ وقتاً أطول (تحميل النموذج في الذاكرة)، بعدها 7–15 ثانية لكل طلب على المعالج.

## قبل العرض

1. شغّل `start-all.ps1` قبل العرض بدقيقتين.
2. امسح بيانات التجارب (اختياري):
   `"C:\Program Files\PostgreSQL\18\bin\psql.exe" -U secretary -h localhost -d secretary -f db\04_reset_demo.sql` (كلمة المرور: `secretary_pass`)
3. أرسل طلباً تجريبياً واحداً لتسخين النموذج.

## سيناريو مقترح للعرض الحي

1. «احجزي موعد للمريض أحمد محمد مع دكتور الأسنان يوم الأحد الساعة 10 صباحاً» ← حجز + تذكير، وافتح «ما فهمته السكرتيرة».
2. «احجزي لسارة علي عند دكتور الأسنان الأحد الساعة 10» ← رفض بسبب التعارض + اقتراح أوقات.
3. «بدي احجز لخالد إبراهيم عند الدكتور عمر» ثم «يوم الثلاثاء الساعة 2 الظهر» ← سؤال عن الناقص ثم إكمال.
4. «شو الأوقات الفاضية عند دكتورة الأطفال بكرا؟»
5. «ذكريني بعد دقيقة أتصل بالمختبر» ← بعد دقيقة افتح صندوق البريد.
6. «كم سعر معاينة الاختصاص؟ وهل تتعاملون مع التأمين؟» ← RAG.
7. ارفع `samples/lab_result.pdf` ← يُوجَّه للمختبر كعاجل، والبريد يصل مع المرفق.
8. اضغط 🎤 وقل: «ما هي مواعيد اليوم؟»
9. افتح محرر N8N ← تبويب **Executions** لعرض مسار كل طلب عقدة بعقدة.

## هيكل المشروع

| المجلد / الملف | المحتوى |
|---|---|
| `workflows/` | سير العمل الستة (JSON) المستوردة في N8N، ومنها إدارة الأطباء |
| `scripts/build_workflows.py` | يولّد سير العمل؛ `scripts/deploy.py` يرفع التعديلات إلى N8N |
| `db/` | تصميم قاعدة البيانات، البيانات الأولية، الدوال، وإعادة الضبط |
| `knowledge/clinic_info.md` | معلومات العيادة لقاعدة المعرفة (بعد تعديلها افتح http://localhost:5678/webhook/ingest) |
| `web/index.html` | واجهة السكرتيرة |
| `samples/` | أوراق تجريبية للعرض |
| `presentation/` | العرض التقديمي ولقطات الشاشة |
| `scripts/test_e2e.py` | الاختبار الشامل من البداية للنهاية |
| `setup.ps1` / `setup/` | التثبيت على جهاز جديد وبيانات الاتصال المحلية لـ N8N |
| `tools/` | Qdrant و Mailpit و Whisper (لا تُرفع إلى GitHub، ينزّلها `setup.ps1`) |
| `data/` | بيانات N8N و Qdrant والسجلات (لا تُرفع إلى GitHub) |

## المكونات

N8N 2.46 · Ollama (qwen2.5:7b للفهم، bge-m3 للمتجهات) · Qdrant 1.20 · whisper.cpp (نموذج small) · PostgreSQL 18 (قاعدة `secretary`) · Mailpit.

## ملاحظات معروفة

- الميكروفون لا يعمل من رابط N8N (`/webhook/app`) لأن N8N يعرض صفحات الـ webhook داخل sandbox أمني؛ استخدم الملف `web/index.html`.
- قراءة **الصور** تحتاج نموذج رؤية: `ollama pull qwen2.5vl:3b` (حوالي 3.2GB). ملفات PDF والنصوص تعمل بدونه.
- ملفات PDF العربية تُستخرج بترتيب معكوس، ويصلحها سير العمل تلقائياً؛ قد تبقى أخطاء صغيرة في بعض الكلمات.
