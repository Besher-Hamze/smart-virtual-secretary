# -*- coding: utf-8 -*-
"""
يولّد العرض التقديمي الأكاديمي (12 شريحة) لسكرتيرة مكتب رئيس الجامعة في presentation/index.html
الأيقونات: Font Awesome Free (CC BY 4.0) مضمّنة من presentation/assets/fa-icons.json
الاستخدام: python scripts/build_presentation.py
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICONS = json.load(open(os.path.join(ROOT, "presentation", "assets", "fa-icons.json"), encoding="utf-8"))


def ic(name):
    w, h, p = ICONS[name]
    return f'<svg viewBox="0 0 {w} {h}" aria-hidden="true"><path d="{p}"/></svg>'


def foot(n):
    return f'<div class="pnum">{n}</div>'


SLIDES = []


def slide(body, notes, cls=""):
    SLIDES.append((body, notes, cls))


# =====================================================================================
# 1. الغلاف
# =====================================================================================
slide(f"""
  <div class="emblem"><div class="ring"></div><div class="eico">{ic('user-tie')}</div></div>
  <div class="cv">
    <div class="uni">جامعة إيبلا · مشروع تخرج</div>
    <div class="sub">إدارة المهام والمواعيد باستخدام فهم اللغة الطبيعية ووكلاء الذكاء الاصطناعي</div>
    <h1>السكرتيرة الافتراضية الذكية</h1>
    <div class="lab">إعداد الطلاب</div>
    <div class="nm">هبة الزين<span class="sep">·</span>هبة العسكر</div>
    <div class="lab">بإشراف</div>
    <div class="nm">د. هنادي جاديبا<span class="sep">·</span>د. عبد الباسط حيدر</div>
  </div>""",
      "نرحّب بلجنة التحكيم ونعرّف بالمشروع: السكرتيرة الافتراضية الذكية لمكتب رئيس الجامعة. ليست أداة تساعد السكرتيرة، بل وكيل ذكي يعمل وحده: الرئيس يعطي الأمر بلغة عادية مكتوبة أو منطوقة، فتفهمه وتنفّذه مباشرة. إعداد الطالبتين هبة الزين وهبة العسكر، بإشراف د. هنادي جاديبا ود. عبد الباسط حيدر.",
      "cover")

# =====================================================================================
# 2. محاور العرض
# =====================================================================================
AG = ["مقدمة", "أهداف المشروع", "ميزات المشروع", "المشكلة والحل", "التقنيات المستخدمة",
      "القسم التحليلي", "مخطط الكيانات والعلاقات (ERD)", "مخطط حالات الاستخدام (Use Case)",
      "آلية العمل واختيار الوقت الأنسب", "واجهات النظام"]
items = "".join(f'<div class="ag"><span class="agn">{i + 1:02d}</span><span>{t}</span></div>' for i, t in enumerate(AG))
slide(f"""<h2 class="title">محاور العرض</h2><div class="body"><div class="agenda">{items}</div></div>{foot(2)}""",
      "نستعرض المشروع على عشرة محاور: من المقدمة والأهداف والميزات، مروراً بالمشكلة والحل والتقنيات، ثم القسم التحليلي بمخططيه، وآلية العمل وكيف تختار السكرتيرة الوقت الأنسب، وأخيراً واجهات النظام الفعلية.")

# =====================================================================================
# 3. مقدمة
# =====================================================================================
def comp(icon, t, s):
    return f'<div class="comp"><div class="ci big">{ic(icon)}</div><b>{t}</b><span>{s}</span></div>'


slide(f"""<h2 class="title">مقدمة</h2>
<div class="body"><div class="intro">
  <div class="itext">
    <p>يقضي مكتب رئيس الجامعة جزءاً كبيراً من يومه في التنسيق: جمع العمداء والمدراء في وقت يناسب الجميع، والرد على طلبات المواعيد، وإبلاغ المشاركين بكل تغيير، وفرز الكتب الرسمية الواردة.</p>
    <p>«السكرتيرة الذكية» <b class="hl">وكيل ذكاء اصطناعي</b> مبني على <b class="hl">N8N</b> يعمل وحده: يفهم أمر الرئيس <b class="hl">باللغة العربية الطبيعية</b> وينفّذه فوراً، ويعالج بريد المكتب دون تدخّل أحد، بنموذج لغوي يعمل <b class="hl">محلياً</b> عبر Ollama مع تقنية RAG.</p>
  </div>
  <div class="comps">
    {comp('diagram-project', 'سير العمل الآلي', 'N8N · سبعة سير عمل')}
    {comp('brain', 'النموذج اللغوي', 'Ollama · qwen2.5:7b')}
    {comp('database', 'محرك الجدولة', 'PostgreSQL · التوفر والتفضيلات')}
    {comp('envelope', 'البريد', 'دعوات · تذكيرات · ردود')}
  </div>
</div></div>{foot(3)}""",
      "الفكرة الأساسية أن النظام لا يساعد موظفاً، بل يحل محله في العمل المتكرر. مكوّن من سير عمل آلي في N8N ينظّم كل الخطوات، ونموذج لغوي محلي يفهم الأمر، ومحرك جدولة في قاعدة البيانات يعرف دوام كل شخص وانشغالاته وتفضيلات الرئيس، وبريد يتواصل به مع المشاركين والجهات الخارجية.")

# =====================================================================================
# 4. أهداف المشروع
# =====================================================================================
GOALS = [("comments", "فهم اللغة الطبيعية", "فهم أوامر الرئيس بالفصحى والعامية، كتابةً أو صوتاً"),
         ("robot", "العمل الذاتي", "تنفيذ الأمر من البداية إلى النهاية دون موظف يكمل عنها"),
         ("users", "تنسيق متعدد الأطراف", "إيجاد وقت يناسب الرئيس وكل المشاركين معاً"),
         ("star", "التفضيلات والتعلّم", "حفظ تفضيلات الرئيس وتعلّم الأوقات التي يختارها"),
         ("inbox", "معالجة البريد الوارد", "الرد على طلبات المواعيد من الجهات الخارجية تلقائياً"),
         ("shield-halved", "خصوصية البيانات", "تشغيل النموذج محلياً دون إرسال بيانات الجامعة لأي جهة")]
g = "".join(f'<div class="goal"><div class="ci">{ic(i)}</div><b>{t}</b><p>{d}</p></div>' for i, t, d in GOALS)
slide(f"""<h2 class="title">أهداف المشروع</h2><div class="body"><div class="goals">{g}</div></div>{foot(4)}""",
      "ستة أهداف: فهم الكلام العادي، والعمل الذاتي دون موظف، وتنسيق الاجتماعات بين عدة أطراف، وحفظ تفضيلات الرئيس والتعلم منها، ومعالجة طلبات المواعيد الواردة بالبريد وحدها، والحفاظ على خصوصية البيانات بالتشغيل المحلي.")

# =====================================================================================
# 5. ميزات المشروع
# =====================================================================================
FEAT = [("user-tie", "رئيس الجامعة", ["يأمر بالكلام فيُنفَّذ الأمر فوراً", "«اجمعي العمداء الأسبوع القادم» بجملة واحدة",
                                     "يختار بديلاً بكلمة: «الخيار الثاني»", "تُحفظ تفضيلاته وتُحترم دائماً", "إيجاز صباحي بجدول يومه ومهامه", "يرفع كتاباً رسمياً فيُوجَّه"]),
        ("users", "المشاركون", ["دعوة بالبريد فور الحجز", "إبلاغ بأي تعديل أو إلغاء مع الاعتذار",
                                "تذكير قبل الاجتماع بساعة", "لا اجتماع خارج أيام دوامهم وساعاته", "لا اجتماعين في الوقت نفسه", "إضافتهم وتعديل دوامهم من الواجهة"]),
        ("building", "الجهات الخارجية والإدارية", ["طلب موعد بالبريد يُحجز تلقائياً", "رد رسمي فوري على المرسل",
                                                  "أقرب وقت مناسب إن لم يتوفر المطلوب", "الكتب الرسمية تُوجَّه للجهة المختصة", "ملخص الورقة ونوعها والملف الأصلي", "أرشفة كل طلب وكل ورقة"])]
cols = "".join(f'<div class="fcol"><div class="fh">{ic(i)}<span>{t}</span></div><ul>{"".join(f"<li>{x}</li>" for x in xs)}</ul></div>' for i, t, xs in FEAT)
slide(f"""<h2 class="title">ميزات المشروع</h2>
<div class="body col"><div class="feats">{cols}</div>
<div class="callout"><div class="ci white">{ic('robot')}</div><p><b>تعمل وحدها:</b> تفهم الأمر، وتفحص جداول الجميع، وتختار الوقت الأنسب وتشرح السبب، وتحجز وترسل الدعوات، دون أن تنتظر موافقة أحد.</p></div>
</div>{foot(5)}""",
      "لكل طرف ما يستفيده: الرئيس يأمر بالكلام فيُنفَّذ، والمشاركون تصلهم الدعوات والتذكيرات ولا يُحجز لهم وقت خارج دوامهم أو متعارض، والجهات الخارجية تطلب موعداً بالبريد فتحصل على رد وموعد دون أن يتدخل أحد.")

# =====================================================================================
# 6. المشكلة والحل
# =====================================================================================
PS = [("تنسيق موعد بين عدة أشخاص يحتاج اتصالات كثيرة", "بحث آلي عن وقت مشترك في جداول الجميع"),
      ("المساعد التقليدي يقترح فقط وينتظر موظفاً ينفّذ", "وكيل ذكي يقرر ويحجز ويرسل الدعوات وحده"),
      ("تفضيلات المدير تُنسى أو تُطبَّق يدوياً", "تفضيلات محفوظة وتعلّم من اختيارات الرئيس"),
      ("طلبات المواعيد بالبريد تنتظر من يرد عليها", "قراءة البريد كل 20 ثانية وحجز ورد تلقائي")]
rows = "".join(f'<div class="prob">{ic("triangle-exclamation")}<span>{p}</span></div><div class="arr">{ic("arrow-left-long")}</div>'
               f'<div class="sol"><i>{ic("circle-check")}</i><span>{s}</span></div>' for p, s in PS)
slide(f"""<h2 class="title">المشكلة والحل</h2>
<div class="body"><div class="ps"><div class="psh red">المشكلة</div><div></div><div class="psh grn">الحل</div>{rows}</div></div>{foot(6)}""",
      "كل مشكلة في عمل مكتب الرئيس قابلناها بحل مباشر: البحث الآلي عن وقت مشترك، ووكيل يقرر وينفذ بدل أن يقترح وينتظر، وتفضيلات محفوظة يتعلم منها، ومعالجة ذاتية للبريد الوارد.")

# =====================================================================================
# 7. التقنيات المستخدمة (مخطط)
# =====================================================================================
def tbox(x, y, w, h, icon, t, s, extra=""):
    ex = f'<em>{extra}</em>' if extra else ""
    return (f'<div class="tbox" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
            f'<div class="ci dk sm">{ic(icon)}</div><div><b>{t}</b><span>{s}</span>{ex}</div></div>')


W = 330
XL, XC, XR = 60, 475, 890            # يسار / وسط / يمين
LY = [190, 282, 374, 466]; LH = 84    # صناديق البيانات والذكاء
RY = [190, 300, 410]; RH = 96         # صناديق الإدخال
CY, CH = 268, 192                     # N8N
tech = ""
tech += '<div class="th" style="left:%dpx">البيانات والذكاء الاصطناعي</div>' % XL
tech += '<div class="th" style="left:%dpx">المنسّق</div>' % XC
tech += '<div class="th" style="left:%dpx">قنوات الإدخال</div>' % XR
tech += tbox(XR, RY[0], W, RH, "display", "واجهة الويب", "أوامر · جدول · جهات الاتصال", "HTML · JavaScript")
tech += tbox(XR, RY[1], W, RH, "microphone", "Whisper", "تحويل الكلام إلى نص محلياً", "whisper.cpp · small")
tech += tbox(XR, RY[2], W, RH, "inbox", "بريد المكتب", "طلبات المواعيد الواردة", "Mailpit API")
tech += tbox(XC, CY, W, CH, "diagram-project", "N8N", "منصة أتمتة سير العمل · سبعة سير عمل", "Webhook · Schedule · Postgres · LangChain")
for (icon, t, s, e), y in zip([("database", "PostgreSQL", "البيانات ومحرك الجدولة", "SQL · EXCLUDE · دوال"),
                               ("brain", "Ollama", "نموذج لغوي يعمل محلياً", "qwen2.5:7b"),
                               ("layer-group", "Qdrant", "قاعدة المتجهات لتقنية RAG", "bge-m3 embeddings"),
                               ("envelope", "SMTP", "الدعوات والتذكيرات والردود", "Mailpit")], LY):
    tech += tbox(XL, y, W, LH, icon, t, s, e)
lines = ""
for y in RY:   # الإدخال ← N8N
    lines += f'<line x1="{XR}" y1="{y + RH / 2}" x2="{XC + W + 8}" y2="{CY + CH / 2}" marker-end="url(#ah)"/>'
for y in LY:   # N8N ← البيانات
    lines += f'<line x1="{XC}" y1="{CY + CH / 2}" x2="{XL + W + 8}" y2="{y + LH / 2}" marker-end="url(#ah)"/>'
svg = f'''<svg class="wires" viewBox="0 0 1280 720"><defs><marker id="ah" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#64748B"/></marker></defs>{lines}</svg>'''
slide(f"""<h2 class="title">التقنيات المستخدمة</h2>{svg}{tech}
<div class="callout abs" style="top:574px"><div class="ci dk sm">{ic('terminal')}</div><p>تشغيل الخدمات كلها بأمر واحد عبر ملف <b>start-all.ps1</b>، وجميعها تعمل على الجهاز نفسه دون أي خدمة سحابية</p></div>
{foot(7)}""",
      "ثلاث قنوات إدخال: الواجهة، والصوت عبر Whisper، وبريد المكتب الذي تقرؤه السكرتيرة دورياً. كلها تصل إلى N8N، المنسّق المركزي، الذي يستدعي النموذج اللغوي عبر Ollama للفهم، ويستخدم PostgreSQL للبيانات ولمحرك الجدولة، وQdrant للإجابة عن الأسئلة، ويرسل البريد عبر SMTP.")

# =====================================================================================
# 8. القسم التحليلي
# =====================================================================================
ACT = [("user-tie", "رئيس الجامعة", "يعطي الأوامر بالكلام أو الكتابة، ويحدد تفضيلاته، ويرفع الكتب الرسمية"),
       ("users", "المشاركون", "عمداء ومدراء يستقبلون الدعوات والتعديلات والتذكيرات بالبريد"),
       ("envelope", "الجهات الخارجية", "ترسل طلبات المواعيد بالبريد وتستقبل الرد والموعد")]
NFR = [("robot", "الاستقلالية", "تنفيذ كامل دون موظف، مع شرح سبب كل قرار"),
       ("circle-check", "الموثوقية", "لا يُحجز وقت قبل أن تتحقق قاعدة البيانات منه"),
       ("lock", "الخصوصية", "كل المعالجة على الجهاز المحلي دون خدمات سحابية"),
       ("puzzle-piece", "قابلية التوسع", "قدرة جديدة = فرع جديد في سير عمل N8N")]
a = "".join(f'<div class="actor"><div class="ah"><div class="ci dk">{ic(i)}</div><b>{t}</b></div><p>{d}</p></div>' for i, t, d in ACT)
n = "".join(f'<div class="nfr"><div class="ah"><div class="ci sm">{ic(i)}</div><b>{t}</b></div><p>{d}</p></div>' for i, t, d in NFR)
slide(f"""<h2 class="title">القسم التحليلي</h2>
<div class="body col"><h3 class="sub">الفاعلون في النظام</h3><div class="actors">{a}</div>
<h3 class="sub">المتطلبات غير الوظيفية</h3><div class="nfrs">{n}</div></div>{foot(8)}""",
      "ثلاثة فاعلين: رئيس الجامعة وهو المستخدم الأساسي، والمشاركون من عمداء ومدراء، والجهات الخارجية التي تطلب المواعيد بالبريد. وأهم المتطلبات غير الوظيفية الاستقلالية: النظام ينفّذ وحده ويشرح سبب قراره، مع الموثوقية والخصوصية وقابلية التوسع.")

# =====================================================================================
# 9. مخطط الكيانات والعلاقات
# =====================================================================================
EW, EH = 246, 166
EX = [974, 670, 366, 62]          # الأعمدة من اليمين إلى اليسار
EY = [140, 410]


def ent(c, r, ar, en, lines):
    body = "".join(f"<div>{l}</div>" for l in lines)
    return (f'<div class="ent" style="left:{EX[c]}px;top:{EY[r]}px;width:{EW}px;height:{EH}px">'
            f'<div class="eh"><b>{ar}</b><span>{en}</span></div><div class="eb">{body}</div></div>')


PK = '<i class="pk">PK</i> id'
def FK(x): return f'<i class="fk">FK</i> <i class="fkv">{x}</i>'


erd = ""
erd += ent(0, 0, "جهة الاتصال", "Contact", [PK, FK("department_id"), "name, role, email, groups", "work_days, work_start, is_boss"])
erd += ent(1, 0, "المشاركة", "MeetingParticipant", [FK("meeting_id, contact_id"), "slot (tstzrange)", "active"])
erd += ent(2, 0, "الاجتماع", "Meeting", [PK, "title, location, source", "starts_at, ends_at, status"])
erd += ent(3, 0, "طلب وارد", "InboxRequest", [PK, FK("meeting_id"), "from_name, from_email, subject", "status, reply"])
erd += ent(0, 1, "الجهة الإدارية", "Department", [PK, "code, name, email", "handles"])
erd += ent(1, 1, "الورقة", "Document", [PK, FK("department_id"), "doc_type, title, summary", "routed_at"])
erd += ent(2, 1, "رسالة صادرة", "Reminder", [PK, FK("meeting_id, task_id"), "kind, subject, recipient", "remind_at, sent_at"])
erd += ent(3, 1, "التفضيل", "Preference", [PK, "kind, value", "description, active"])


def hline(cR, cL, r, rl, ll, verb):
    """علاقة أفقية بين عمود يميني cR وعمود يساري cL مع تعددية كل طرف."""
    x1, x2 = EX[cR], EX[cL] + EW
    y = EY[r] + 64
    return (f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}"/>'
            f'<text class="card" x="{x1 - 8}" y="{y - 8}" text-anchor="end">{rl}</text>'
            f'<text class="card" x="{x2 + 8}" y="{y - 8}" text-anchor="start">{ll}</text>'
            f'<text class="verb" x="{(x1 + x2) / 2}" y="{y + 22}" text-anchor="middle">{verb}</text>')


def vline(c, top, bottom, verb):
    x = EX[c] + EW / 2
    y1, y2 = EY[0] + EH, EY[1]
    return (f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2}"/>'
            f'<text class="card" x="{x - 10}" y="{y1 + 22}" text-anchor="end">{top}</text>'
            f'<text class="card" x="{x - 10}" y="{y2 - 10}" text-anchor="end">{bottom}</text>'
            f'<text class="verb" x="{x + 12}" y="{(y1 + y2) / 2 + 5}" text-anchor="start">{verb}</text>')


rel = hline(0, 1, 0, "1", "N", "يشارك")
rel += hline(1, 2, 0, "N", "1", "في")
rel += hline(2, 3, 0, "1", "1", "يُنشئه")
rel += vline(0, "N", "1", "يتبع")
rel += hline(0, 1, 1, "1", "N", "تستلم")
rel += vline(2, "1", "N", "يولّد")
erd_svg = f'<svg class="wires erd" viewBox="0 0 1280 720">{rel}</svg>'
slide(f"""<h2 class="title">مخطط الكيانات والعلاقات (ERD)</h2>{erd_svg}{erd}
<div class="note-abs" style="top:604px">قيد EXCLUDE على جدول المشاركة يمنع اجتماعين متداخلين لأي شخص · سجل الاختيارات (ChoiceLog) يتعلّم منه النظام · المهام وسجل المحادثة مستقلان</div>
{foot(9)}""",
      "قلب التصميم علاقة كثير إلى كثير بين جهات الاتصال والاجتماعات عبر جدول المشاركة، ففي الاجتماع الواحد عدة أشخاص، ولكل شخص عدة اجتماعات. على هذا الجدول قيد استبعاد يمنع تداخل اجتماعين لأي شخص حتى لو وصل الطلبان في اللحظة نفسها. كل اجتماع يولّد رسائل صادرة: دعوات وتذكيرات واعتذارات. والطلب الوارد بالبريد قد يُنشئ اجتماعاً. والتفضيلات وسجل الاختيارات يغذيان خوارزمية اختيار الوقت.")

# =====================================================================================
# 10. مخطط حالات الاستخدام
# =====================================================================================
UW, UH = 232, 40
COLX = {"R": 822, "M": 528, "L": 234}          # بداية (يسار) كل عمود
RIGHT = ["تنظيم اجتماع متعدد الأطراف", "اختيار أحد الأوقات المقترحة", "تعديل أو إلغاء اجتماع", "عرض الجدول والأوقات المشتركة",
         "حفظ التفضيلات", "إدارة المهام والتذكيرات", "طرح سؤال عن المكتب", "رفع كتاب رسمي لتوجيهه", "إعطاء الأمر بالصوت"]
RY0, RSTEP = 214, 49
ry = [RY0 + i * RSTEP for i in range(len(RIGHT))]
uc = ""


def ell(col, y, text, dashed=False, fill=False):
    cls = "uc" + (" dash" if dashed else "") + (" fill" if fill else "")
    return f'<div class="{cls}" style="left:{COLX[col]}px;top:{y - UH / 2}px;width:{UW}px;height:{UH}px">{text}</div>'


for t, y in zip(RIGHT, ry):
    uc += ell("R", y, t)
MID = [(0, "فحص التوفر والتفضيلات", "include"), (2, "اقتراح أوقات بديلة", None),
       (6, "البحث في قاعدة المعرفة (RAG)", "include"), (7, "تصنيف الورقة وتحديد الجهة", "include"),
       (8, "تحويل الكلام إلى نص", "include")]
for i, t, _ in MID:
    uc += ell("M", ry[i], t, dashed=True)
SHARED_Y = ry[4]
uc += f'<div class="uc-cap" style="left:{COLX["M"]}px;top:{SHARED_Y - 50}px;width:{UW}px">مشترك لكل أمر مكتوب أو منطوق</div>'
uc += ell("M", SHARED_Y, "فهم الأمر واستخراج النية", fill=True)
LEFT = [(204, "استلام دعوة الاجتماع"), (252, "استلام التذكير والتعديل"), (340, "طلب موعد بالبريد"),
        (430, "استلام الكتاب الموجّه"), (516, "قراءة البريد والرد عليه"), (564, "إرسال الدعوات والتذكيرات"), (612, "إرسال الإيجاز الصباحي")]
for y, t in LEFT:
    uc += ell("L", y, t)


def actor(x, y, name, icon="person"):
    return f'<div class="uact" style="left:{x - 50}px;top:{y - 44}px">{ic(icon)}<b>{name}</b></div>'


BOSS = (1170, 420); PAR = (112, 230); EXT = (112, 338); DEP = (112, 432); TIM = (112, 566)
uc += (actor(*BOSS, "رئيس الجامعة", "user-tie") + actor(*PAR, "المشاركون", "users") + actor(*EXT, "جهة خارجية", "envelope")
       + actor(*DEP, "جهة إدارية", "building") + actor(*TIM, "المؤقت الزمني", "clock"))
w = ""
for y in ry:                                     # الرئيس ← حالاته
    w += f'<line x1="{BOSS[0] - 26}" y1="{BOSS[1] - 6}" x2="{COLX["R"] + UW}" y2="{y}"/>'
for (ax, ay), ys in [(PAR, [204, 252]), (EXT, [340]), (DEP, [430]), (TIM, [516, 564, 612])]:
    for y in ys:
        w += f'<line x1="{ax + 26}" y1="{ay - 6}" x2="{COLX["L"]}" y2="{y}"/>'
mx = COLX["M"] + UW
for i, t, kind in MID:                           # include: من الحالة الأساسية إلى الحالة المضمّنة
    if kind:
        y = ry[i]
        w += f'<line class="dash" x1="{COLX["R"]}" y1="{y}" x2="{mx + 6}" y2="{y}" marker-end="url(#uh)"/>'
        w += f'<text class="stereo" x="{(COLX["R"] + mx) / 2}" y="{y - 7}" text-anchor="middle">«include»</text>'
cx = COLX["M"] + UW / 2                          # extend: البدائل ← الفحص
w += f'<line class="dash" x1="{cx}" y1="{ry[2] - UH / 2}" x2="{cx}" y2="{ry[0] + UH / 2 + 6}" marker-end="url(#uh)"/>'
w += f'<text class="stereo" x="{cx + 8}" y="{(ry[0] + ry[2]) / 2 + 4}" text-anchor="start">«extend»</text>'
uc_svg = (f'<svg class="wires uc-svg" viewBox="0 0 1280 720"><defs><marker id="uh" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto">'
          f'<path d="M0,0 L10,5 L0,10" fill="none" stroke="#2E7DBA" stroke-width="1.6"/></marker></defs>{w}</svg>')
slide(f"""<h2 class="title">مخطط حالات الاستخدام (Use Case)</h2>
<div class="sysb" style="left:206px;top:146px;width:874px;height:520px"><span>نظام السكرتيرة الذكية</span></div>
{uc_svg}{uc}{foot(10)}""",
      "الفاعل الأساسي رئيس الجامعة على اليمين، وله تسع حالات استخدام. تنظيم الاجتماع يتضمن فحص التوفر والتفضيلات، وقد يمتد الفحص إلى اقتراح أوقات بديلة. وعلى اليسار: المشاركون يستقبلون الدعوات، والجهة الخارجية تطلب موعداً بالبريد، والجهة الإدارية تستلم الكتب، والمؤقت الزمني يشغّل قراءة البريد والإرسال الدوري. وكل أمر يمر بمرحلة فهم الأمر واستخراج النية.")

# =====================================================================================
# 11. آلية العمل واختيار الوقت الأنسب
# =====================================================================================
def pipe(steps):
    out = ""
    for k, (icon, t, s, e) in enumerate(steps):
        if k:
            out += f'<div class="parr">{ic("arrow-left-long")}</div>'
        out += f'<div class="pbox"><div class="ci dk sm">{ic(icon)}</div><div><b>{t}</b><span>{s}</span>{f"<em>{e}</em>" if e else ""}</div></div>'
    return f'<div class="pipe">{out}</div>'


slide(f"""<h2 class="title">آلية العمل واختيار الوقت الأنسب</h2>
<div class="body col">
  <h3 class="sub mid">١. تنفيذ أمر — مثال: «نظّمي اجتماعاً مع عميد الهندسة وعميدة الطب لمدة ساعة هذا الأسبوع»</h3>
  {pipe([("keyboard", "أمر الرئيس", "نص أو صوت أو بريد وارد", "Whisper · Mailpit"), ("brain", "فهم الأمر", "النية والمشاركون والمدة والفترة", "qwen2.5:7b · Ollama"),
         ("magnifying-glass", "البحث عن وقت", "دوام الجميع وانشغالاتهم والتفضيلات", "PostgreSQL"), ("paper-plane", "الحجز والإبلاغ", "حجز + دعوات + تذكيرات + رد", "N8N · SMTP")])}
  <h3 class="sub mid">٢. كيف تختار الوقت الأنسب؟ — تقييم كل وقت ممكن ثم اختيار الأعلى</h3>
  {pipe([("calendar-check", "أوقات ممكنة", "تقاطع دوام كل المشاركين", "كل 30 دقيقة"), ("shield-halved", "استبعاد", "المشغول، وما يخالف تفضيلات الرئيس", "+ فاصل 15 دقيقة"),
         ("star", "تقييم", "الأقرب، الفترة المفضّلة، ما اختاره سابقاً، يوم أخف", "نقاط"), ("circle-check", "القرار", "يحجز الأعلى ويعرض بديلين مع السبب", "")])}
  <div class="callout"><p><b>مبدأ التصميم:</b> النموذج اللغوي يفهم فقط، وقاعدة البيانات تقرر؛ فلا يُحجز وقت قبل التحقق منه، ولا يُجاب عن سؤال من خارج قاعدة المعرفة (RAG).</p></div>
</div>{foot(11)}""",
      "المسار الأول تنفيذ الأمر: يصل الأمر نصاً أو صوتاً أو بريداً، فيستخرج النموذج النية والمشاركين والمدة، ثم تبحث قاعدة البيانات عن وقت، ثم يُحجز الاجتماع وتُرسل الدعوات والتذكيرات. المسار الثاني يشرح اختيار الوقت: نولّد كل الأوقات الممكنة ضمن دوام الجميع، ونستبعد المشغول وما يخالف تفضيلات الرئيس، ثم نعطي نقاطاً للأقرب وللفترة التي يفضلها وللأوقات التي اختارها سابقاً، ونحجز الأعلى مع ذكر السبب وبديلين.")

# =====================================================================================
# 12. واجهات النظام
# =====================================================================================
SHOTS = [("02_meeting.png", "top center", "أمر بتنظيم اجتماع — حجز تلقائي مع السبب والبدائل"),
         ("06_inbox.png", "top center", "بريد وارد عالجته السكرتيرة وحدها وردّت عليه"),
         ("11_contacts.png", "top center", "جهات الاتصال وأيام دوامهم"),
         ("03_n8n_main.png", "center center", "سير العمل الرئيسي في N8N")]
sh = "".join(f'<figure class="scr"><div class="bez"><img src="screens/{f}" alt="{c}" style="object-position:{p}"></div><figcaption>{c}</figcaption></figure>'
             for f, p, c in SHOTS)
slide(f"""<h2 class="title">واجهات النظام</h2><div class="body"><div class="screens">{sh}</div></div>{foot(12)}""",
      "لقطات حقيقية من النظام أثناء التشغيل: أمر بتنظيم اجتماع نُفّذ فوراً مع شرح سبب اختيار الوقت والبدائل، وبريد وارد من جهة خارجية عالجته السكرتيرة وحدها، وصفحة جهات الاتصال، وسير العمل الرئيسي في N8N. وننتقل الآن إلى العرض الحي.")

# =====================================================================================
CSS = r"""
  :root{--dk:#0E2A47;--pr:#1D5C8F;--gold:#F0A43A;--mid:#2E7DBA;--red:#B4533F;--gray:#64748B;--ink:#1E293B;
        --mint:#EEF4FA;--mint2:#D6E4F2;--redbg:#F7EDEA}
  *{box-sizing:border-box}
  html,body{margin:0;height:100%;background:#1b2430;overflow:hidden;font-family:"Dubai","Segoe UI",Tahoma,Arial,sans-serif;color:var(--ink)}
  svg{fill:currentColor}
  #stage{position:fixed;inset:0;display:grid;place-items:center}
  #deck{width:1280px;height:720px;position:relative;transform-origin:center center;box-shadow:0 20px 60px rgba(0,0,0,.35)}
  .slide{position:absolute;inset:0;background:#fff;display:none;overflow:hidden}
  .slide.on{display:block;animation:fade .35s ease}
  @keyframes fade{from{opacity:0}to{opacity:1}}
  .title{position:absolute;top:30px;right:62px;left:62px;margin:0;font-size:43px;font-weight:700;color:var(--dk);line-height:1.45}
  .pnum{position:absolute;left:68px;bottom:26px;font-size:14px;color:var(--gray)}
  .body{position:absolute;top:132px;right:62px;left:62px;bottom:62px}
  .body.col{display:flex;flex-direction:column}
  .hl{color:var(--pr)}
  .ci{width:74px;height:74px;border-radius:50%;background:var(--mint2);color:var(--pr);display:grid;place-items:center;flex:none}
  .ci svg{width:46%;height:46%}
  .ci.big{width:92px;height:92px}
  .ci.sm{width:58px;height:58px}
  .ci.dk{background:var(--pr);color:#fff}
  .ci.white{background:#fff;color:var(--pr);width:64px;height:64px}
  .sub{margin:0 0 14px;font-size:25px;font-weight:700;color:var(--pr)}
  .sub.mid{color:var(--mid);font-size:22px;margin-bottom:14px}

  /* cover */
  .cover{background:var(--dk);color:#fff}
  .emblem{position:absolute;left:100px;top:186px;width:348px;height:348px;border-radius:50%;background:#17406A;display:grid;place-items:center}
  .emblem .ring{position:absolute;inset:39px;border-radius:50%;border:1.6px solid var(--gold)}
  .emblem .eico{width:132px;height:132px;color:var(--gold)}
  .emblem .eico svg{width:100%;height:100%}
  .cv{position:absolute;right:66px;top:0;bottom:0;width:690px;display:flex;flex-direction:column;justify-content:center}
  .cv .uni{font-size:17px;color:#A9C3DE;margin-bottom:10px}
  .cv .sub{font-size:23px;font-weight:400;color:var(--gold);margin:0 0 10px;line-height:1.6}
  .cv h1{font-size:60px;font-weight:700;margin:0 0 34px;line-height:1.35}
  .cv .lab{font-size:17px;font-weight:700;color:var(--gold);margin-bottom:4px}
  .cv .nm{font-size:28px;margin-bottom:26px}
  .cv .sep{margin:0 18px;color:#D3E0EE}

  /* agenda */
  .agenda{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:repeat(5,78px);grid-auto-flow:column;gap:19px 48px;margin-top:22px}
  .ag{background:var(--mint);border-radius:12px;display:flex;align-items:center;gap:24px;padding:0 20px;font-size:25px;color:var(--dk)}
  .agn{width:50px;height:50px;border-radius:50%;background:var(--pr);color:#fff;display:grid;place-items:center;font-size:18px;font-weight:700;flex:none}

  /* intro */
  .intro{display:grid;grid-template-columns:1fr 1fr;gap:46px;height:100%;align-items:center}
  .itext p{font-size:23px;line-height:1.95;margin:0 0 18px}
  .comps{display:grid;grid-template-columns:1fr 1fr;gap:16px}
  .comp{background:var(--mint);border-radius:14px;height:212px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px}
  .comp b{font-size:25px;color:var(--dk);margin-top:8px}
  .comp span{font-size:17px;color:var(--gray)}

  /* goals */
  .goals{display:grid;grid-template-columns:repeat(3,1fr);grid-template-rows:1fr 1fr;gap:26px 32px;height:100%;padding-bottom:6px}
  .goal{background:var(--mint);border-radius:14px;padding:26px 30px}
  .goal b{display:block;font-size:25px;color:var(--dk);margin:16px 0 6px}
  .goal p{margin:0;font-size:18px;line-height:1.65}

  /* features */
  .feats{display:grid;grid-template-columns:repeat(3,1fr);gap:28px;flex:1}
  .fcol{background:var(--mint);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}
  .fh{background:var(--pr);color:#fff;height:92px;display:flex;align-items:center;gap:16px;padding:0 28px;font-size:27px;font-weight:700}
  .fh svg{width:40px;height:40px}
  .fcol ul{margin:0;padding:20px 52px 10px 26px;font-size:19.5px;line-height:2.05}
  .fcol li::marker{color:var(--pr)}
  .callout{margin-top:22px;background:var(--mint2);border-radius:14px;min-height:88px;display:flex;align-items:center;gap:22px;padding:12px 26px}
  .callout p{margin:0;font-size:19.5px;line-height:1.7}
  .callout b{color:var(--dk)}
  .callout.abs{position:absolute;left:62px;right:62px;margin:0;background:var(--mint);min-height:74px}

  /* problem / solution */
  .ps{display:grid;grid-template-columns:1fr 120px 1fr;grid-auto-rows:94px;row-gap:22px;align-items:stretch}
  .psh{font-size:27px;font-weight:700;align-self:end;padding-bottom:2px}
  .psh.red{color:var(--red)} .psh.grn{color:var(--pr)}
  .prob{background:var(--redbg);border:1.6px solid var(--red);border-radius:12px;display:flex;align-items:center;gap:18px;padding:0 24px;font-size:20px}
  .prob svg{width:38px;height:38px;color:var(--red);flex:none}
  .arr{display:grid;place-items:center;color:var(--gray)} .arr svg{width:54px;height:54px}
  .sol{background:var(--mint);border-radius:12px;display:flex;align-items:center;gap:18px;padding:0 24px;font-size:20px;font-weight:700;color:var(--dk)}
  .sol i{width:44px;height:44px;color:var(--pr);flex:none;display:grid} .sol i svg{width:100%;height:100%}
  .ps > .psh:first-child{grid-row:1}
  .ps{grid-template-rows:44px}

  /* tech diagram */
  .wires{position:absolute;inset:0;width:1280px;height:720px;pointer-events:none}
  .wires line{stroke:#64748B;stroke-width:1.6}
  .th{position:absolute;top:142px;width:330px;text-align:center;font-size:24px;font-weight:700;color:var(--pr)}
  .tbox{position:absolute;background:#fff;border:1.6px solid var(--mid);border-radius:12px;display:flex;align-items:center;gap:14px;padding:0 18px}
  .tbox b{display:block;font-size:22px;color:var(--dk);line-height:1.3;direction:ltr;text-align:right}
  .tbox span{display:block;font-size:16px;color:var(--gray);line-height:1.45}
  .tbox em{display:block;font-style:normal;font-size:14px;color:var(--pr);margin-top:2px;direction:ltr;text-align:right;line-height:1.3}

  /* analysis */
  .actors{display:grid;grid-template-columns:repeat(3,1fr);gap:30px;margin-bottom:26px}
  .actor{background:var(--mint);border-radius:14px;padding:22px 28px;min-height:150px}
  .ah{display:flex;align-items:center;gap:16px}
  .actor .ah b{font-size:26px;color:var(--dk)}
  .actor p{margin:12px 0 0;font-size:18.5px;line-height:1.6}
  .nfrs{display:grid;grid-template-columns:repeat(4,1fr);gap:22px;flex:1}
  .nfr{border:1.6px solid var(--mint2);border-radius:14px;padding:18px 22px}
  .nfr .ah b{font-size:22px;color:var(--dk)}
  .nfr p{margin:12px 0 0;font-size:18px;line-height:1.6}

  /* ERD */
  .ent{position:absolute;border:1.6px solid var(--dk);border-radius:10px;overflow:hidden;background:#fff}
  .eh{background:var(--pr);color:#fff;height:44px;display:flex;align-items:center;justify-content:space-between;padding:0 14px}
  .eh b{font-size:21px}.eh span{font-size:14px;opacity:.85}
  .eb{direction:ltr;text-align:left;padding:9px 14px;font-size:15px;line-height:1.65;color:var(--ink)}
  .pk{font-style:normal;font-weight:700;color:var(--dk)}
  .fk{font-style:normal;color:var(--red)} .fkv{font-style:normal;color:var(--red)}
  .erd text.card{fill:var(--red);font-size:17px;font-weight:700;font-family:inherit}
  .erd text.verb{fill:var(--ink);font-size:16px;font-family:inherit}
  .note-abs{position:absolute;left:62px;right:62px;text-align:center;font-size:16px;color:var(--gray)}

  /* use case */
  .sysb{position:absolute;background:var(--mint);border:1.6px solid var(--pr);border-radius:12px}
  .sysb span{position:absolute;top:8px;left:0;right:0;text-align:center;font-size:17px;font-weight:700;color:var(--pr)}
  .uc{position:absolute;border:1.6px solid var(--dk);border-radius:50%;background:#fff;display:grid;place-items:center;font-size:16.5px;color:var(--ink);text-align:center;line-height:1.2}
  .uc.dash{border-style:dashed;border-color:var(--mid)}
  .uc.fill{background:var(--mint2);border-color:var(--pr);font-weight:700;color:var(--dk)}
  .uc-cap{position:absolute;text-align:center;font-size:14px;color:var(--gray)}
  .uact{position:absolute;width:100px;display:flex;flex-direction:column;align-items:center;color:var(--dk)}
  .uact svg{height:62px;width:62px}
  .uact b{font-size:17px;margin-top:2px;white-space:nowrap}
  .uc-svg line{stroke:#94a3b8;stroke-width:1.2}
  .uc-svg line.dash{stroke:var(--mid);stroke-width:1.6;stroke-dasharray:6 5}
  .uc-svg text.stereo{fill:var(--mid);font-size:13px;font-family:inherit}

  /* pipeline */
  .pipe{display:grid;grid-template-columns:1fr 46px 1fr 46px 1fr 46px 1fr;align-items:stretch;margin-bottom:26px}
  .pbox{background:#fff;border:1.6px solid var(--pr);border-radius:12px;height:128px;display:flex;align-items:center;gap:14px;padding:0 16px}
  .pbox em{display:block;font-style:normal;font-size:13.5px;color:var(--pr);margin-top:3px;direction:ltr;text-align:right}
  .pbox b{display:block;font-size:21px;color:var(--dk)}
  .pbox span{display:block;font-size:15px;color:var(--gray);line-height:1.45}
  .parr{display:grid;place-items:center;color:var(--gray)} .parr svg{width:34px;height:34px}
  .body.col .callout{margin-top:auto;background:var(--mint)}
  .body.col .feats + .callout{margin-top:22px;background:var(--mint2)}

  /* screens */
  .screens{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:14px 34px;height:100%}
  .scr{margin:0;display:flex;flex-direction:column;min-height:0}
  .bez{flex:1;min-height:0;background:var(--dk);border-radius:12px;padding:7px;position:relative}
  .bez img{position:absolute;inset:7px;width:calc(100% - 14px);height:calc(100% - 14px);object-fit:cover;border-radius:6px;background:#fff}
  .scr figcaption{text-align:center;font-size:19px;font-weight:700;color:var(--dk);margin-top:6px}

  /* presenter */
  .notes{display:none}
  #notes{position:fixed;left:0;right:0;bottom:0;max-height:32vh;overflow:auto;background:rgba(14,42,71,.97);color:#EEF4FA;padding:14px 26px 20px;
    font-size:18px;line-height:1.85;z-index:10;display:none;border-top:3px solid var(--gold)}
  #notes.show{display:block}
  #notes h4{margin:0 0 4px;font-size:13px;color:var(--gold)}
  #nav{position:fixed;bottom:10px;left:12px;display:flex;gap:6px;z-index:12;opacity:.25;transition:opacity .2s}
  #nav:hover{opacity:1}
  #nav button{background:rgba(255,255,255,.14);border:0;color:#e5eef0;border-radius:8px;min-width:34px;height:30px;cursor:pointer;font-size:14px;font-family:inherit}
  @media print{
    html,body{overflow:visible;background:#fff}
    #stage{position:static;display:block}#deck{transform:none!important;box-shadow:none}
    .slide{position:relative;display:block!important;width:1280px;height:720px;page-break-after:always;animation:none}
    #nav,#notes{display:none!important}
    @page{size:1280px 720px;margin:0}
  }
"""

JS = r"""
  const slides = [...document.querySelectorAll('.slide')];
  const deck = document.getElementById('deck');
  const notes = document.getElementById('notes');
  let i = Math.max(0, Math.min(slides.length - 1, (parseInt(location.hash.slice(1)) || 1) - 1));
  function show(n) {
    i = Math.max(0, Math.min(slides.length - 1, n));
    slides.forEach((s, k) => s.classList.toggle('on', k === i));
    const nt = slides[i].querySelector('.notes');
    notes.innerHTML = '<h4>ملاحظات المتحدث — الشريحة ' + (i + 1) + '</h4>' + (nt ? nt.innerHTML : '');
    history.replaceState(null, '', '#' + (i + 1));
  }
  function fit() { const s = Math.min(innerWidth / 1280, innerHeight / 720) * 0.98; deck.style.transform = `scale(${s})`; }
  function fs() { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen(); }
  addEventListener('resize', fit);
  addEventListener('keydown', e => {
    if (['ArrowLeft', 'PageDown', ' ', 'Enter'].includes(e.key)) { e.preventDefault(); show(i + 1); }
    else if (['ArrowRight', 'PageUp', 'Backspace'].includes(e.key)) { e.preventDefault(); show(i - 1); }
    else if (e.key === 'Home') show(0); else if (e.key === 'End') show(slides.length - 1);
    else if (e.key.toLowerCase() === 'f') fs(); else if (e.key.toLowerCase() === 'n') notes.classList.toggle('show');
  });
  deck.addEventListener('click', () => show(i + 1));
  document.getElementById('prev').onclick = () => show(i - 1);
  document.getElementById('next').onclick = () => show(i + 1);
  document.getElementById('nt').onclick = () => notes.classList.toggle('show');
  document.getElementById('fsb').onclick = fs;
  fit(); show(i);
"""

def write_deck(slides, fname, title, extra_css=""):
    html = ['<!DOCTYPE html>\n<html lang="ar" dir="rtl">\n<head>\n<meta charset="UTF-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{title}</title>\n'
            '<!-- مُولَّد بواسطة scripts/build_presentation.py — الأيقونات: Font Awesome Free (CC BY 4.0) -->\n'
            f'<style>{CSS}{extra_css}</style>\n</head>\n<body>\n<div id="stage"><div id="deck">\n']
    for k, (body, notes, cls) in enumerate(slides, start=1):
        html.append(f'\n<!-- ===== {k} ===== -->\n<section class="slide {cls}">{body}\n<aside class="notes">{notes}</aside>\n</section>\n')
    html.append('\n</div></div>\n<div id="notes"></div>\n'
                '<div id="nav"><button id="prev" title="السابق">→</button><button id="next" title="التالي">←</button>'
                '<button id="nt" title="ملاحظات المتحدث (N)">ملاحظات</button><button id="fsb" title="ملء الشاشة (F)">⛶</button></div>\n'
                f'<script>{JS}</script>\n</body>\n</html>\n')
    out = os.path.join(ROOT, "presentation", fname)
    open(out, "w", encoding="utf-8", newline="\n").write("".join(html))
    print("wrote", out, len(slides), "slides")


write_deck(SLIDES, "index.html", "السكرتيرة الافتراضية الذكية — جامعة إيبلا")

# العرض الثاني: مخطط سير العمل في N8N (يُبنى من ملف مستقل)
exec(open(os.path.join(ROOT, "scripts", "n8n_deck.py"), encoding="utf-8").read())
