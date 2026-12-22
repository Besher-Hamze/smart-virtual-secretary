# -*- coding: utf-8 -*-
# عرض «مخطط سير العمل في N8N»: لكل خطوة العقدة، والمكتبة التي تعمل تحتها، والدخل، والخرج.
# يُنفَّذ من داخل build_presentation.py (يستخدم ic و foot و write_deck من هناك).

NS = []


def nslide(body, notes, cls=""):
    NS.append((body, notes, cls))


def step(n, name, node, lib, inp, out):
    return (f'<div class="st"><div class="sth"><span class="sn">{n}</span><div><b>{name}</b><small dir="ltr">{node}</small></div></div>'
            f'<div class="kv"><i class="l1">المكتبة</i><span dir="auto">{lib}</span></div>'
            f'<div class="kv"><i class="l2">الدخل</i><span>{inp}</span></div>'
            f'<div class="kv"><i class="l3">الخرج</i><span>{out}</span></div></div>')


def flow(cards, cls=""):
    out = ""
    for k, c in enumerate(cards):
        if k:
            out += f'<div class="sarr">{ic("arrow-left-long")}</div>'
        out += c
    cols = " 30px ".join(["1fr"] * len(cards))
    return f'<div class="sflow {cls}" style="grid-template-columns:{cols}">{out}</div>'


def chips(label, items):
    return f'<div class="ex"><b>{label}</b>' + "".join(f"<span>{x}</span>" for x in items) + "</div>"


T = lambda t: f'<h2 class="title">{t}</h2>'

# ---------------------------------------------------------------- 1. الغلاف
nslide(f"""
  <div class="emblem"><div class="ring"></div><div class="eico">{ic('diagram-project')}</div></div>
  <div class="cv">
    <div class="uni">جامعة إيبلا · مشروع تخرج</div>
    <div class="sub">السكرتيرة الافتراضية الذكية لمكتب رئيس الجامعة — كل خطوة: العقدة، المكتبة، الدخل، الخرج</div>
    <h1>مخطط سير العمل في N8N</h1>
    <div class="lab">إعداد الطلاب</div>
    <div class="nm">هبة الزين<span class="sep">·</span>هبة العسكر</div>
    <div class="lab">بإشراف</div>
    <div class="nm">د. هنادي جاديبا<span class="sep">·</span>د. عبد الباسط حيدر</div>
  </div>""",
       "نعرض الآن مخطط سير العمل في N8N خطوة بخطوة: لكل خطوة نذكر العقدة المستخدمة، والمكتبة التي تعمل تحتها، وما تستقبله وما تُخرجه.",
       "cover")

# ---------------------------------------------------------------- 2. كيف يعمل N8N
CONCEPTS = [("diagram-project", "سير العمل (Workflow)", "سلسلة خطوات تنفّذ مهمة كاملة، مثل «فهم أمر الرئيس وتنفيذه»"),
            ("gears", "العقدة (Node)", "خطوة واحدة: استقبال طلب، استعلام، كود، نموذج لغوي، بريد…"),
            ("layer-group", "العنصر (Item)", "البيانات تنتقل بين العقد على شكل عناصر JSON"),
            ("clock", "المُشغِّل (Trigger)", "ما يبدأ التنفيذ: طلب HTTP (Webhook) أو مؤقت زمني"),
            ("lock", "بيانات الاتصال", "كلمات مرور قاعدة البيانات والبريد محفوظة مشفّرة"),
            ("magnifying-glass", "سجل التنفيذ", "كل تنفيذ محفوظ ويمكن تتبعه عقدة بعقدة")]
c = "".join(f'<div class="cpt"><div class="ci sm">{ic(i)}</div><div><b>{t}</b><p>{d}</p></div></div>' for i, t, d in CONCEPTS)
rows = [("الوظيفة", "ينفّذ الخطوات بالترتيب", "تخزّن البيانات وتتخذ قرار الوقت"),
        ("ماذا يحفظ", "تعريف سير العمل وسجل التنفيذ", "جهات الاتصال والاجتماعات والتفضيلات…"),
        ("طريقة العمل", "عقد مرئية متصلة + JavaScript", "جداول + دوال SQL"),
        ("في مشروعنا", "N8N (يحفظ إعداده في SQLite)", "PostgreSQL و Qdrant")]
tb = "".join(f"<tr><th>{a}</th><td>{b}</td><td>{d}</td></tr>" for a, b, d in rows)
nslide(f"""{T('كيف يعمل N8N؟ وما الفرق بينه وبين قاعدة البيانات؟')}
<div class="body"><div class="two">
  <div><h3 class="sub">مفاهيم N8N</h3><div class="cpts">{c}</div></div>
  <div><h3 class="sub">N8N وقاعدة البيانات</h3>
    <table class="cmp"><tr><th></th><th>N8N</th><th>قاعدة البيانات</th></tr>{tb}</table>
    <div class="callout"><div class="ci white">{ic('building')}</div><p><b>تشبيه:</b> N8N هو الموظف الذي ينفّذ الإجراءات بالترتيب، وقاعدة البيانات هي السجل الذي يعرف جداول الجميع ويقرر إن كان الوقت متاحاً.</p></div>
  </div>
</div></div>{foot(2)}""",
       "N8N منصة أتمتة: نبني فيها سير عمل من عقد متصلة، كل عقدة تنفّذ خطوة وتمرّر النتيجة للتالية بصيغة JSON. أما قاعدة البيانات فتخزن البيانات، وفي مشروعنا تحتوي أيضاً على دوال الجدولة التي تقرر الوقت المتاح والأنسب. N8N يحفظ لنفسه فقط تعريف سير العمل وسجل التنفيذ.")

# ---------------------------------------------------------------- 3. التخزين والمعالجة
STORE = [("database", "PostgreSQL", "11 جدولاً: جهات الاتصال، الجهات الإدارية، الاجتماعات، المشاركون، التفضيلات، سجل الاختيارات، الرسائل الصادرة، الطلبات الواردة، المهام، الأوراق، سجل المحادثة"),
         ("layer-group", "Qdrant", "قاعدة المتجهات: مقاطع معلومات المكتب وجهات الاتصال، كل مقطع متجه من 1024 رقماً لتقنية RAG"),
         ("diagram-project", "N8N (SQLite)", "تعريف سير العمل السبعة، وبيانات الاتصال المشفّرة، وسجل كل تنفيذ"),
         ("envelope", "Mailpit", "صندوق بريد محلي: الدعوات والتذكيرات الصادرة، وطلبات المواعيد الواردة إلى المكتب")]
PROC = [("gears", "N8N", "ينفّذ العقد بالترتيب: كل عقدة تستقبل عناصر JSON وتُخرج عناصر JSON"),
        ("brain", "Ollama", "تشغيل النموذج اللغوي qwen2.5 (7.6 مليار معامل، مضغوط Q4_K_M) على المعالج"),
        ("shield-halved", "PostgreSQL", "فحص التوفر واقتراح الأوقات وتقييمها بدوال PL/pgSQL، وقيد EXCLUDE يمنع التداخل"),
        ("microphone", "المتصفح و Whisper", "المتصفح يحوّل التسجيل إلى WAV، و Whisper يحوّله إلى نص")]
def col(items):
    return "".join(f'<div class="srow"><div class="ci dk sm">{ic(i)}</div><div><b dir="auto">{t}</b><p>{d}</p></div></div>' for i, t, d in items)
nslide(f"""{T('آلية التخزين والمعالجة')}
<div class="body"><div class="two">
  <div><h3 class="sub">أين تُخزَّن البيانات؟</h3>{col(STORE)}</div>
  <div><h3 class="sub">أين تتم المعالجة؟</h3>{col(PROC)}</div>
</div></div>{foot(3)}""",
       "التخزين: PostgreSQL للبيانات المنظمة، و Qdrant للمتجهات التي يعتمد عليها RAG، و N8N يحفظ تعريف سير العمل، و Mailpit صندوق البريد المحلي. والمعالجة: N8N ينسّق الخطوات، و Ollama يشغّل النموذج اللغوي، و PostgreSQL يتخذ قرار الوقت، و Whisper يحوّل الصوت إلى نص. كل ذلك على الجهاز نفسه.")

# ---------------------------------------------------------------- 4. سير العمل السبعة
WF = [("comments", "فهم أمر الرئيس وتنفيذه", "Webhook · POST /assistant", "يفهم الأمر وينفّذه في 16 فرعاً", 32),
      ("envelope", "البريد الصادر والإيجاز", "Schedule · كل دقيقة / 7:30", "يرسل الدعوات والتذكيرات وإيجاز الصباح", 8),
      ("inbox", "الطلبات الواردة بالبريد", "Schedule · كل 20 ثانية", "يقرأ البريد ويحجز ويرد وحده", 17),
      ("file-lines", "قراءة الأوراق وتوجيهها", "Webhook · POST /document", "يقرأ الكتاب ويصنّفه ويرسله للجهة", 19),
      ("book-open", "بناء قاعدة المعرفة", "Manual / GET /ingest", "يحوّل المعلومات إلى متجهات في Qdrant", 13),
      ("display", "الواجهة والصوت", "Webhook · /dashboard /voice", "بيانات الجدول وتحويل الكلام إلى نص", 13),
      ("users", "جهات الاتصال والتفضيلات", "Webhook · /contacts…", "إضافة وتعديل وحذف، ثم تحديث المعرفة", 18)]
w = "".join(f'<div class="wf"><div class="ah"><div class="ci sm">{ic(i)}</div><div><b>{k + 1}. {t}</b><small dir="ltr">{trg}</small></div></div><p>{d}</p><span class="cnt">{n} عقدة</span></div>'
            for k, (i, t, trg, d, n) in enumerate(WF))
w += (f'<div class="wf auto"><div class="ah"><div class="ci sm dk">{ic("robot")}</div><div><b>تعمل وحدها</b><small>بلا أي تدخل</small></div></div>'
      f'<p>سير العمل 2 و3 يبدآن بمؤقت زمني: لا ينتظران أحداً ليضغط زراً، فيرسلان ويقرآن البريد ويحجزان على مدار اليوم.</p></div>')
nslide(f"""{T('سير العمل السبعة في N8N')}<div class="body"><div class="wfs6 seven">{w}</div>
<div class="note-inline">كل سير عمل يبدأ بمُشغِّل (طلب HTTP أو مؤقت)، وتتصل كلها بالخدمات نفسها: PostgreSQL و Ollama و Qdrant والبريد</div></div>{foot(4)}""",
       "النظام مقسّم إلى سبعة سير عمل مستقلة. أهمها الأول: فهم أمر الرئيس وتنفيذه. والثاني والثالث يعملان وحدهما بالمؤقت: الأول يرسل البريد الصادر، والثاني يقرأ البريد الوارد ويعالجه دون أي تدخل. ثم قراءة الأوراق، وبناء قاعدة المعرفة، والواجهة والصوت، وإدارة جهات الاتصال.")

# ---------------------------------------------------------------- 5-7. سير العمل الرئيسي
nslide(f"""{T('① فهم أمر الرئيس — من الكلام إلى النية (1/3)')}<div class="body col">
{flow([step(1, "استقبال الطلب", "Webhook · POST /assistant", "Express.js", "طلب HTTP من الواجهة: نص الأمر ورقم الجلسة", "عنصر JSON فيه النص ورقم الجلسة"),
       step(2, "جلب جهات الاتصال والسياق", "Postgres · Execute Query", "pg-promise", "رقم الجلسة", "جهات الاتصال + التفضيلات + آخر رسالة"),
       step(3, "تجهيز السياق والتقويم", "Code · JavaScript", "JavaScript + Luxon", "الأمر + جهات الاتصال + آخر رسالة", "موجّه للنموذج: الأشخاص + تقويم 14 يوماً + الأمر"),
       step(4, "فهم الأمر واستخراج النية", "Basic LLM Chain + Ollama Chat Model", "LangChain.js + Ollama (qwen2.5:7b)", "الموجّه + تعليمات النظام (16 نية)", "JSON: النية، المشاركون، الموضوع، المدة، الفترة")], "big")}
{chips("مثال — الدخل:", ["«نظّمي اجتماعاً مع عميد الهندسة وعميدة الطب لمدة ساعة لمناقشة الخطة الدراسية»"])}
{chips("الخرج من الخطوة 4:", ["النية: تنظيم اجتماع", "المشاركون: 2، 3", "الموضوع: الخطة الدراسية", "المدة: 60 دقيقة", "الوقت: الأنسب"])}
</div>{foot(5)}""",
       "الخطوة الأولى عقدة Webhook تستقبل الأمر. الثانية تجلب من PostgreSQL جهات الاتصال بأرقامها ومناصبها ومجموعاتها، والتفضيلات، وآخر رسالة. الثالثة تجهّز للنموذج تقويماً حتى يحوّل «الأسبوع القادم» إلى تواريخ. الرابعة النموذج اللغوي عبر LangChain و Ollama، ويُخرج JSON فيه النية وأرقام المشاركين والمدة.")

nslide(f"""{T('① فهم أمر الرئيس — اختيار الوقت والتنفيذ (2/3)')}<div class="body col">
{flow([step(5, "التحقق وتطبيع البيانات", "Code · JavaScript", "JavaScript + Luxon", "JSON من النموذج + نص الأمر", "مشاركون مؤكدون (بالاسم أو المجموعة)، فترة، مدة"),
       step(6, "توجيه حسب النية", "Switch · 16 outputs", "عقدة N8N أساسية", "النية (intent)", "العنصر نفسه إلى فرع النية المناسبة"),
       step(7, "فحص التوفر واقتراح الأوقات", "Postgres · check_meeting() + suggest_slots()", "pg-promise + PL/pgSQL", "المشاركون + المدة + الفترة", "مشكلات الوقت المطلوب + أفضل الأوقات مع أسبابها"),
       step(8, "اختيار الوقت ثم الحجز", "Code + IF + Postgres · book_meeting()", "JavaScript + pg-promise", "الأوقات المقيّمة", "اجتماع محجوز + دعوات وتذكيرات في الصندوق الصادر")], "big")}
{chips("تقييم كل وقت:", ["الأقرب +", "الفترة المفضّلة +15", "وقت اختاره الرئيس سابقاً +10", "لا اجتماع قريب +5"])}
{chips("يُستبعد:", ["المشغول", "خارج دوام أي مشارك", "قبل/بعد ما يفضّله الرئيس", "يومه الحر"])}
</div>{foot(6)}""",
       "الخامسة طبقة حماية: نتحقق من مخرجات النموذج، ونحوّل كلمة «العمداء» إلى كل أعضاء المجموعة. السادسة Switch توزع الأمر على 16 فرعاً. في فرع تنظيم الاجتماع تستدعي السابعة دالتين: check_meeting تفحص الوقت المطلوب إن وُجد، و suggest_slots تولّد كل الأوقات الممكنة وتقيّمها. والثامنة تختار وتحجز، وتضع الدعوات والتذكيرات في صندوق البريد الصادر.")

nslide(f"""{T('① فهم أمر الرئيس — باقي الفروع والرد (3/3)')}<div class="body col">
{flow([step(9, "الفروع الأخرى", "Postgres · دالة لكل فرع", "pg-promise + PL/pgSQL", "النية والحقول", "إلغاء، نقل، اعتماد خيار، تفضيل، مهمة، تذكير، جدول"),
       step(10, "الأسئلة (RAG)", "Qdrant Vector Store + LLM Chain", "@langchain/qdrant + bge-m3 + Ollama", "نص السؤال", "إجابة من أقرب 4 مقاطع فقط"),
       step(11, "صياغة الرد وحفظ السجل", "Code + Postgres", "JavaScript + pg-promise", "نتيجة الفرع + الخيارات المقترحة", "رد عربي يشرح القرار + سطر في السجل"),
       step(12, "إرسال الرد", "Respond to Webhook", "Express.js", "الرد والنية والحقول وزمن المعالجة", "استجابة JSON تعرضها الواجهة")], "big")}
<div class="callout"><p><b>ذاكرة المحادثة:</b> تحفظ الخطوة 11 الخيارات التي عُرضت، فإذا قال الرئيس بعدها «الخيار الثاني» يعرف النظام أي اجتماع وأي وقت، ويسجّل الاختيار ليتعلّم منه.</p></div>
</div>{foot(7)}""",
       "باقي الفروع كل منها عقدة Postgres تستدعي دالة واحدة: إلغاء الاجتماع مع إشعار المشاركين، أو نقله، أو اعتماد خيار، أو حفظ تفضيل. وفرع الأسئلة يستخدم RAG. ثم تلتقي كلها في صياغة الرد، التي تحفظ أيضاً الخيارات المعروضة حتى يستطيع الرئيس أن يقول «الخيار الثاني».")

# ---------------------------------------------------------------- 8. البريد الصادر
nslide(f"""{T('② البريد الصادر والإيجاز الصباحي')}<div class="body col">
<h3 class="sub mid">كل دقيقة</h3>
{flow([step(1, "المؤقت", "Schedule Trigger", "cron", "الوقت الحالي", "بدء التنفيذ كل دقيقة"),
       step(2, "جلب الرسائل المستحقة", "Postgres · UPDATE … RETURNING", "pg-promise", "—", "الدعوات والتذكيرات التي حان وقتها (وتُعلَّم كمُرسلة)"),
       step(3, "توجد رسالة؟", "Filter", "عقدة N8N أساسية", "نتيجة الاستعلام", "يمرر الرسائل الحقيقية فقط"),
       step(4, "إرسال البريد", "Send Email · SMTP", "nodemailer", "الموضوع والنص والمستلم", "دعوة أو تعديل أو اعتذار أو تذكير")])}
<h3 class="sub mid">كل صباح الساعة 7:30</h3>
{flow([step(1, "المؤقت أو الطلب", "Schedule Trigger / GET /briefing", "cron + Express.js", "الساعة 7:30 أو طلب من الواجهة", "بدء التنفيذ"),
       step(2, "تجهيز إيجاز اليوم", "Postgres · json_agg + HTML", "pg-promise", "تاريخ اليوم", "رسالة منسقة: اجتماعات اليوم + المهام + الطلبات الواردة"),
       step(3, "إرسال للرئيس", "Send Email · SMTP", "nodemailer", "الإيجاز", "بريد «صباح الخير — إيجاز اليوم»")])}
</div>{foot(8)}""",
       "هذا سير العمل لا يحتاج أي تدخل. مؤقت cron كل دقيقة يجلب الرسائل التي حان وقتها ويعلّمها كمُرسلة في الاستعلام نفسه حتى لا تتكرر، ثم يرسلها عبر nodemailer: دعوات فورية، وتعديلات، واعتذارات، وتذكيرات قبل الاجتماع. وكل صباح يرسل للرئيس إيجازاً بجدول يومه ومهامه.")

# ---------------------------------------------------------------- 9. البريد الوارد
nslide(f"""{T('③ الطلبات الواردة بالبريد — معالجة ذاتية بالكامل')}<div class="body col">
{flow([step(1, "المؤقت وفحص الصندوق", "Schedule + HTTP Request", "cron + axios → Mailpit API", "كل 20 ثانية", "أول رسالة غير مقروءة إلى office@"),
       step(2, "قراءة الرسالة", "HTTP Request · PUT/GET", "axios", "رقم الرسالة", "تُعلَّم مقروءة + المرسل والموضوع والنص"),
       step(3, "فهم الرسالة", "Basic LLM Chain + Ollama", "LangChain.js + qwen2.5:7b", "نص الرسالة + التقويم", "هل هو طلب موعد؟ الاسم، الموضوع، المدة، الوقت"),
       step(4, "تسجيل المرسل", "Postgres · upsert", "pg-promise", "الاسم والبريد", "رقم جهة اتصال خارجية")])}
{flow([step(5, "فحص التوفر", "Postgres · check_meeting + suggest_slots", "PL/pgSQL", "الرئيس + المرسل + الوقت المطلوب", "هل المطلوب متاح؟ + أفضل البدائل"),
       step(6, "القرار", "Code + IF", "JavaScript", "نتيجة الفحص", "المطلوب إن كان مناسباً، وإلا الأنسب"),
       step(7, "الحجز", "Postgres · book_meeting()", "pg-promise", "الوقت المختار", "اجتماع + دعوة + تذكيرات"),
       step(8, "الرد والأرشفة", "Send Email + Postgres", "nodemailer + pg-promise", "نتيجة الحجز", "رد رسمي للمرسل + سجل في الطلبات الواردة")])}
</div>{foot(9)}""",
       "هذا ما يجعل النظام سكرتيرة حقيقية لا مساعدة: كل عشرين ثانية تفحص بريد المكتب، فإذا وصل طلب موعد تفهمه، وتسجل المرسل، وتفحص جدول الرئيس وتفضيلاته. إن كان الوقت المطلوب مناسباً تحجزه، وإلا تختار أقرب وقت مناسب، ثم ترد على المرسل رداً رسمياً وتؤرشف الطلب. لا يتدخل أحد في أي خطوة.")

# ---------------------------------------------------------------- 10. الأوراق
nslide(f"""{T('④ قراءة الأوراق وتوجيهها')}<div class="body col">
{flow([step(1, "استقبال الورقة", "Webhook · multipart", "Express.js", "ملف PDF أو صورة أو نص", "ملف ثنائي (binary)"),
       step(2, "تحديد نوع الملف", "Code + Switch", "JavaScript", "نوع الملف (MIME)", "فرع PDF أو صورة أو نص"),
       step(3, "استخراج النص", "Extract From File", "pdf.js (pdfjs-dist)", "ملف PDF", "النص الخام"),
       step(4, "توحيد نص الورقة", "Code · JavaScript", "JavaScript (Unicode NFKC)", "نص عربي معكوس الترتيب", "نص مصحح حتى 3000 حرف")])}
{flow([step(5, "الجهات وقواعد التوجيه", "Postgres + Qdrant", "pg-promise + @langchain/qdrant", "بداية نص الورقة", "الجهات الإدارية + أقرب قاعدتي توجيه"),
       step(6, "فهم الورقة وتصنيفها", "Basic LLM Chain + Ollama", "LangChain.js + qwen2.5:7b", "الجهات + القواعد + نص الورقة", "النوع، العنوان، الملخص، الشخص المعني، الجهة"),
       step(7, "الأرشفة والإرسال", "Postgres + Send Email", "pg-promise + nodemailer", "التصنيف + الملف الأصلي", "سطر في جدول الأوراق + بريد للجهة مع المرفق"),
       step(8, "الرد", "Merge + Code + Respond", "Express.js", "نتيجة الأرشفة والإرسال", "ملخص الورقة والجهة للواجهة")])}
</div>{foot(10)}""",
       "الكتاب الرسمي يصل كملف. نستخرج النص من PDF بمكتبة pdf.js، ونصحح العربية لأنها تُستخرج معكوسة. ثم نسترجع قواعد التوجيه من قاعدة المعرفة، ويحدد النموذج نوع الورقة والجهة المختصة: شؤون الطلاب، أو المالية، أو العلاقات الخارجية… ثم نؤرشفها ونرسلها للجهة بالبريد مع الملف الأصلي.")

# ---------------------------------------------------------------- 11. المعرفة
nslide(f"""{T('⑤ بناء قاعدة المعرفة (RAG)')}<div class="body col">
{flow([step(1, "التشغيل", "Manual Trigger / GET /ingest", "Express.js", "طلب تحديث المعرفة", "بدء التنفيذ"),
       step(2, "حذف المجموعة القديمة", "HTTP Request · DELETE", "axios → Qdrant REST", "اسم المجموعة", "مجموعة فارغة"),
       step(3, "جمع المصادر", "Postgres + Read File + Code", "pg-promise + Node.js fs", "جهات الاتصال والجهات الإدارية + ملف معلومات المكتب", "نص لكل شخص وجهة + أقسام الملف")])}
{flow([step(4, "التقسيم", "Default Data Loader + Text Splitter", "@langchain/textsplitters", "النصوص", "مقاطع حتى 1500 حرف"),
       step(5, "التضمين", "Embeddings Ollama", "@langchain/ollama + bge-m3", "كل مقطع", "متجه من 1024 رقماً يمثّل المعنى"),
       step(6, "التخزين", "Qdrant Vector Store · insert", "@langchain/qdrant", "المتجهات + النص + المصدر", "نقاط في Qdrant (مسافة Cosine)")])}
</div>{foot(11)}""",
       "هنا نبني المعرفة التي يعتمد عليها RAG. نجمع معلومات جهات الاتصال والجهات الإدارية من قاعدة البيانات، ومعلومات المكتب من ملف نصي: كيف يُطلب موعد، والمجالس، والتقويم الأكاديمي. نقسّمها إلى مقاطع، ونحوّل كل مقطع إلى متجه من 1024 رقماً بنموذج bge-m3، ونخزنها في Qdrant.")

# ---------------------------------------------------------------- 12. الصوت وجهات الاتصال
nslide(f"""{T('⑥ تحويل الكلام إلى نص · ⑦ جهات الاتصال والتفضيلات')}<div class="body col">
<h3 class="sub mid">تحويل الكلام إلى نص</h3>
{flow([step(1, "استقبال التسجيل", "Webhook · multipart", "Express.js", "ملف WAV بتردد 16kHz من المتصفح", "ملف صوتي ثنائي"),
       step(2, "تحويل الكلام", "HTTP Request → whisper.cpp", "axios + Whisper (small)", "الصوت + اللغة العربية", "نص عربي"),
       step(3, "تنظيف النص", "Code · JavaScript", "JavaScript", "النص الخام", "نص نظيف"),
       step(4, "إرسال النص", "Respond to Webhook", "Express.js", "النص", "الواجهة ترسله كأمر عادي")])}
<h3 class="sub mid">إدارة جهات الاتصال</h3>
{flow([step(1, "حفظ جهة اتصال", "Webhook · POST", "Express.js", "بيانات النموذج", "عنصر JSON"),
       step(2, "التحقق من البيانات", "Code + IF", "JavaScript", "الاسم، المنصب، البريد، الأيام، الساعات", "بيانات صحيحة أو قائمة أخطاء"),
       step(3, "الحفظ", "Postgres · CTE upsert", "pg-promise", "البيانات الصحيحة", "رقم جهة الاتصال (جديدة أو معدّلة)"),
       step(4, "الرد وتحديث المعرفة", "Respond + HTTP Request", "Express.js + axios", "نتيجة الحفظ", "رد للواجهة ثم إعادة بناء RAG")])}
</div>{foot(12)}""",
       "تحويل الكلام: المتصفح يسجّل الصوت ويحوّله إلى WAV، ويرسله إلى N8N، فيرسله N8N إلى خادم Whisper المحلي ويعيد النص. وإدارة جهات الاتصال: نتحقق من البيانات ثم نحفظها مع أيام الدوام وساعاته التي تعتمد عليها الجدولة، ثم نعيد بناء قاعدة المعرفة تلقائياً.")

N8N_CSS = r"""
  .sflow{display:grid;align-items:stretch;margin-bottom:16px}
  .st{background:#fff;border:1.6px solid var(--pr);border-radius:12px;padding:11px 13px;display:flex;flex-direction:column;gap:7px}
  .sth{display:flex;gap:10px;align-items:center;padding-bottom:8px;border-bottom:1px solid var(--mint2)}
  .sn{width:32px;height:32px;border-radius:50%;background:var(--pr);color:#fff;display:grid;place-items:center;font-weight:700;font-size:15px;flex:none}
  .sth b{display:block;font-size:18px;color:var(--dk);line-height:1.3}
  .sth small{display:block;font-size:12.5px;color:var(--mid);text-align:right;line-height:1.35}
  .kv{display:flex;gap:8px;align-items:baseline;font-size:15px;line-height:1.5}
  .kv i{font-style:normal;flex:none;width:48px;font-size:12px;font-weight:700;color:#fff;border-radius:6px;text-align:center;padding:1px 0}
  .kv i.l1{background:var(--pr)} .kv i.l2{background:var(--gray)} .kv i.l3{background:var(--gold);color:var(--dk)}
  .kv span{flex:1;text-align:right;color:var(--ink)}
  .sarr{display:grid;place-items:center;color:var(--gray)} .sarr svg{width:24px;height:24px}
  .sflow.big .st{padding:18px 16px;gap:13px} .sflow.big .sth b{font-size:20px} .sflow.big .kv{font-size:17px}
  .ex{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:10px;font-size:17px}
  .ex b{color:var(--dk);margin-left:6px}
  .ex span{background:var(--mint);border:1px solid var(--mint2);border-radius:999px;padding:5px 14px}
  .two{display:grid;grid-template-columns:1fr 1fr;gap:40px;height:100%}
  .cpts{display:grid;gap:8px}
  .cpt,.srow{display:flex;gap:14px;align-items:center;background:var(--mint);border-radius:12px;padding:10px 14px}
  .cpt{padding:7px 12px}.cpt .ci{width:46px;height:46px}
  .cpt b,.srow b{display:block;font-size:17px;color:var(--dk)}
  .cpt p,.srow p{margin:1px 0 0;font-size:14.5px;line-height:1.45}
  .srow b{font-size:18px;text-align:right}.srow p{font-size:15.5px}
  .srow{margin-bottom:12px;padding:14px 16px}
  .cmp{width:100%;border-collapse:separate;border-spacing:0;font-size:16px;margin-bottom:18px}
  .cmp th,.cmp td{padding:10px 12px;border-bottom:1px solid var(--mint2);text-align:right;vertical-align:top}
  .cmp tr:first-child th{background:var(--pr);color:#fff}
  .cmp tr:first-child th:first-child{border-radius:0 10px 0 0} .cmp tr:first-child th:last-child{border-radius:10px 0 0 0}
  .cmp td:first-child,.cmp th:first-child{color:var(--dk);font-weight:700;background:var(--mint)}
  .two .callout{margin-top:0}
  .wfs6{display:grid;grid-template-columns:repeat(3,1fr);grid-template-rows:1fr 1fr;gap:22px 26px;height:calc(100% - 46px)}
  .wf{background:var(--mint);border-radius:14px;padding:20px 22px;position:relative}
  .wf .ah b{display:block;font-size:20px;color:var(--dk)}
  .wf .ah small{display:block;font-size:13.5px;color:var(--mid);text-align:right}
  .wf p{margin:14px 0 0;font-size:17px;line-height:1.6}
  .wf .cnt{position:absolute;left:18px;bottom:14px;font-size:13px;color:var(--gray)}
  .wfs6.seven{grid-template-columns:repeat(4,1fr)}
  .wf.auto{background:var(--dk);color:#fff}.wf.auto .ah b{color:var(--gold)}.wf.auto .ah small{color:#cfe0f2}
  .wfs6.seven .wf{padding:16px 16px}.wfs6.seven .wf .ah b{font-size:17.5px}.wfs6.seven .wf p{font-size:15.5px;margin-top:10px}
  .note-inline{margin-top:16px;text-align:center;font-size:16px;color:var(--gray)}
"""

write_deck(NS, "n8n-diagram.html", "مخطط سير العمل في N8N — السكرتيرة الافتراضية الذكية", N8N_CSS)
