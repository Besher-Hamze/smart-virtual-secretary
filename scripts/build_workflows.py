# -*- coding: utf-8 -*-
"""
يولّد ملفات سير العمل (workflows) الخاصة بـ N8N في المجلد workflows/
ثم تُستورد إلى N8N عبر:  n8n import:workflow --separate --input=workflows
"""
import json, os, uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "workflows")
ROOT_FWD = (ROOT[0].upper() + ROOT[1:]).replace("\\", "/")   # مسار المشروع الحالي (يُكتب داخل سير العمل)
os.makedirs(OUT, exist_ok=True)

CRED = {
    "postgres": {"postgres": {"id": "pgSecretary00001", "name": "Secretary DB (PostgreSQL)"}},
    "ollama": {"ollamaApi": {"id": "ollamaLocal00001", "name": "Ollama (local)"}},
    "qdrant": {"qdrantApi": {"id": "qdrantLocal00001", "name": "Qdrant (local)"}},
    "smtp": {"smtp": {"id": "smtpMailpit00001", "name": "Mailpit SMTP (local)"}},
}
MODEL = "qwen2.5:7b"
EMBED = "bge-m3"
COLLECTION = "university_knowledge"
TZ = "Asia/Damascus"
SECRETARY_EMAIL = "president@uni.local"
OFFICE_EMAIL = "office@uni.local"


class WF:
    def __init__(self, wid, name, tags=None):
        self.wid, self.name, self.nodes, self.conn = wid, name, [], {}
        self.tags = tags or []

    def add(self, name, type_, version, params, pos, creds=None, **extra):
        n = {"parameters": params, "id": str(uuid.uuid5(uuid.NAMESPACE_URL, self.wid + name)),
             "name": name, "type": type_, "typeVersion": version, "position": list(pos)}
        if creds:
            n["credentials"] = CRED[creds]
        n.update(extra)
        self.nodes.append(n)
        return name

    def link(self, a, b, out=0, kind="main", inp=0):
        outs = self.conn.setdefault(a, {}).setdefault(kind, [])
        while len(outs) <= out:
            outs.append([])
        outs[out].append({"node": b, "type": kind, "index": inp})

    def note(self, text, pos, w=420, h=160, color=7):
        self.add("ملاحظة " + str(len(self.nodes)), "n8n-nodes-base.stickyNote", 1,
                 {"content": text, "width": w, "height": h, "color": color}, pos)

    def save(self, fname):
        data = {"id": self.wid, "name": self.name, "nodes": self.nodes, "connections": self.conn,
                "active": False, "settings": {"executionOrder": "v1", "timezone": TZ,
                                               "saveManualExecutions": True, "callerPolicy": "workflowsFromSameOwner"},
                "pinData": {}, "tags": []}
        with open(os.path.join(OUT, fname), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print("wrote", fname, len(self.nodes), "nodes")


# ---------------------------------------------------------------- node helpers
def webhook(wf, name, path, method, pos, respond="responseNode"):
    return wf.add(name, "n8n-nodes-base.webhook", 2,
                  {"httpMethod": method, "path": path, "responseMode": respond,
                   "options": {"allowedOrigins": "*"}}, pos, webhookId=str(uuid.uuid5(uuid.NAMESPACE_URL, path)))


def respond_json(wf, name, expr, pos):
    return wf.add(name, "n8n-nodes-base.respondToWebhook", 1.1,
                  {"respondWith": "json", "responseBody": expr,
                   "options": {"responseHeaders": {"entries": [{"name": "Access-Control-Allow-Origin", "value": "*"}]}}}, pos)


def pg(wf, name, sql, params_expr, pos, always=True):
    p = {"operation": "executeQuery", "query": sql, "options": {}}
    if params_expr:
        p["options"]["queryReplacement"] = params_expr
    extra = {"alwaysOutputData": True} if always else {}
    return wf.add(name, "n8n-nodes-base.postgres", 2.6, p, pos, "postgres", **extra)


def code(wf, name, js, pos):
    return wf.add(name, "n8n-nodes-base.code", 2, {"jsCode": js.strip()}, pos)


def ollama_model(wf, name, pos, json_mode, temperature=0.0):
    opts = {"temperature": temperature, "keepAlive": "60m", "numCtx": 4096}
    if json_mode:
        opts["format"] = "json"
    return wf.add(name, "@n8n/n8n-nodes-langchain.lmChatOllama", 1, {"model": MODEL, "options": opts}, pos, "ollama")


def llm_chain(wf, name, text_expr, system, pos):
    return wf.add(name, "@n8n/n8n-nodes-langchain.chainLlm", 1.5,
                  {"promptType": "define", "text": text_expr,
                   "messages": {"messageValues": [{"type": "SystemMessagePromptTemplate", "message": system}]}}, pos,
                  retryOnFail=True, maxTries=3, waitBetweenTries=5000)   # إعادة المحاولة إن انقطع الاتصال بـ Ollama


def embeddings(wf, name, pos):
    return wf.add(name, "@n8n/n8n-nodes-langchain.embeddingsOllama", 1, {"model": EMBED}, pos, "ollama")


def qdrant_load(wf, name, prompt_expr, top_k, pos):
    return wf.add(name, "@n8n/n8n-nodes-langchain.vectorStoreQdrant", 1.1,
                  {"mode": "load", "qdrantCollection": {"__rl": True, "value": COLLECTION, "mode": "id"},
                   "prompt": prompt_expr, "topK": top_k, "options": {}}, pos, "qdrant", alwaysOutputData=True)


def cond(left, op_type, operation, right=None):
    c = {"id": str(uuid.uuid4()), "leftValue": left, "operator": {"type": op_type, "operation": operation}}
    if right is not None:
        c["rightValue"] = right
    else:
        c["operator"]["singleValue"] = True
    return c


def conditions(*cs):
    return {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
            "conditions": list(cs), "combinator": "and"}


def filt(wf, name, left, pos):
    return wf.add(name, "n8n-nodes-base.filter", 2.2, {"conditions": conditions(cond(left, "string", "exists")), "options": {}}, pos)


def if_node(wf, name, c, pos):
    return wf.add(name, "n8n-nodes-base.if", 2.2, {"conditions": conditions(c), "options": {"looseTypeValidation": True}}, pos)


# =====================================================================================
# 1) السكرتيرة: فهم أمر رئيس الجامعة وتنفيذه
# =====================================================================================
SYSTEM_NLU = """أنت وحدة فهم اللغة الطبيعية لسكرتيرة افتراضية تعمل وحدها في مكتب رئيس الجامعة. المتكلم هو رئيس الجامعة نفسه ويعطي أوامره بالفصحى أو العامية. حلّل الرسالة وأرجع كائن JSON واحداً فقط بدون أي شرح.

المفاتيح المطلوبة دائماً:
intent, people, title, date, time, date_from, date_to, duration_min, location, new_date, new_time, option, pref_kind, pref_value, task_title, priority, reminder_text, in_minutes, reply

قيم intent المسموحة:
- schedule_meeting: تنظيم أو حجز اجتماع أو لقاء مع شخص أو أكثر. title موضوع الاجتماع، people أرقام المشاركين.
- cancel_meeting: إلغاء اجتماع موجود.
- reschedule_meeting: تأجيل أو نقل اجتماع موجود. title أو people لتحديده، و new_date و new_time للموعد الجديد.
- list_schedule: السؤال عن الجدول أو الاجتماعات في يوم أو فترة.
- find_free_time: السؤال متى يكون الرئيس أو شخص ما متفرغاً، دون طلب حجز.
- set_preference: تفضيل دائم في المواعيد. pref_kind إحدى القيم: no_before (لا اجتماعات قبل ساعة pref_value)، no_after (لا اجتماعات بعد ساعة pref_value)، free_day (يوم بلا اجتماعات، pref_value رقم اليوم: 0 الأحد، 1 الاثنين، 2 الثلاثاء، 3 الأربعاء، 4 الخميس)، default_duration (مدة الاجتماع الافتراضية بالدقائق)، buffer (دقائق فاصلة بين الاجتماعات)، prefer_morning، prefer_afternoon، note (أي تفضيل آخر).
- list_preferences: عرض التفضيلات المحفوظة.
- remove_preference: إلغاء تفضيل محفوظ، و pref_kind نوعه.
- choose_option: اختيار أحد الأوقات المقترحة سابقاً، و option رقم الخيار.
- add_task: تسجيل مهمة. task_title نصها، و priority إحدى القيم high أو normal أو low.
- list_tasks: عرض المهام.
- complete_task: إنهاء مهمة، و task_title نصها.
- set_reminder: طلب تذكير. reminder_text نصه، و in_minutes للمدة النسبية (بعد ربع ساعة تعني 15، بعد ساعتين تعني 120)، أو date و time لوقت محدد.
- list_reminders: عرض التذكيرات.
- question: سؤال عن الجامعة أو المكتب أو الإجراءات أو الكليات أو المجالس.
- smalltalk: تحية أو شكر، وضع في reply رداً قصيراً لطيفاً بالعربية.

قواعد الاستخراج:
- people مصفوفة أرقام من قائمة جهات الاتصال حسب الاسم أو المنصب أو الكلمات الدالة.
- date و new_date و date_from و date_to بصيغة YYYY-MM-DD وتؤخذ من التقويم المرفق فقط. للفترات مثل «الأسبوع القادم» استخدم date_from و date_to.
- time و new_time بصيغة HH:MM بنظام 24 ساعة. كلمات العصر والمساء وبعد الظهر تعني إضافة 12 ساعة.
- duration_min بالدقائق: ساعة تعني 60، ساعتان 120، نصف ساعة 30، ربع ساعة 15.
- إذا كانت الرسالة تكملة لطلب سابق فاستخدم آخر تبادل في المحادثة لإكمال الحقول.
- أي معلومة غير مذكورة قيمتها null. لا تخترع أسماء أو أوقات."""

JS_PREPARE = r"""
// يجهّز السياق للنموذج اللغوي: جهات الاتصال + تقويم الأيام القادمة + آخر تبادل في المحادثة
const body = $('استقبال الطلب').first().json.body || {};
const text = String(body.text || '').trim();
const { contacts, prefs, last_turn } = $input.first().json;
const DAYS = ['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت'];
const now = DateTime.now().setZone('Asia/Damascus');
const cal = [];
for (let i = 0; i < 14; i++) {
  const d = now.plus({ days: i });
  const tag = i === 0 ? ' (اليوم)' : i === 1 ? ' (غداً / بكرا)' : i === 2 ? ' (بعد غد / بعد بكرا)' : i >= 7 ? ' (الأسبوع الذي بعده)' : '';
  const off = (d.weekday === 5 || d.weekday === 6) ? ' عطلة' : '';
  cal.push(`${DAYS[d.weekday % 7]} ${d.toISODate()}${tag}${off}`);
}
const people = (contacts || []).filter(c => !c.boss)
  .map(c => `${c.id}: ${c.name} - ${c.role} (${c.keywords})${c.groups ? ' [' + c.groups + ']' : ''}`).join('\n');
let history = '';
if (last_turn) history = `آخر تبادل في المحادثة:\nالرئيس: ${last_turn.user_text}\nالسكرتيرة: ${String(last_turn.reply || '').slice(0, 300)}\n\n`;
const prompt = `جهات الاتصال:\n${people}\n\nالتقويم:\n${cal.join('\n')}\nالساعة الآن: ${now.toFormat('HH:mm')}\n\n${history}رسالة رئيس الجامعة: ${text}`;
return [{ json: { text, session_id: body.session_id || 'default', channel: body.channel || 'text', started: Date.now(),
  today: now.toISODate(), now_iso: now.toISO(), contacts: contacts || [], prefs: prefs || [], last_turn, prompt } }];
"""

JS_NORMALIZE = r"""
// يتحقق من مخرجات النموذج ويطبّعها: النية، المشاركون، التواريخ والأوقات والمدة، التفضيلات، والحقول الناقصة
const ctx = $('تجهيز السياق والتقويم').first().json;
const inp = $input.first().json;
const raw = typeof inp.text === 'string' ? inp.text : JSON.stringify(inp.text ?? inp);
let x = inp.intent ? inp : (typeof inp.text === 'object' && inp.text ? inp.text : {});
if (!x.intent) { try { x = JSON.parse(raw); } catch (e) { const m = raw.match(/\{[\s\S]*\}/); try { x = m ? JSON.parse(m[0]) : {}; } catch (e2) { x = {}; } } }

const AR = '٠١٢٣٤٥٦٧٨٩';
const deAr = s => String(s).replace(/[٠-٩]/g, d => AR.indexOf(d));
const T = deAr(ctx.text);
const now = DateTime.fromISO(ctx.now_iso, { zone: 'Asia/Damascus' });
const today = ctx.today;
const clean = v => {
  if (v === undefined || v === null) return null;
  if (typeof v === 'string') { const t = deAr(v).trim(); return (t === '' || /^(null|none|undefined)$/i.test(t)) ? null : t; }
  return v;
};
const KEYS = ['intent','people','title','date','time','date_from','date_to','duration_min','location','new_date','new_time','option',
  'pref_kind','pref_value','task_title','priority','reminder_text','in_minutes','reply'];
let f = {}; for (const k of KEYS) f[k] = clean(x[k]);
const INTENTS = ['schedule_meeting','cancel_meeting','reschedule_meeting','list_schedule','find_free_time','set_preference','list_preferences',
  'remove_preference','choose_option','add_task','list_tasks','complete_task','set_reminder','list_reminders','question','smalltalk'];
if (!INTENTS.includes(f.intent)) f.intent = 'unknown';

// ---------- اختيار أحد الخيارات المقترحة سابقاً («الخيار الثاني»)
const last = ctx.last_turn;
const proposal = last && last.extracted && last.extracted.pending ? last.extracted.pending : null;
if (proposal && (proposal.options || []).length && T.length <= 40) {
  for (const [re, n] of [[/(الأول|الاول|^\s*1\s*$|رقم 1|الخيار 1)/, 1], [/(الثاني|التاني|^\s*2\s*$|رقم 2|الخيار 2)/, 2], [/(الثالث|التالت|^\s*3\s*$|رقم 3|الخيار 3)/, 3]])
    if (re.test(T)) { f.intent = 'choose_option'; f.option = n; break; }
}

// ---------- عبارات المجاملة القصيرة ليست أوامر
if (T.length <= 30 && f.intent !== 'choose_option'
    && /^\s*(شكرا|شكراً|مشكورة|مشكور|يعطيك العافية|تسلمي|تسلم|الله يعطيك|مرحبا|مرحباً|أهلا|أهلاً|اهلا|صباح الخير|مساء الخير|السلام عليكم|تمام|ممتاز|أحسنت|رائع|ok|okay)\s*[!.،؟]*\s*\S{0,12}\s*$/i.test(T)) f.intent = 'smalltalk';

// ---------- تصحيح النية في الحالات الملتبسة: السؤال ليس أمراً بالحجز
const IMPERATIVE = /(نظّمي|نظمي|احجزي|احجز|رتّبي|رتبي|اجمعي|حدّدي|حددي|اعملي|ضعي|خلّي|خلي)/;
const ASK_WHEN = /^\s*(متى|إيمتى|ايمتى|امتى|إمتى|شو الأوقات|ما الأوقات|ما هي الأوقات|وين في وقت|هل في وقت|هل يوجد وقت|في وقت)/;
if (f.intent === 'schedule_meeting' && !IMPERATIVE.test(T) && (ASK_WHEN.test(T) || /(فاضي|فاضية|متفرغ|متفرغين|فراغ)/.test(T))) f.intent = 'find_free_time';
const ASK_INFO = /^\s*(كيف|كيفية|ما هي|ما هو|ماهي|ماهو|شو هي|شو هو|ما طريقة|ما الإجراءات|ما إجراءات|أين|وين|من هو|من هي|مين|لمن|إلى من|الى من)/;
const ASK_EVENT = /^\s*(متى|إيمتى|ايمتى|امتى|إمتى)\s+(يعقد|يُعقد|ينعقد|تعقد|تُعقد|يجتمع|تجتمع|يبدأ|تبدأ|ينتهي|تنتهي|موعد|بداية|نهاية)/;
if (['schedule_meeting', 'find_free_time', 'set_preference', 'list_schedule', 'unknown', 'smalltalk'].includes(f.intent) && !IMPERATIVE.test(T)
    && !/(جدولي|جدول اليوم|جدول بكرا|اجتماعاتي|مواعيدي|مهامي|تفضيلاتي|تذكيراتي|عندي|لدي|لديّ)/.test(T)
    && ((ASK_INFO.test(T) && !ASK_WHEN.test(T)) || ASK_EVENT.test(T))) f.intent = 'question';

// ---------- التواريخ: تفسير حتمي للتعابير الشائعة
const DAYN = [['الأحد','الاحد'], ['الاثنين','الإثنين','الاتنين','التنين'], ['الثلاثاء','الثلاثا','التلاتا','التلاتاء'],
  ['الأربعاء','الاربعاء','الأربعا','الاربعا'], ['الخميس'], ['الجمعة','الجمعه'], ['السبت']];
const sundayOf = d => d.minus({ days: d.weekday % 7 });
const nextWeek = /(الأسبوع|الاسبوع)\s*(الجاي|القادم|المقبل|اللي بعدو)|بعد أسبوع|بعد اسبوع/.test(T);
const dateFromText = t => {
  const found = [];
  if (/بعد\s*(بكرا|بكرة|بكره|غد|غداً|غدا)/.test(t)) found.push(now.plus({ days: 2 }));
  else if (/(بكرا|بكرة|بكره|غداً|غدا|الغد)/.test(t)) found.push(now.plus({ days: 1 }));
  if (/اليوم/.test(t) && !/نفس\s*(ال)?يوم|ذات\s*(ال)?يوم/.test(t)) found.push(now);   // «لنفس اليوم» تعني يوم الاجتماع نفسه
  DAYN.forEach((names, dow) => {
    if (names.some(n => t.includes(n))) {
      let diff = (dow - (now.weekday % 7) + 7) % 7; if (diff === 0) diff = 7; if (nextWeek && diff < 7) diff += 7;
      found.push(now.plus({ days: diff }));
    }
  });
  return found.length === 1 ? found[0].toISODate() : null;
};
const rangeFromText = t => {
  if (nextWeek) { const s = sundayOf(now).plus({ days: 7 }); return [s.toISODate(), s.plus({ days: 4 }).toISODate()]; }
  if (/(هذا الأسبوع|هذا الاسبوع|هالأسبوع|هالاسبوع|خلال الأسبوع)/.test(t)) {
    const e = sundayOf(now).plus({ days: 4 });
    return e.toISODate() >= today ? [today, e.toISODate()] : [today, sundayOf(now).plus({ days: 11 }).toISODate()];
  }
  return null;
};
const textDate = dateFromText(T);
const textRange = rangeFromText(T);
// لا نقبل تاريخاً أو وقتاً لم يُذكر في الكلام (حماية من هلوسة النموذج)
const hasDate = textDate !== null || textRange !== null || /\d{1,2}\s*[\/\-.]\s*\d{1,2}|\d{4}-\d{2}-\d{2}|تاريخ/.test(T);
const hasTime = /\d{1,2}(?!\s*(دقيقة|دقائق|ساعة|ساعات|د\b))|الظهر|العصر|المسا|الصبح|صباح|مساء|ونص|وربع|الساعة\s+(واحدة|ثنتين|تنتين|ثلاث|تلات|أربع|اربع|خمس|ست|سبع|ثمان|تمان|تسع|عشر|حدعش|طنعش)/.test(T);
const isDate = d => typeof d === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(d);
for (const k of ['date', 'new_date', 'date_from', 'date_to']) if (!isDate(f[k]) || !hasDate) f[k] = null;
const normTime = t => {
  if (t === null || t === undefined) return null;
  const m = String(t).match(/(\d{1,2})(?:[:.](\d{1,2}))?/); if (!m) return null;
  let h = +m[1], mi = +(m[2] || 0);
  if (h >= 1 && h <= 7 && !/(صباح|الصبح|صبح|فجر)/.test(T)) h += 12;      // في الدوام: «الساعة 2» تعني 2 ظهراً
  if (h > 23 || mi > 59) return null;
  return String(h).padStart(2, '0') + ':' + String(mi).padStart(2, '0');
};
f.time = hasTime ? normTime(f.time) : null;
f.new_time = hasTime ? normTime(f.new_time) : null;
if (textDate && !['reschedule_meeting'].includes(f.intent)) f.date = textDate;

// ---------- المدة
const durFromText = t => {
  if (/ساعتين|ساعتان/.test(t)) return 120;
  if (/ساعة\s*و\s*(نص|نصف)/.test(t)) return 90;
  if (/(نص|نصف)\s*ساعة/.test(t)) return 30;
  if (/ربع\s*ساعة/.test(t)) return 15;
  const m = t.match(/(\d+)\s*(دقيقة|دقائق|د\b)/); if (m) return +m[1];
  if (/(لمدة|مدته|مدتها|مدة)\s*ساعة/.test(t)) return 60;
  return null;
};
const prefVal = k => { const p = (ctx.prefs || []).find(p => p.kind === k); return p ? p.value : null; };
let minutes = parseInt(f.duration_min, 10);
if (!(minutes >= 10 && minutes <= 480)) minutes = durFromText(T) || parseInt(prefVal('default_duration'), 10) || 60;

// ---------- المشاركون: من أرقام النموذج + الكلمات الدالة + المجموعات (العمداء، مجلس الجامعة)
const contacts = ctx.contacts || [];
const norm = s => String(s || '').replace(/[أإآ]/g, 'ا').replace(/ة/g, 'ه').replace(/ى/g, 'ي');
const NT = norm(T);
let ids = (Array.isArray(f.people) ? f.people : []).map(Number).filter(n => contacts.some(c => c.id === n && !c.boss));
const PEOPLE_INTENTS = ['schedule_meeting', 'find_free_time', 'cancel_meeting', 'reschedule_meeting', 'list_schedule'];
if (PEOPLE_INTENTS.includes(f.intent)) {
  for (const c of contacts) {
    if (c.boss) continue;
    const keys = String(c.keywords || '').split('،').map(s => norm(s.trim())).filter(s => s.length > 2);
    const nm = norm(c.name.replace(/^(د\.|أ\.)\s*/, ''));
    if (keys.some(k => NT.includes(k)) || NT.includes(nm)) ids.push(c.id);
  }
  if (/(العمداء|عمداء)/.test(T)) contacts.filter(c => String(c.groups).includes('العمداء')).forEach(c => ids.push(c.id));
  if (/مجلس الجامعة/.test(T)) contacts.filter(c => String(c.groups).includes('مجلس الجامعة')).forEach(c => ids.push(c.id));
}
ids = [...new Set(ids)];
let names = ids.map(i => (contacts.find(c => c.id === i) || {}).name).filter(Boolean);

const iso = (d, t) => `${d}T${t}:00+03:00`;
const plusDays = n => now.plus({ days: n }).toISODate();
const out = { intent: f.intent, f, people: ids, names, minutes, missing: [], reply: f.reply || null };
const need = (c, label) => { if (c) out.missing.push(label); };

// ---------- دمج طلب سابق ناقص
const pend = last && last.intent === 'clarify' && last.extracted && last.extracted.pending_intent ? last.extracted : null;
if (pend && (f.intent === pend.pending_intent || ['unknown', 'smalltalk'].includes(f.intent))) {
  const p = pend.fields || {};
  for (const k of KEYS) if ((f[k] === null || f[k] === undefined) && p[k] !== undefined) f[k] = p[k];
  f.intent = out.intent = pend.pending_intent;
  if (!ids.length && Array.isArray(pend.people_ids)) { ids = pend.people_ids; out.people = ids;
    names = out.names = ids.map(i => (contacts.find(c => c.id === i) || {}).name).filter(Boolean); }
  if (pend.minutes && !durFromText(T)) out.minutes = minutes = pend.minutes;
}

// ---------- التفضيلات
const PREF_KINDS = ['no_before', 'no_after', 'free_day', 'default_duration', 'buffer', 'prefer_morning', 'prefer_afternoon', 'note'];
const detectPref = t => {
  if (/(بين الاجتماعات|فاصل|استراحة بين)/.test(t)) return 'buffer';
  if (/(مدة|مدته|مدتها).*(افتراضي|عادةً|دائماً|دايماً)|(الاجتماعات|اجتماعاتي).*(تكون|لمدة)/.test(t)) return 'default_duration';
  if (/(بلا|بدون|بدي|خالي|فاضي).*(اجتماع).*(يوم)|(يوم).*(بلا|بدون).*(اجتماع)/.test(t) || (DAYN.some(n => n.some(d => t.includes(d))) && /(بلا|بدون|ما بدي|لا أريد|لا اريد)/.test(t))) return 'free_day';
  if (/قبل/.test(t) && /\d|الساعة/.test(t)) return 'no_before';
  if (/بعد/.test(t) && /\d|الساعة/.test(t)) return 'no_after';
  if (/(الصبح|صباحاً|صباحا|الصباحية)/.test(t)) return 'prefer_morning';
  if (/(بعد الظهر|العصر|المسائية)/.test(t)) return 'prefer_afternoon';
  return null;
};
const DAYS = ['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت'];
const prefDesc = (k, v) => ({
  no_before: `لا اجتماعات قبل الساعة ${v}`, no_after: `لا اجتماعات بعد الساعة ${v}`, free_day: `يوم ${DAYS[+v]} بلا اجتماعات`,
  default_duration: `مدة الاجتماع الافتراضية ${v} دقيقة`, buffer: `ترك ${v} دقيقة على الأقل بين الاجتماعات`,
  prefer_morning: 'تفضيل الاجتماعات الصباحية', prefer_afternoon: 'تفضيل الاجتماعات بعد الظهر', note: ctx.text })[k];

switch (f.intent) {
  case 'schedule_meeting': {
    need(!ids.length && !f.title, 'مع من الاجتماع أو موضوعه');
    out.title = f.title || (names.length ? 'اجتماع مع ' + names.join(' و') : 'اجتماع');
    out.location = f.location || null;
    out.auto = !/(اقترح|اقترحي|خيارات|شو الأوقات|ما الأوقات|متى يمكن|متى ممكن)/.test(T);
    let d = f.date;
    if (!d && f.time) d = (iso(today, f.time) > now.toISO()) ? today : plusDays(1);
    if (d && f.time) out.start = iso(d, f.time);
    const r = d ? [d, d] : (textRange || (isDate(f.date_from) ? [f.date_from, f.date_to || f.date_from] : [today, plusDays(7)]));
    out.from = r[0]; out.to = r[1];
    break;
  }
  case 'find_free_time': {
    const r = f.date ? [f.date, f.date] : (textRange || (isDate(f.date_from) ? [f.date_from, f.date_to || f.date_from] : [today, plusDays(7)]));
    out.from = r[0]; out.to = r[1];
    break;
  }
  case 'cancel_meeting':
    out.find = { query: f.title, date: f.date, people: ids };
    need(!f.title && !ids.length && !f.date, 'أي اجتماع تقصد');
    break;
  case 'reschedule_meeting': {
    if (!f.new_date && !f.new_time) { f.new_date = f.date; f.new_time = f.time; f.date = null; f.time = null; }
    if (!f.new_date && textDate) f.new_date = textDate;
    out.find = { query: f.title, date: f.date, people: ids };
    need(!f.title && !ids.length && !f.date, 'أي اجتماع تقصد');
    need(!f.new_date && !f.new_time, 'الموعد الجديد');
    break;
  }
  case 'list_schedule': {
    const r = f.date ? [f.date, f.date] : (textRange || (isDate(f.date_from) ? [f.date_from, f.date_to || f.date_from] : [today, today]));
    out.from = r[0]; out.to = r[1]; out.who = ids.length === 1 ? ids[0] : null;
    break;
  }
  case 'choose_option': {
    const n = parseInt(f.option, 10);
    const opt = proposal && proposal.options ? proposal.options[n - 1] : null;
    if (!opt) { out.intent = 'unknown'; out.reply = 'لا توجد خيارات مقترحة حالياً لأختار منها. اطلب تنظيم اجتماع وسأقترح عليك الأوقات.'; break; }
    out.choice = { meeting_id: proposal.meeting_id || null, title: proposal.title, people: proposal.people || [], minutes: proposal.minutes,
                   location: proposal.location || null, start: opt.start, rank: n };
    break;
  }
  case 'set_preference': {
    let k = PREF_KINDS.includes(f.pref_kind) ? f.pref_kind : null;
    const det = detectPref(T);
    if (!k || (det && det !== k && ['no_before', 'no_after', 'free_day', 'buffer', 'default_duration'].includes(det))) k = det || k || 'note';
    let v = null;
    if (k === 'no_before' || k === 'no_after') v = normTime(f.pref_value || f.time || (T.match(/\d{1,2}(:\d{2})?/) || [null])[0]);
    if (k === 'free_day') { const i = DAYN.findIndex(n => n.some(d => T.includes(d))); v = i >= 0 ? i : (/^\d$/.test(String(f.pref_value)) ? +f.pref_value : null); }
    if (k === 'default_duration' || k === 'buffer') v = durFromText(T) || parseInt(f.pref_value, 10) || null;
    if (['no_before', 'no_after', 'free_day', 'default_duration', 'buffer'].includes(k) && (v === null || Number.isNaN(v))) { k = 'note'; v = null; }
    out.pref = { kind: k, value: v === null ? null : String(v), description: prefDesc(k, v) };
    break;
  }
  case 'remove_preference': {
    const k = PREF_KINDS.includes(f.pref_kind) ? f.pref_kind : detectPref(T);
    out.pref = { kind: k || '', query: ctx.text };
    break;
  }
  case 'add_task':
    need(!f.task_title, 'نص المهمة');
    if (!['high', 'normal', 'low'].includes(f.priority)) f.priority = /(عاجل|ضروري|مهم جدا|أولوية عالية|اولوية عالية)/.test(T) ? 'high' : 'normal';
    if (f.date) out.due_at = iso(f.date, f.time || '09:00');
    break;
  case 'complete_task':
    need(!f.task_title, 'اسم المهمة'); break;
  case 'set_reminder': {
    if (!f.reminder_text) f.reminder_text = ctx.text.replace(/^(ذكري?ني|ذكّريني|ذكرني|فكريني)\s*/, '');
    const n = parseInt(f.in_minutes, 10);
    if (n > 0) out.remind_at = now.plus({ minutes: n }).toISO();
    else if (f.time) {
      let dt = DateTime.fromISO(iso(f.date || today, f.time)).setZone('Asia/Damascus');
      if (!f.date && dt < now) dt = dt.plus({ days: 1 });
      out.remind_at = dt.toISO();
    }
    need(!out.remind_at, 'وقت التذكير');
    break;
  }
}

if (out.missing.length) {
  const what = { schedule_meeting: 'تنظيم الاجتماع', cancel_meeting: 'إلغاء الاجتماع', reschedule_meeting: 'نقل الاجتماع',
    add_task: 'تسجيل المهمة', complete_task: 'إنهاء المهمة', set_reminder: 'ضبط التذكير' }[f.intent];
  out.reply = `حتى أكمل ${what} أحتاج إلى معرفة: ${out.missing.join('، ')}.`;
  out.pending_intent = f.intent; out.intent = 'clarify';
}
if (out.intent === 'unknown' && !out.reply)
  out.reply = 'لم أفهم الطلب تماماً. أستطيع تنظيم الاجتماعات ونقلها وإلغاءها، وعرض جدولك وأوقات فراغك، وحفظ تفضيلاتك، وتسجيل المهام والتذكيرات، والإجابة عن أسئلة الجامعة.';
if (out.intent === 'smalltalk' && !out.reply) out.reply = 'أهلاً بك! كيف أستطيع المساعدة؟';

out.extracted = { intent: f.intent, people: names.length ? names.join('، ') : null, title: out.title || f.title || null,
  date: f.date, time: f.time, range: out.from && out.from !== out.to ? `${out.from} → ${out.to}` : null,
  minutes: ['schedule_meeting', 'find_free_time'].includes(f.intent) ? minutes : null,
  new_date: f.new_date, new_time: f.new_time, option: out.choice ? out.choice.rank : null,
  preference: out.pref && out.pref.description ? out.pref.description : null,
  task_title: f.task_title, reminder_text: f.intent === 'set_reminder' ? f.reminder_text : null,
  remind_at: out.remind_at ? DateTime.fromISO(out.remind_at).setZone('Asia/Damascus').toFormat('yyyy-MM-dd HH:mm') : null };
if (out.intent === 'clarify') Object.assign(out.extracted, { pending_intent: out.pending_intent, fields: f, people_ids: ids, minutes });
out.extracted.people_list = ids;
out.focus_date = f.new_date || f.date || out.from || null;
return [{ json: out }];
"""

SQL_CONTEXT = """SELECT
  (SELECT json_agg(json_build_object('id', id, 'name', name, 'role', role, 'keywords', keywords, 'groups', groups,
          'boss', is_boss, 'email', email) ORDER BY id) FROM contacts WHERE active) AS contacts,
  (SELECT json_agg(json_build_object('kind', kind, 'value', value, 'description', description) ORDER BY id DESC)
     FROM preferences WHERE active) AS prefs,
  (SELECT row_to_json(c) FROM (
      SELECT user_text, reply, intent, extracted FROM chat_log
      WHERE session_id = $1 AND created_at > now() - interval '30 minutes'
      ORDER BY id DESC LIMIT 1) c) AS last_turn;"""

SQL_PLAN = """-- فحص الوقت المطلوب (إن وُجد) واقتراح أفضل ثلاثة أوقات يتفرغ فيها الجميع حسب تفضيلات الرئيس
SELECT CASE WHEN $3::timestamptz IS NOT NULL THEN check_meeting($1::int[], $3::timestamptz, $2::int) END AS chk,
       suggest_slots($1::int[], $2::int, $4::date, $5::date, 3) AS options;"""

JS_DECIDE = r"""
// يقرر: الوقت المطلوب متاح ← نحجزه | لم يُحدَّد وقت ← نحجز الأنسب تلقائياً | غير ذلك ← نقترح البدائل
const n = $('التحقق وتطبيع البيانات').first().json;
const r = $input.first().json;
const options = r.options || [];
let d = { book: false, start: null, mode: options.length ? 'propose' : 'none' };
if (n.start) d = (r.chk && r.chk.ok) ? { book: true, start: n.start, mode: 'exact' } : { book: false, start: null, mode: 'exact_conflict' };
else if (options.length && n.auto) d = { book: true, start: options[0].start, mode: 'auto' };
return [{ json: { ...d, chk: r.chk || null, options, title: n.title, people: n.people, names: n.names, minutes: n.minutes, location: n.location || null } }];
"""

SQL_BOOK = """-- الحجز: الاجتماع + المشاركون (القيد يمنع التداخل) + دعوات بالبريد + تذكيرات
SELECT book_meeting($1, $2::int[], $3::timestamptz, $4::int, $5, 'chat', $6) AS r;"""
SQL_CANCEL = "SELECT cancel_meeting(find_meeting($1, $2::date, $3::int[])) AS r;"
SQL_RESCHEDULE = "SELECT reschedule_meeting(find_meeting($1, $2::date, $3::int[]), $4::date, $5::time) AS r;"
SQL_LIST = """SELECT m.id, to_char(m.starts_at, 'YYYY-MM-DD') AS day, to_char(m.starts_at, 'HH24:MI') AS hm, to_char(m.ends_at, 'HH24:MI') AS end_hm,
       m.title, m.location, m.source,
       (SELECT string_agg(c.name, '، ' ORDER BY c.id) FROM meeting_participants mp JOIN contacts c ON c.id = mp.contact_id
         WHERE mp.meeting_id = m.id AND NOT c.is_boss) AS people
FROM meetings m
WHERE m.status = 'scheduled' AND m.starts_at::date BETWEEN $1::date AND $2::date
  AND EXISTS (SELECT 1 FROM meeting_participants mp WHERE mp.meeting_id = m.id AND mp.active AND mp.contact_id = COALESCE($3::int, boss_id()))
ORDER BY m.starts_at LIMIT 40;"""
SQL_FREE = "SELECT suggest_slots($1::int[], $2::int, $3::date, $4::date, 5) AS options;"
SQL_CHOICE = """-- اعتماد الخيار: نقل الاجتماع المحجوز إليه أو حجزه، وتسجيل الاختيار ليتعلم النظام أوقات الرئيس المفضلة
SELECT apply_choice($1::int, $2, $3::int[], $4::timestamptz, $5::int, $6, $7::int, $8) AS r;"""
SQL_PREF_SET = """-- حفظ تفضيل جديد (يحل محل التفضيل القديم من النوع نفسه)
WITH off AS (
  UPDATE preferences SET active = false
  WHERE active AND ((kind = $1 AND $1 NOT IN ('free_day', 'note'))
                 OR ($1 = 'prefer_morning' AND kind = 'prefer_afternoon') OR ($1 = 'prefer_afternoon' AND kind = 'prefer_morning'))
  RETURNING id)
INSERT INTO preferences (kind, value, description, source_text) VALUES ($1, $2, $3, $4)
RETURNING id, kind, value, description, (SELECT count(*) FROM off) AS replaced;"""
SQL_PREF_LIST = "SELECT id, kind, value, description, to_char(created_at, 'YYYY-MM-DD') AS since FROM preferences WHERE active ORDER BY id;"
SQL_PREF_DEL = """UPDATE preferences SET active = false
WHERE active AND ((NULLIF($1, '') IS NOT NULL AND kind = $1) OR (NULLIF($1, '') IS NULL AND word_score(description, $2) >= 0.5))
RETURNING id, description;"""
BOSS_MAIL = "president@uni.local"
SQL_ADD_TASK = """WITH t AS (
  INSERT INTO tasks (title, priority, due_at, source_text) VALUES ($1, $2, $3::timestamptz, $4) RETURNING *
), r AS (
  INSERT INTO reminders (kind, subject, message, remind_at, recipient, recipient_name, task_id)
  SELECT 'reminder', 'تذكير بمهمة: ' || t.title, 'حان موعد المهمة: ' || t.title, t.due_at, $5, 'رئيس الجامعة', t.id
  FROM t WHERE t.due_at IS NOT NULL AND t.due_at > now() RETURNING id
)
SELECT t.id, t.title, t.priority, to_char(t.due_at, 'YYYY-MM-DD HH24:MI') AS due, (SELECT count(*) FROM r) AS reminders FROM t;"""
SQL_LIST_TASKS = """SELECT id, title, priority, to_char(due_at, 'YYYY-MM-DD HH24:MI') AS due
FROM tasks WHERE status = 'open' ORDER BY (priority = 'high') DESC, due_at NULLS LAST, id LIMIT 30;"""
SQL_DONE_TASK = """UPDATE tasks SET status = 'done'
WHERE id = (SELECT id FROM tasks WHERE status = 'open'
              AND (arnorm(title) LIKE '%' || arnorm($1) || '%' OR word_score(title, $1) >= 0.5)
            ORDER BY word_score(title, $1) DESC, id LIMIT 1)
RETURNING id, title;"""
SQL_REMINDER = """INSERT INTO reminders (kind, subject, message, remind_at, recipient, recipient_name)
VALUES ('reminder', 'تذكير: ' || $1, $1, $2::timestamptz, $3, 'رئيس الجامعة')
RETURNING id, to_char(remind_at, 'YYYY-MM-DD') AS day, to_char(remind_at, 'HH24:MI') AS hm;"""
SQL_LIST_REM = """SELECT id, message, to_char(remind_at, 'YYYY-MM-DD') AS day, to_char(remind_at, 'HH24:MI') AS hm
FROM reminders WHERE sent_at IS NULL AND kind = 'reminder' AND recipient = $1 ORDER BY remind_at LIMIT 20;"""
SQL_LOG = """INSERT INTO chat_log (session_id, user_text, intent, extracted, reply, duration_ms)
VALUES ($1, $2, $3, $4::jsonb, $5, $6) RETURNING id;"""

JS_RAG_PROMPT = r"""
// RAG: دمج المقاطع المسترجعة من Qdrant مع سؤال الرئيس
const q = $('تجهيز السياق والتقويم').first().json.text;
const chunks = $input.all().map(i => i.json).filter(j => j.document && j.document.pageContent);
const context = chunks.map((c, i) => `[${i + 1}] ${c.document.pageContent}`).join('\n\n');
const sources = chunks.map(c => `${(c.document.metadata || {}).source || 'kb'} (${(c.score ?? 0).toFixed(2)})`);
const prompt = `المعلومات المسترجعة من قاعدة معرفة الجامعة:\n${context || 'لا توجد معلومات.'}\n\nالسؤال: ${q}\n\nأجب بالعربية بإيجاز ودقة اعتماداً على المعلومات أعلاه فقط. إذا لم تجد الجواب فيها فقل إن المعلومة غير متوفرة لديك.`;
return [{ json: { prompt, sources } }];
"""

SYSTEM_QA = "أنت السكرتيرة الافتراضية في مكتب رئيس الجامعة. تجيبين عن الأسئلة بالعربية بجمل قصيرة وواضحة، بالاعتماد فقط على المعلومات المسترجعة المعطاة."

JS_FORMAT = r"""
// صياغة الرد النهائي بالعربية حسب النية ونتيجة التنفيذ
const n = JSON.parse(JSON.stringify($('التحقق وتطبيع البيانات').first().json));
const ctx = $('تجهيز السياق والتقويم').first().json;
const rows = $input.all().map(i => i.json).filter(j => j && Object.keys(j).length);
const DAYS = ['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت'];
const run = name => { try { return $(name).first().json; } catch (e) { return null; } };
const dayName = d => { const dt = DateTime.fromISO(String(d).slice(0, 10)); return `${DAYS[dt.weekday % 7]} ${dt.toFormat('d/M')}`; };
const t12 = hm => { if (!hm) return ''; let [h, m] = hm.split(':').map(Number); const p = h < 12 ? 'صباحاً' : (h < 17 ? 'ظهراً' : 'مساءً');
  if (h > 12) h -= 12; if (h === 0) h = 12; return `${h}:${String(m).padStart(2, '0')} ${p}`; };
const dayRel = d => d === ctx.today ? 'اليوم' : dayName(d);
const optLine = (o, i) => `${i + 1}) ${dayName(o.day)} الساعة ${t12(o.hm)}`;
const probLine = p => p.who ? `${p.who}: ${p.detail}` : p.detail;
const f = n.f || {};
let reply = n.reply || '';
let pending = null;

switch (n.intent) {
  case 'schedule_meeting': {
    const d = run('اختيار الوقت الأنسب') || {};
    const b = (rows.find(x => x.r) || {}).r;
    const opts = d.options || [];
    const who = (d.names || []).length ? ` مع ${d.names.join('، ')}` : '';
    if (b && b.ok) {
      reply = `✅ حجزتُ «${b.title}»${who} يوم ${dayName(b.day)} من ${t12(b.hm)} إلى ${t12(b.end_hm)}، في ${b.location}.`;
      if (d.mode === 'auto' && opts[0]) reply += `\n💡 اخترتُ هذا الوقت لأنه الأنسب: ${opts[0].reasons.join('، ')}.`;
      if (b.invited) reply += `\n📨 أرسلتُ الدعوات بالبريد إلى ${b.invited} ${b.invited > 2 ? 'مشاركين' : 'مشارك'}، وسأذكّر الجميع قبل الموعد.`;
      const alt = d.mode === 'auto' ? opts.slice(1) : [];
      if (alt.length) reply += `\nبدائل متاحة: ${alt.map((o, i) => optLine(o, i + 1)).join(' · ')}. قل «الخيار الثاني» مثلاً لأنقله.`;
      pending = { meeting_id: b.meeting_id, title: d.title, people: d.people, minutes: d.minutes, location: d.location, options: opts };
    } else if (b && !b.ok) {
      reply = '⚠️ تعذّر الحجز لأن أحد المشاركين انشغل في الوقت نفسه للتو. اطلب مرة أخرى لأقترح وقتاً آخر.';
    } else if (d.mode === 'exact_conflict') {
      reply = `⚠️ الوقت المطلوب غير مناسب:\n• ${(d.chk.problems || []).map(probLine).join('\n• ')}`;
      reply += opts.length ? `\nأنسب الأوقات التي يتفرغ فيها الجميع:\n${opts.map(optLine).join('\n')}\nأي خيار أعتمد؟` : '\nولم أجد وقتاً مشتركاً خلال الفترة القريبة.';
      pending = { meeting_id: null, title: d.title, people: d.people, minutes: d.minutes, location: d.location, options: opts };
    } else if (d.mode === 'propose') {
      reply = `📋 أنسب الأوقات لـ«${d.title}»${who} (${d.minutes} دقيقة):\n${opts.map((o, i) => `${optLine(o, i)} — ${o.reasons.join('، ')}`).join('\n')}\nأي خيار أعتمد؟`;
      pending = { meeting_id: null, title: d.title, people: d.people, minutes: d.minutes, location: d.location, options: opts };
    } else {
      reply = `لم أجد وقتاً يتفرغ فيه الجميع${who} خلال الفترة المطلوبة. هل أبحث في الأسبوع الذي بعده؟`;
    }
    n.focus_date = b && b.ok ? b.day : (opts[0] ? opts[0].day : n.focus_date);
    break;
  }
  case 'choose_option': {
    const r = (rows[0] || {}).r || {};
    if (r.ok) { reply = `✅ اعتمدتُ الخيار ${n.choice.rank}: «${r.title}» يوم ${dayName(r.day)} الساعة ${t12(r.hm)}.\n📨 أبلغتُ المشاركين بالموعد. وسأتذكّر أنك تفضّل هذا الوقت.`; n.focus_date = r.day; }
    else reply = '⚠️ لم يعد هذا الوقت متاحاً. اطلب تنظيم الاجتماع من جديد لأقترح أوقاتاً أخرى.';
    break;
  }
  case 'cancel_meeting': {
    const r = (rows[0] || {}).r || {};
    reply = r.ok ? `🗑️ ألغيتُ «${r.title}» (${dayName(r.day)} الساعة ${t12(r.hm)})${r.participants ? `، وأرسلتُ اعتذاراً إلى: ${r.participants}` : ''}.`
                 : 'لم أجد اجتماعاً قادماً بهذا الوصف.';
    if (r.ok) n.focus_date = r.day;
    break;
  }
  case 'reschedule_meeting': {
    const r = (rows[0] || {}).r || {};
    if (r.ok) {
      reply = `🔁 نقلتُ «${r.title}» من ${dayName(r.old_day)} ${t12(r.old_hm)} إلى ${dayName(r.day)} الساعة ${t12(r.hm)}، وأبلغتُ المشاركين.`;
      if ((r.warnings || []).length) reply += `\nℹ️ تنبيه: ${r.warnings.join('، ')}.`;
      n.focus_date = r.day;
    } else if (r.reason === 'not_found') reply = 'لم أجد اجتماعاً قادماً بهذا الوصف.';
    else if (r.reason === 'conflict') {
      reply = `⚠️ لا يمكن نقل «${r.title}» إلى هذا الوقت:\n• ${(r.problems || []).map(probLine).join('\n• ')}`;
      if ((r.options || []).length) { reply += `\nأقرب الأوقات المناسبة:\n${r.options.map(optLine).join('\n')}\nأي خيار أعتمد؟`;
        pending = { meeting_id: r.meeting_id, title: r.title, people: [], minutes: null, location: null, options: r.options }; }
    } else reply = 'تعذّر نقل الاجتماع.';
    break;
  }
  case 'list_schedule': {
    const list = rows.filter(x => x.hm);
    const range = n.from === n.to ? dayRel(n.from) : `من ${dayName(n.from)} إلى ${dayName(n.to)}`;
    const whose = n.who ? `جدول ${n.names[0]}` : 'جدولك';
    if (!list.length) reply = `📅 ${whose} ${range}: لا توجد اجتماعات.`;
    else reply = `📅 ${whose} ${range} (${list.length}):\n` + list.map((m, i) =>
      `${i + 1}. ${n.from === n.to ? '' : dayName(m.day) + ' '}${t12(m.hm)}–${t12(m.end_hm)} · ${m.title}${m.people ? ' — مع ' + m.people : ''}`).join('\n');
    break;
  }
  case 'find_free_time': {
    const opts = (rows[0] || {}).options || [];
    const who = n.names.length ? `أنت و${n.names.join(' و')}` : 'أنت';
    reply = opts.length ? `🕒 أوقات يتفرغ فيها ${who} (${n.minutes} دقيقة):\n${opts.map(optLine).join('\n')}\nقل «نظّمي اجتماعاً…» أو اختر رقماً لأحجزه.`
                        : `لا أجد وقت فراغ مشتركاً ل${who} في هذه الفترة.`;
    if (opts.length) pending = { meeting_id: null, title: n.names.length ? 'اجتماع مع ' + n.names.join(' و') : 'وقت محجوز', people: n.people, minutes: n.minutes, location: null, options: opts };
    break;
  }
  case 'set_preference': {
    const r = rows.find(x => x.id) || {};
    reply = `⭐ حفظتُ تفضيلك: ${r.description}.${Number(r.replaced) ? ' (حلّ محل تفضيل سابق من النوع نفسه)' : ''}\nسأراعيه في كل اقتراح وحجز، وفي الطلبات التي تصل بالبريد.`;
    break;
  }
  case 'list_preferences': {
    const list = rows.filter(x => x.description);
    reply = list.length ? `⭐ تفضيلاتك المحفوظة:\n${list.map((p, i) => `${i + 1}. ${p.description}`).join('\n')}` : 'لا توجد تفضيلات محفوظة بعد.';
    break;
  }
  case 'remove_preference': {
    const list = rows.filter(x => x.description);
    reply = list.length ? `🗑️ ألغيتُ: ${list.map(p => p.description).join('، ')}.` : 'لم أجد تفضيلاً بهذا الوصف.';
    break;
  }
  case 'add_task': {
    const t = rows.find(x => x.id) || {};
    reply = `📝 سجّلتُ المهمة: «${t.title}»${t.priority === 'high' ? ' (أولوية عالية)' : ''}${t.due ? `، موعدها ${dayName(t.due.slice(0, 10))} ${t12(t.due.slice(11))}` : ''}.`
            + (Number(t.reminders) ? '\n🔔 سأذكّرك في وقتها.' : '');
    break;
  }
  case 'list_tasks': {
    const list = rows.filter(x => x.title);
    reply = list.length ? `📋 مهامك المفتوحة (${list.length}):\n` + list.map((t, i) => `${i + 1}. ${t.title}${t.priority === 'high' ? ' 🔴' : ''}${t.due ? ' — ' + t.due : ''}`).join('\n')
                        : 'لا توجد مهام مفتوحة 👌';
    break;
  }
  case 'complete_task': {
    const t = rows.find(x => x.id);
    reply = t ? `✔️ علّمتُ المهمة «${t.title}» كمنجزة.` : `لم أجد مهمة مفتوحة باسم «${f.task_title}».`;
    break;
  }
  case 'set_reminder': {
    const r = rows.find(x => x.id) || {};
    reply = `🔔 سأذكّرك بـ«${f.reminder_text}» ${r.day === ctx.today ? 'اليوم' : 'يوم ' + dayName(r.day)} الساعة ${t12(r.hm)} بالبريد.`;
    break;
  }
  case 'list_reminders': {
    const list = rows.filter(x => x.message);
    reply = list.length ? `🔔 تذكيراتك القادمة:\n` + list.map((r, i) => `${i + 1}. ${dayRel(r.day)} ${t12(r.hm)} — ${r.message}`).join('\n') : 'لا توجد تذكيرات قادمة.';
    break;
  }
  case 'question': {
    reply = String((rows[0] || {}).text || '').trim() || 'المعلومة غير متوفرة لدي.';
    const rag = run('بناء سياق RAG');
    if (rag) n.extracted.rag_sources = rag.sources;
    break;
  }
}
if (pending) n.extracted.pending = pending;
const ms = Date.now() - ctx.started;
return [{ json: { reply, intent: n.intent, extracted: n.extracted, ms, focus_date: n.focus_date || null,
  session_id: ctx.session_id, text: ctx.text } }];
"""


def build_assistant():
    wf = WF("wfAssistant00001", "1. السكرتيرة - فهم أمر الرئيس وتنفيذه")
    X, Y = 0, 700
    webhook(wf, "استقبال الطلب", "assistant", "POST", (X, Y))
    pg(wf, "جلب جهات الاتصال والتفضيلات والسياق", SQL_CONTEXT, "={{ [ $json.body.session_id || 'default' ] }}", (X + 220, Y))
    code(wf, "تجهيز السياق والتقويم", JS_PREPARE, (X + 440, Y))
    llm_chain(wf, "فهم الطلب واستخراج النية", "={{ $json.prompt }}", SYSTEM_NLU, (X + 660, Y))
    ollama_model(wf, "Ollama qwen2.5 (JSON)", (X + 660, Y + 220), json_mode=True)
    code(wf, "التحقق وتطبيع البيانات", JS_NORMALIZE, (X + 1000, Y))

    routes = [("schedule_meeting", "تنظيم اجتماع"), ("cancel_meeting", "إلغاء اجتماع"), ("reschedule_meeting", "نقل اجتماع"),
              ("list_schedule", "عرض الجدول"), ("find_free_time", "أوقات الفراغ"), ("choose_option", "اعتماد خيار"),
              ("set_preference", "حفظ تفضيل"), ("list_preferences", "عرض التفضيلات"), ("remove_preference", "إلغاء تفضيل"),
              ("add_task", "إضافة مهمة"), ("list_tasks", "عرض المهام"), ("complete_task", "إنهاء مهمة"),
              ("set_reminder", "ضبط تذكير"), ("list_reminders", "عرض التذكيرات"), ("question", "سؤال (RAG)")]
    rules = [{"conditions": conditions(cond("={{ $json.intent }}", "string", "equals", k)), "renameOutput": True, "outputKey": label}
             for k, label in routes]
    wf.add("توجيه حسب النية", "n8n-nodes-base.switch", 3.2,
           {"rules": {"values": rules}, "options": {"fallbackOutput": "extra", "renameFallbackOutput": "رد مباشر"}}, (X + 1220, Y))

    BX = X + 1520
    fmt = "صياغة الرد"
    ry = [Y - 1000 + i * 125 for i in range(16)]
    N = "$('التحقق وتطبيع البيانات').item.json"
    # 0 تنظيم اجتماع: فحص واقتراح ← قرار ← حجز
    pg(wf, "فحص التوفر واقتراح الأوقات", SQL_PLAN, "={{ [ $json.people, $json.minutes, $json.start || null, $json.from, $json.to ] }}", (BX, ry[0]))
    code(wf, "اختيار الوقت الأنسب", JS_DECIDE, (BX + 220, ry[0]))
    if_node(wf, "هل نحجز؟", cond("={{ $json.book }}", "boolean", "true"), (BX + 440, ry[0]))
    pg(wf, "حجز الاجتماع وإرسال الدعوات", SQL_BOOK,
       "={{ [ $json.title, $json.people, $json.start, $json.minutes, $json.location, $('تجهيز السياق والتقويم').item.json.text ] }}",
       (BX + 660, ry[0] - 60), always=False)
    wf.link("توجيه حسب النية", "فحص التوفر واقتراح الأوقات", 0)
    wf.link("فحص التوفر واقتراح الأوقات", "اختيار الوقت الأنسب")
    wf.link("اختيار الوقت الأنسب", "هل نحجز؟")
    wf.link("هل نحجز؟", "حجز الاجتماع وإرسال الدعوات", 0)
    wf.link("هل نحجز؟", fmt, 1)
    wf.link("حجز الاجتماع وإرسال الدعوات", fmt)
    simple = [
        ("إلغاء الاجتماع وإشعار المشاركين", SQL_CANCEL, "={{ [ $json.find.query, $json.find.date, $json.find.people ] }}"),
        ("نقل الاجتماع وإشعار المشاركين", SQL_RESCHEDULE, "={{ [ $json.find.query, $json.find.date, $json.find.people, $json.f.new_date, $json.f.new_time ] }}"),
        ("جلب الجدول", SQL_LIST, "={{ [ $json.from, $json.to, $json.who ] }}"),
        ("البحث عن أوقات الفراغ", SQL_FREE, "={{ [ $json.people, $json.minutes, $json.from, $json.to ] }}"),
        ("اعتماد الخيار المختار", SQL_CHOICE, "={{ [ $json.choice.meeting_id, $json.choice.title, $json.choice.people, $json.choice.start, $json.choice.minutes || 60, $json.choice.location, $json.choice.rank, $('تجهيز السياق والتقويم').item.json.text ] }}"),
        ("حفظ التفضيل", SQL_PREF_SET, "={{ [ $json.pref.kind, $json.pref.value, $json.pref.description, $('تجهيز السياق والتقويم').item.json.text ] }}"),
        ("جلب التفضيلات", SQL_PREF_LIST, None),
        ("إلغاء التفضيل", SQL_PREF_DEL, "={{ [ $json.pref.kind, $json.pref.query ] }}"),
        ("حفظ المهمة", SQL_ADD_TASK, "={{ [ $json.f.task_title, $json.f.priority, $json.due_at || null, $('تجهيز السياق والتقويم').item.json.text, '" + BOSS_MAIL + "' ] }}"),
        ("جلب المهام", SQL_LIST_TASKS, None),
        ("إنهاء المهمة", SQL_DONE_TASK, "={{ [ $json.f.task_title ] }}"),
        ("حفظ التذكير", SQL_REMINDER, "={{ [ $json.f.reminder_text, $json.remind_at, '" + BOSS_MAIL + "' ] }}"),
        ("جلب التذكيرات", SQL_LIST_REM, "={{ [ '" + BOSS_MAIL + "' ] }}"),
    ]
    for i, (nm, sql, prm) in enumerate(simple, start=1):
        pg(wf, nm, sql, prm, (BX, ry[i]))
        wf.link("توجيه حسب النية", nm, i)
        wf.link(nm, fmt)
    qi = len(routes) - 1
    qdrant_load(wf, "استرجاع من قاعدة المعرفة (Qdrant)", "={{ $('تجهيز السياق والتقويم').item.json.text }}", 4, (BX, ry[qi]))
    embeddings(wf, "Embeddings bge-m3", (BX, ry[qi] + 200))
    wf.link("Embeddings bge-m3", "استرجاع من قاعدة المعرفة (Qdrant)", kind="ai_embedding")
    code(wf, "بناء سياق RAG", JS_RAG_PROMPT, (BX + 300, ry[qi]))
    llm_chain(wf, "توليد الإجابة", "={{ $json.prompt }}", SYSTEM_QA, (BX + 520, ry[qi]))
    ollama_model(wf, "Ollama qwen2.5 (نص)", (BX + 520, ry[qi] + 200), json_mode=False, temperature=0.2)
    wf.link("توجيه حسب النية", "استرجاع من قاعدة المعرفة (Qdrant)", qi)
    wf.link("استرجاع من قاعدة المعرفة (Qdrant)", "بناء سياق RAG")
    wf.link("بناء سياق RAG", "توليد الإجابة")
    wf.link("Ollama qwen2.5 (نص)", "توليد الإجابة", kind="ai_languageModel")
    wf.link("توليد الإجابة", fmt)
    wf.link("توجيه حسب النية", fmt, len(routes))

    code(wf, fmt, JS_FORMAT, (BX + 1000, Y))
    pg(wf, "حفظ سجل المحادثة", SQL_LOG,
       "={{ [ $json.session_id, $json.text, $json.intent, JSON.stringify($json.extracted), $json.reply, $json.ms ] }}", (BX + 1220, Y), always=False)
    respond_json(wf, "إرسال الرد", "={{ $('صياغة الرد').item.json }}", (BX + 1440, Y))

    wf.link("استقبال الطلب", "جلب جهات الاتصال والتفضيلات والسياق")
    wf.link("جلب جهات الاتصال والتفضيلات والسياق", "تجهيز السياق والتقويم")
    wf.link("تجهيز السياق والتقويم", "فهم الطلب واستخراج النية")
    wf.link("Ollama qwen2.5 (JSON)", "فهم الطلب واستخراج النية", kind="ai_languageModel")
    wf.link("فهم الطلب واستخراج النية", "التحقق وتطبيع البيانات")
    wf.link("التحقق وتطبيع البيانات", "توجيه حسب النية")
    wf.link(fmt, "حفظ سجل المحادثة")
    wf.link("حفظ سجل المحادثة", "إرسال الرد")

    wf.note("## 🧠 فهم أمر رئيس الجامعة\nيستقبل الأمر مكتوباً أو منطوقاً، ويجهّز جهات الاتصال والتقويم، ثم يستخرج النموذج المحلي **النية والمشاركين والتاريخ والوقت والمدة** بصيغة JSON.",
            (X - 20, Y - 230), w=1000, h=170, color=5)
    wf.note("## ⚙️ التنفيذ دون تدخل أحد\nتنظيم الاجتماعات: فحص توفر **كل المشاركين** واختيار **الوقت الأنسب** حسب تفضيلات الرئيس، ثم الحجز وإرسال الدعوات. وكذلك النقل والإلغاء والتفضيلات والمهام والتذكيرات والأسئلة (RAG).",
            (BX - 40, ry[0] - 260), w=1000, h=170, color=4)
    wf.save("01_assistant.json")


# =====================================================================================
# 2) البريد الصادر (دعوات، تذكيرات، إلغاء، تعديل) + الإيجاز الصباحي للرئيس
# =====================================================================================
SQL_DUE = """-- يحجز الرسائل المستحقة ويعلّمها كمُرسلة في الخطوة نفسها (لا تُرسل مرتين)
UPDATE reminders SET sent_at = now()
WHERE id IN (SELECT id FROM reminders WHERE sent_at IS NULL AND remind_at <= now() ORDER BY remind_at LIMIT 30 FOR UPDATE SKIP LOCKED)
RETURNING id, kind, subject, message, recipient, COALESCE(recipient_name, '') AS recipient_name,
          to_char(remind_at, 'YYYY-MM-DD HH24:MI') AS at;"""

SQL_BRIEFING = """-- الإيجاز الصباحي: اجتماعات اليوم + المهام المفتوحة + ما عالجته السكرتيرة وحدها منذ أمس
SELECT c.email, c.name,
  COALESCE((SELECT json_agg(json_build_object('hm', to_char(m.starts_at, 'HH24:MI'), 'end_hm', to_char(m.ends_at, 'HH24:MI'), 'title', m.title,
          'people', (SELECT string_agg(x.name, '، ') FROM meeting_participants mp2 JOIN contacts x ON x.id = mp2.contact_id
                     WHERE mp2.meeting_id = m.id AND NOT x.is_boss)) ORDER BY m.starts_at)
     FROM meetings m JOIN meeting_participants mp ON mp.meeting_id = m.id
    WHERE mp.contact_id = c.id AND mp.active AND m.status = 'scheduled' AND m.starts_at::date = current_date), '[]') AS meetings,
  COALESCE((SELECT json_agg(t.title ORDER BY (t.priority = 'high') DESC, t.id) FROM tasks t WHERE t.status = 'open'), '[]') AS tasks,
  COALESCE((SELECT json_agg(json_build_object('from', r.from_name, 'subject', r.subject, 'status', r.status))
     FROM inbox_requests r WHERE r.created_at > now() - interval '24 hours'), '[]') AS inbox
FROM contacts c WHERE c.is_boss;"""

FOOTER = '<hr><p style="color:#999;font-size:12px">مكتب رئيس الجامعة · أُرسلت تلقائياً من السكرتيرة الافتراضية عبر N8N</p></div>'

MAIL_HTML = """=<div dir="rtl" style="font-family:Tahoma,Arial;font-size:15px">
<p style="color:#666">إلى: {{ $json.recipient_name || $json.recipient }}</p>
<h2 style="color:#1D5C8F">{{ $json.kind === 'invitation' ? '📅' : $json.kind === 'cancellation' ? '🗑️' : $json.kind === 'update' ? '🔁' : '🔔' }} {{ $json.subject }}</h2>
<p style="font-size:16px;line-height:1.8">{{ $json.message }}</p>
""" + FOOTER

BRIEF_HTML = """=<div dir="rtl" style="font-family:Tahoma,Arial;font-size:15px">
<h2 style="color:#1D5C8F">☀️ صباح الخير — إيجاز اليوم</h2>
<h3>📅 اجتماعات اليوم ({{ $json.meetings.length }})</h3>
<table cellpadding="7" style="border-collapse:collapse">{{ $json.meetings.map(m => '<tr><td style="border-bottom:1px solid #eee"><b>' + m.hm + '–' + m.end_hm + '</b></td><td style="border-bottom:1px solid #eee">' + m.title + (m.people ? ' — ' + m.people : '') + '</td></tr>').join('') || '<tr><td>لا اجتماعات اليوم</td></tr>' }}</table>
<h3>📋 مهام مفتوحة ({{ $json.tasks.length }})</h3>
<ul>{{ $json.tasks.map(t => '<li>' + t + '</li>').join('') || '<li>لا مهام مفتوحة</li>' }}</ul>
<h3>📨 طلبات وصلت بالبريد وعالجتها السكرتيرة ({{ $json.inbox.length }})</h3>
<ul>{{ $json.inbox.map(r => '<li>' + r.from + ': ' + r.subject + (r.status === 'booked' ? ' ✅ حُدّد موعد' : '') + '</li>').join('') || '<li>لا طلبات جديدة</li>' }}</ul>
""" + FOOTER


def email(wf, name, to, subject, html, pos, attach=None, sender="السكرتيرة الافتراضية - مكتب رئيس الجامعة <office@uni.local>"):
    opts = {"appendAttribution": False}
    if attach:
        opts["attachments"] = attach
    return wf.add(name, "n8n-nodes-base.emailSend", 2.1,
                  {"fromEmail": sender, "toEmail": to, "subject": subject,
                   "emailFormat": "html", "html": html, "options": opts}, pos, "smtp")


def build_reminders():
    wf = WF("wfReminders00001", "2. البريد الصادر والإيجاز الصباحي")
    wf.add("كل دقيقة", "n8n-nodes-base.scheduleTrigger", 1.2,
           {"rule": {"interval": [{"field": "minutes", "minutesInterval": 1}]}}, (0, 300))
    pg(wf, "جلب الرسائل المستحقة", SQL_DUE, None, (220, 300), always=False)
    filt(wf, "توجد رسالة؟", "={{ $json.id }}", (440, 300))
    email(wf, "إرسال البريد", "={{ $json.recipient }}", "={{ $json.subject }}", MAIL_HTML, (660, 300))
    wf.link("كل دقيقة", "جلب الرسائل المستحقة")
    wf.link("جلب الرسائل المستحقة", "توجد رسالة؟")
    wf.link("توجد رسالة؟", "إرسال البريد")

    wf.add("كل صباح 7:30", "n8n-nodes-base.scheduleTrigger", 1.2,
           {"rule": {"interval": [{"field": "days", "daysInterval": 1, "triggerAtHour": 7, "triggerAtMinute": 30}]}}, (0, 560))
    webhook(wf, "إيجاز عند الطلب", "briefing", "GET", (0, 760), respond="lastNode")
    pg(wf, "تجهيز إيجاز اليوم", SQL_BRIEFING, None, (220, 640), always=False)
    email(wf, "إرسال الإيجاز للرئيس", "={{ $json.email }}", "=☀️ إيجاز اليوم: {{ $json.meetings.length }} اجتماعات و{{ $json.tasks.length }} مهام", BRIEF_HTML, (440, 640))
    wf.link("كل صباح 7:30", "تجهيز إيجاز اليوم")
    wf.link("إيجاز عند الطلب", "تجهيز إيجاز اليوم")
    wf.link("تجهيز إيجاز اليوم", "إرسال الإيجاز للرئيس")
    wf.note("## 📨 البريد الصادر\nكل دقيقة يرسل ما حان وقته: **دعوات** الاجتماعات، و**التذكيرات**، وإشعارات **الإلغاء والتعديل**. وكل صباح يرسل لرئيس الجامعة **إيجاز اليوم**: الاجتماعات والمهام والطلبات التي عالجتها السكرتيرة وحدها.",
            (-20, 40), w=760, h=200, color=6)
    wf.save("02_reminders.json")


# =====================================================================================
# 3) قراءة الأوراق وتوجيهها
# =====================================================================================
SYSTEM_DOC = """أنت موظف أرشيف في مكتب رئيس الجامعة. تقرأ نص ورقة واردة وتحدد محتواها والقسم المسؤول عنها في الجامعة. أرجع كائن JSON واحداً فقط بالمفاتيح:
doc_type, title, summary, person_name, department_code, urgency

- doc_type: نوع الورقة بالعربية (مثل: كتاب رسمي، طلب طالب، فاتورة، طلب إجازة، دعوة مؤتمر، مذكرة تفاهم، شكوى...).
- title: عنوان قصير للورقة.
- summary: ملخص من جملة أو جملتين بالعربية.
- person_name: اسم الشخص المعني بالورقة (طالب أو موظف أو مرسل) إن وُجد وإلا null.
- department_code: رمز القسم من القائمة المعطاة فقط، ويُختار حسب نوع الورقة وموضوعها وليس حسب القسم الذي يعمل فيه كاتبها. طلبات الإجازة وشكاوى الموظفين تذهب إلى hr، وطلبات الطلاب إلى students، والكتب الرسمية والتعاميم إلى presidency.
- urgency: high أو normal."""

JS_DOC_TEXT = r"""
// يوحّد النص المستخرج من الورقة (PDF أو نص أو صورة عبر نموذج الرؤية)
const j = $input.first().json;
let text = j.text || j.data || j.message?.content || j.response || '';
text = String(text).replace(/\u0000/g, '');
// ملفات PDF العربية تُستخرج غالباً بترتيب بصري معكوس وبأشكال حروف العرض (Presentation Forms): نعيد ترتيبها
if (/[ﭐ-﷿ﹰ-﻿]/.test(text)) {
  const rev = s => Array.from(s).reverse().join('');
  text = text.split('\n').map(line => {
    line = line.replace(/[ً-ْٰﹰ-ﹿ]/g, '');            // حذف التشكيل
    if (!/[؀-ۿﭐ-﷿ﹰ-﻿]/.test(line)) return line;
    return rev(line).replace(/[A-Za-z0-9][A-Za-z0-9.,:\/%+\-]*[A-Za-z0-9%]|[A-Za-z0-9]/g, m => rev(m))
      .split(' ').map(w => /^[ء-ي]{2,}$/.test(w) ? rev(w) : w).join(' ')   // كلمات خرجت أصلاً بالترتيب الصحيح
      .normalize('NFKC');
  }).filter(l => l.trim()).join('\n').replace(/[یى](?=\S)/g, 'ي').replace(/ی/g, 'ى').replace(/ھ/g, 'ه').replace(/ک/g, 'ك');
}
text = text.replace(/[ \t]+/g, ' ').replace(/\n{3,}/g, '\n\n').trim();
const file = $('استقبال الورقة').first().binary.file;
return [{ json: { text: text.slice(0, 3000), chars: text.length, filename: file.fileName, mime: file.mimeType } }];
"""

JS_DOC_PROMPT = r"""
// يبني طلب التصنيف: الأقسام من قاعدة البيانات + قواعد التوجيه المسترجعة عبر RAG + نص الورقة
const doc = $('توحيد نص الورقة').first().json;
const deps = $('جلب الأقسام').all().map(i => i.json);
const rules = $input.all().map(i => i.json).filter(j => j.document).map(j => '- ' + j.document.pageContent.split('\n').slice(0, 6).join(' ')).join('\n');
const list = deps.map(d => `${d.code}: ${d.name} — يستقبل: ${d.handles}`).join('\n');
const prompt = `الأقسام المتاحة:\n${list}\n\nقواعد التوجيه في الجامعة (مسترجعة من قاعدة المعرفة):\n${rules}\n\nاسم الملف: ${doc.filename}\nنص الورقة:\n-----\n${doc.text || '(لا يوجد نص مقروء)'}\n-----`;
return [{ json: { prompt } }];
"""

JS_DOC_ROUTE = r"""
// يتحقق من التصنيف ويحدد القسم والبريد ويعيد إرفاق الملف الأصلي لإرساله
const inp = $input.first().json;
const raw = typeof inp.text === 'string' ? inp.text : JSON.stringify(inp.text ?? inp);
let x = inp.department_code ? inp : {}; if (!x.department_code) try { x = JSON.parse(raw); } catch (e) { const m = raw.match(/\{[\s\S]*\}/); try { x = m ? JSON.parse(m[0]) : {}; } catch (e2) {} }
const deps = $('جلب الأقسام').all().map(i => i.json);
const doc = $('توحيد نص الورقة').first().json;
const dep = deps.find(d => d.code === x.department_code) || deps.find(d => d.code === 'presidency');
const nn = v => (v === null || v === undefined || String(v).trim() === '' || String(v) === 'null') ? null : String(v).trim();
const out = {
  doc_type: nn(x.doc_type) || 'مستند', title: nn(x.title) || doc.filename, summary: nn(x.summary) || '',
  person_name: nn(x.person_name), urgency: x.urgency === 'high' ? 'high' : 'normal',
  department_id: dep.id, department: dep.name, department_email: dep.email, filename: doc.filename, mime: doc.mime, text: doc.text,
};
return [{ json: out, binary: $('استقبال الورقة').first().binary }];
"""

SQL_DOC_SAVE = """INSERT INTO documents (filename, mime_type, doc_type, title, summary, person_name, department_id, extracted_text, routed_at)
VALUES ($1, $2, $3, $4, $5, $6, $7::int, $8, now()) RETURNING id;"""

DOC_EMAIL_HTML = """=<div dir="rtl" style="font-family:Tahoma,Arial;font-size:15px">
<h2 style="color:#0f766e">📄 ورقة جديدة موجّهة إلى قسم {{ $json.department }}</h2>
<table cellpadding="6">
<tr><td><b>النوع</b></td><td>{{ $json.doc_type }}</td></tr>
<tr><td><b>العنوان</b></td><td>{{ $json.title }}</td></tr>
<tr><td><b>الشخص المعني</b></td><td>{{ $json.person_name || '—' }}</td></tr>
<tr><td><b>الأهمية</b></td><td>{{ $json.urgency === 'high' ? '🔴 عاجلة' : 'عادية' }}</td></tr>
<tr><td><b>الملخص</b></td><td>{{ $json.summary }}</td></tr></table>
<p>الملف الأصلي مرفق بهذه الرسالة.</p>
<hr><p style="color:#999;font-size:12px">قرأتها ووجّهتها السكرتيرة الذكية تلقائياً عبر N8N</p></div>"""

JS_DOC_REPLY = r"""
const d = $('التحقق وتحديد الجهة').first().json;
const reply = `📄 قرأت الورقة "${d.filename}".\n• النوع: ${d.doc_type}\n• العنوان: ${d.title}` +
  (d.person_name ? `\n• الشخص المعني: ${d.person_name}` : '') +
  `\n• الملخص: ${d.summary}\n\n📨 تم توجيهها إلى قسم ${d.department} (${d.department_email})${d.urgency === 'high' ? ' كورقة عاجلة 🔴' : ''}، وحُفظت في الأرشيف.`;
return [{ json: { reply, extracted: { doc_type: d.doc_type, title: d.title, summary: d.summary, person_name: d.person_name,
  department: d.department, urgency: d.urgency }, ms: Date.now() - $('بداية المعالجة').first().json.t0 } }];
"""


def build_documents():
    wf = WF("wfDocuments00001", "3. قراءة الأوراق وتوجيهها")
    Y = 400
    webhook(wf, "استقبال الورقة", "document", "POST", (0, Y))
    code(wf, "بداية المعالجة", "const b = $input.first().binary; return [{ json: { t0: Date.now(), mime: b.file.mimeType, name: b.file.fileName }, binary: b }];", (220, Y))
    wf.add("حسب نوع الملف", "n8n-nodes-base.switch", 3.2, {"rules": {"values": [
        {"conditions": conditions(cond("={{ $json.mime }}", "string", "contains", "pdf")), "renameOutput": True, "outputKey": "PDF"},
        {"conditions": conditions(cond("={{ $json.mime }}", "string", "startsWith", "image/")), "renameOutput": True, "outputKey": "صورة"},
    ]}, "options": {"fallbackOutput": "extra", "renameFallbackOutput": "نص"}}, (440, Y))
    # PDF
    wf.add("استخراج نص PDF", "n8n-nodes-base.extractFromFile", 1,
           {"operation": "pdf", "binaryPropertyName": "file", "options": {}}, (700, Y - 200))
    # image -> vision model (OCR)
    wf.add("قراءة الصورة (نموذج رؤية محلي)", "n8n-nodes-base.httpRequest", 4.2, {
        "method": "POST", "url": "http://127.0.0.1:11434/api/chat", "sendBody": True, "specifyBody": "json",
        "jsonBody": "={{ JSON.stringify({ model: 'qwen2.5vl:3b', stream: false, keep_alive: '30m', options: { temperature: 0 }, messages: [{ role: 'user', content: 'اقرأ كل النص الموجود في هذه الصورة كما هو حرفياً (عربي أو إنجليزي) بدون أي إضافة.', images: [ $('استقبال الورقة').item.binary.file.data ] }] }) }}",
        "options": {"timeout": 300000}}, (700, Y))
    # text
    wf.add("استخراج النص", "n8n-nodes-base.extractFromFile", 1,
           {"operation": "text", "binaryPropertyName": "file", "destinationKey": "text", "options": {}}, (700, Y + 200))
    code(wf, "توحيد نص الورقة", JS_DOC_TEXT, (960, Y))
    pg(wf, "جلب الأقسام", "SELECT id, code, name, email, handles FROM departments ORDER BY id;", None, (1180, Y), always=False)
    wf.add("استرجاع قواعد التوجيه (RAG)", "@n8n/n8n-nodes-langchain.vectorStoreQdrant", 1.1,
           {"mode": "load", "qdrantCollection": {"__rl": True, "value": COLLECTION, "mode": "id"},
            "prompt": "={{ 'توجيه الأوراق والمستندات: ' + $('توحيد نص الورقة').item.json.text.slice(0, 400) }}", "topK": 2, "options": {}},
           (1400, Y), "qdrant", alwaysOutputData=True, executeOnce=True)
    embeddings(wf, "Embeddings bge-m3", (1400, Y + 200))
    code(wf, "بناء طلب التصنيف", JS_DOC_PROMPT, (1660, Y))
    llm_chain(wf, "فهم الورقة وتصنيفها", "={{ $json.prompt }}", SYSTEM_DOC, (1880, Y))
    ollama_model(wf, "Ollama qwen2.5 (JSON)", (1880, Y + 200), json_mode=True)
    code(wf, "التحقق وتحديد الجهة", JS_DOC_ROUTE, (2200, Y))
    pg(wf, "أرشفة الورقة", SQL_DOC_SAVE,
       "={{ [ $json.filename, $json.mime, $json.doc_type, $json.title, $json.summary, $json.person_name, $json.department_id, $json.text ] }}",
       (2420, Y - 120), always=False)
    email(wf, "إرسال الورقة للقسم", "={{ $json.department_email }}",
          "={{ ($json.urgency === 'high' ? '🔴 عاجل: ' : '📄 ') + $json.doc_type + ' — ' + $json.title }}", DOC_EMAIL_HTML, (2420, Y + 120), attach="file")
    wf.add("انتظار الاثنين", "n8n-nodes-base.merge", 3, {"mode": "chooseBranch", "useDataOfInput": 1}, (2640, Y))
    code(wf, "صياغة الرد", JS_DOC_REPLY, (2860, Y))
    respond_json(wf, "إرسال الرد", "={{ $json }}", (3080, Y))

    wf.link("استقبال الورقة", "بداية المعالجة")
    wf.link("بداية المعالجة", "حسب نوع الملف")
    wf.link("حسب نوع الملف", "استخراج نص PDF", 0)
    wf.link("حسب نوع الملف", "قراءة الصورة (نموذج رؤية محلي)", 1)
    wf.link("حسب نوع الملف", "استخراج النص", 2)
    for n_ in ["استخراج نص PDF", "قراءة الصورة (نموذج رؤية محلي)", "استخراج النص"]:
        wf.link(n_, "توحيد نص الورقة")
    wf.link("توحيد نص الورقة", "جلب الأقسام")
    wf.link("جلب الأقسام", "استرجاع قواعد التوجيه (RAG)")
    wf.link("Embeddings bge-m3", "استرجاع قواعد التوجيه (RAG)", kind="ai_embedding")
    wf.link("استرجاع قواعد التوجيه (RAG)", "بناء طلب التصنيف")
    wf.link("بناء طلب التصنيف", "فهم الورقة وتصنيفها")
    wf.link("Ollama qwen2.5 (JSON)", "فهم الورقة وتصنيفها", kind="ai_languageModel")
    wf.link("فهم الورقة وتصنيفها", "التحقق وتحديد الجهة")
    wf.link("التحقق وتحديد الجهة", "أرشفة الورقة")
    wf.link("التحقق وتحديد الجهة", "إرسال الورقة للقسم")
    wf.link("أرشفة الورقة", "انتظار الاثنين", inp=0)
    wf.link("إرسال الورقة للقسم", "انتظار الاثنين", inp=1)
    wf.link("انتظار الاثنين", "صياغة الرد")
    wf.link("صياغة الرد", "إرسال الرد")
    wf.note("## 📄 قراءة الأوراق وتوجيهها\nيستخرج النص (PDF / صورة / نص)، ثم يسترجع قواعد التوجيه عبر RAG، ويحدد النموذج نوع الورقة والشخص المعني والجهة المختصة، فيؤرشفها ويرسلها بالبريد إلى الجهة مع المرفق.",
            (-20, Y - 420), w=1100, h=180, color=3)
    wf.save("03_documents.json")


# =====================================================================================
# 4) بناء قاعدة المعرفة (RAG)
# =====================================================================================
SQL_KB = """SELECT 'contact' AS source,
  name || ' — ' || role || '. يُشار إليه بـ: ' || keywords || '. البريد: ' || email || '. أيام الدوام: ' ||
  (SELECT string_agg(ar_day(d), '، ' ORDER BY d) FROM unnest(work_days) d) ||
  '، من ' || to_char(work_start, 'HH24:MI') || ' إلى ' || to_char(work_end, 'HH24:MI') || '.' AS text
FROM contacts WHERE active AND internal
UNION ALL
SELECT 'department', 'قسم ' || name || ' (الرمز ' || code || ') يستقبل: ' || handles || '. البريد: ' || email FROM departments;"""

JS_KB_FILE = r"""
// تقسيم ملف المعرفة إلى مقاطع حسب العناوين
const out = [];
for (const item of $input.all()) {
  const md = String(item.json.text || '');
  for (const sec of md.split(/\n(?=# )/)) {
    const t = sec.trim(); if (t.length > 20) out.push({ json: { source: 'university_info.md', text: t.replace(/^# /, '') } });
  }
}
return out;
"""


def build_knowledge():
    wf = WF("wfKnowledge00001", "4. بناء قاعدة المعرفة (RAG)")
    wf.add("تشغيل يدوي", "n8n-nodes-base.manualTrigger", 1, {}, (0, 300))
    webhook(wf, "تشغيل عبر الرابط", "ingest", "GET", (0, 500), respond="lastNode")
    wf.add("حذف المجموعة القديمة", "n8n-nodes-base.httpRequest", 4.2,
           {"method": "DELETE", "url": f"http://127.0.0.1:6333/collections/{COLLECTION}", "options": {}}, (220, 400),
           onError="continueRegularOutput", executeOnce=True)
    pg(wf, "معلومات جهات الاتصال والأقسام", SQL_KB, None, (460, 300), always=False)
    wf.add("قراءة ملف معلومات الجامعة", "n8n-nodes-base.readWriteFile", 1,
           {"fileSelector": ROOT_FWD + "/knowledge/university_info.md", "options": {}}, (460, 520), executeOnce=True)
    wf.add("استخراج النص", "n8n-nodes-base.extractFromFile", 1,
           {"operation": "text", "destinationKey": "text", "options": {}}, (680, 520))
    code(wf, "تقسيم إلى مقاطع", JS_KB_FILE, (900, 520))
    wf.add("دمج المصادر", "n8n-nodes-base.merge", 3, {}, (1120, 400))
    wf.add("تخزين في Qdrant", "@n8n/n8n-nodes-langchain.vectorStoreQdrant", 1.1,
           {"mode": "insert", "qdrantCollection": {"__rl": True, "value": COLLECTION, "mode": "id"}, "options": {}}, (1360, 400), "qdrant")
    embeddings(wf, "Embeddings bge-m3", (1300, 620))
    wf.add("محمّل المستندات", "@n8n/n8n-nodes-langchain.documentDefaultDataLoader", 1,
           {"jsonMode": "expressionData", "jsonData": "={{ $json.text }}",
            "options": {"metadata": {"metadataValues": [{"name": "source", "value": "={{ $json.source }}"}]}}}, (1480, 620))
    wf.add("مقسّم النص", "@n8n/n8n-nodes-langchain.textSplitterRecursiveCharacterTextSplitter", 1,
           {"chunkSize": 1500, "chunkOverlap": 0, "options": {}}, (1560, 800))
    wf.add("ملخص", "n8n-nodes-base.code", 2, {"jsCode": "return [{ json: { ok: true, chunks: $input.all().length } }];"}, (1640, 400))
    wf.link("تشغيل يدوي", "حذف المجموعة القديمة")
    wf.link("تشغيل عبر الرابط", "حذف المجموعة القديمة")
    wf.link("حذف المجموعة القديمة", "معلومات جهات الاتصال والأقسام")
    wf.link("حذف المجموعة القديمة", "قراءة ملف معلومات الجامعة")
    wf.link("قراءة ملف معلومات الجامعة", "استخراج النص")
    wf.link("استخراج النص", "تقسيم إلى مقاطع")
    wf.link("معلومات جهات الاتصال والأقسام", "دمج المصادر", inp=0)
    wf.link("تقسيم إلى مقاطع", "دمج المصادر", inp=1)
    wf.link("دمج المصادر", "تخزين في Qdrant")
    wf.link("Embeddings bge-m3", "تخزين في Qdrant", kind="ai_embedding")
    wf.link("محمّل المستندات", "تخزين في Qdrant", kind="ai_document")
    wf.link("مقسّم النص", "محمّل المستندات", kind="ai_textSplitter")
    wf.link("تخزين في Qdrant", "ملخص")
    wf.note("## 📚 قاعدة المعرفة (RAG)\nتجمع معلومات جهات الاتصال والأقسام من PostgreSQL ومعلومات الجامعة من ملف نصي، وتحوّلها إلى متجهات عبر **bge-m3** وتخزنها في **Qdrant**. تُشغَّل عند تغيير المعلومات.",
            (-20, 60), w=900, h=180, color=4)
    wf.save("04_knowledge.json")


# =====================================================================================
# 5) الواجهة: صفحة الويب + لوحة الجدول + تحويل الصوت إلى نص + محاكاة بريد وارد
# =====================================================================================
SQL_DASH = """SELECT json_build_object(
  'date', $1::date,
  'meetings', COALESCE((SELECT json_agg(json_build_object('id', m.id, 'time', to_char(m.starts_at, 'HH24:MI'), 'end', to_char(m.ends_at, 'HH24:MI'),
        'title', m.title, 'location', m.location, 'source', m.source, 'status', m.status,
        'people', (SELECT string_agg(c.name, '، ' ORDER BY c.id) FROM meeting_participants mp JOIN contacts c ON c.id = mp.contact_id
                   WHERE mp.meeting_id = m.id AND NOT c.is_boss)) ORDER BY m.starts_at)
     FROM meetings m WHERE m.starts_at::date = $1::date
       AND EXISTS (SELECT 1 FROM meeting_participants mp WHERE mp.meeting_id = m.id AND mp.contact_id = boss_id())), '[]'::json),
  'tasks', COALESCE((SELECT json_agg(json_build_object('id', id, 'title', title, 'priority', priority, 'status', status,
        'due', to_char(due_at, 'YYYY-MM-DD HH24:MI')) ORDER BY status DESC, (priority = 'high') DESC, id DESC)
     FROM (SELECT * FROM tasks ORDER BY id DESC LIMIT 40) t), '[]'::json),
  'outbox', COALESCE((SELECT json_agg(json_build_object('id', id, 'kind', kind, 'subject', subject, 'to', COALESCE(recipient_name, recipient),
        'time', to_char(remind_at, 'HH24:MI'), 'day', to_char(remind_at, 'YYYY-MM-DD'), 'sent', sent_at IS NOT NULL) ORDER BY remind_at DESC, id DESC)
     FROM (SELECT * FROM reminders ORDER BY remind_at DESC, id DESC LIMIT 60) r), '[]'::json),
  'inbox', COALESCE((SELECT json_agg(json_build_object('id', r.id, 'from', r.from_name, 'email', r.from_email, 'subject', r.subject,
        'status', r.status, 'reply', r.reply, 'time', to_char(r.created_at, 'YYYY-MM-DD HH24:MI'),
        'meeting', (SELECT to_char(m.starts_at, 'YYYY-MM-DD HH24:MI') FROM meetings m WHERE m.id = r.meeting_id)) ORDER BY r.id DESC)
     FROM (SELECT * FROM inbox_requests ORDER BY id DESC LIMIT 30) r), '[]'::json),
  'documents', COALESCE((SELECT json_agg(json_build_object('id', x.id, 'filename', x.filename, 'title', x.title, 'doc_type', x.doc_type,
        'summary', x.summary, 'person', x.person_name, 'department', dp.name) ORDER BY x.id DESC)
     FROM (SELECT * FROM documents ORDER BY id DESC LIMIT 30) x LEFT JOIN departments dp ON dp.id = x.department_id), '[]'::json),
  'preferences', COALESCE((SELECT json_agg(json_build_object('id', id, 'kind', kind, 'description', description) ORDER BY id)
     FROM preferences WHERE active), '[]'::json),
  'stats', json_build_object(
     'meetings', (SELECT count(*) FROM meetings m WHERE m.status = 'scheduled' AND m.starts_at::date = $1::date
                    AND EXISTS (SELECT 1 FROM meeting_participants mp WHERE mp.meeting_id = m.id AND mp.contact_id = boss_id())),
     'open_tasks', (SELECT count(*) FROM tasks WHERE status = 'open'),
     'sent_mail', (SELECT count(*) FROM reminders WHERE sent_at IS NOT NULL),
     'inbox', (SELECT count(*) FROM inbox_requests))
) AS d;"""

JS_STT = r"""
// تنظيف النص الناتج من Whisper
const j = $input.first().json;
let text = String(j.text || '').replace(/\[[^\]]*\]|\([^)]*\)/g, ' ').replace(/\s+/g, ' ').trim();
return [{ json: { text } }];
"""


def build_ui():
    wf = WF("wfInterface00001", "5. الواجهة ولوحة الجدول وتحويل الصوت")
    webhook(wf, "فتح الواجهة", "app", "GET", (0, 200))
    wf.add("قراءة صفحة الواجهة", "n8n-nodes-base.readWriteFile", 1,
           {"fileSelector": ROOT_FWD + "/web/index.html", "options": {}}, (220, 200))
    wf.add("عرض الصفحة", "n8n-nodes-base.respondToWebhook", 1.1,
           {"respondWith": "binary", "options": {"responseHeaders": {"entries": [
               {"name": "Content-Type", "value": "text/html; charset=utf-8"}, {"name": "Cache-Control", "value": "no-store"}]}}}, (440, 200))
    wf.link("فتح الواجهة", "قراءة صفحة الواجهة")
    wf.link("قراءة صفحة الواجهة", "عرض الصفحة")
    webhook(wf, "طلب لوحة الجدول", "dashboard", "GET", (0, 420))
    pg(wf, "جلب بيانات اليوم", SQL_DASH, "={{ [ /^\\d{4}-\\d{2}-\\d{2}$/.test($json.query.date || '') ? $json.query.date : $now.setZone('Asia/Damascus').toISODate() ] }}", (220, 420))
    respond_json(wf, "إرسال بيانات اللوحة", "={{ $json.d }}", (440, 420))
    wf.link("طلب لوحة الجدول", "جلب بيانات اليوم")
    wf.link("جلب بيانات اليوم", "إرسال بيانات اللوحة")
    webhook(wf, "استقبال التسجيل الصوتي", "voice", "POST", (0, 640))
    wf.add("تحويل الكلام إلى نص (Whisper)", "n8n-nodes-base.httpRequest", 4.2, {
        "method": "POST", "url": "http://127.0.0.1:8080/inference", "sendBody": True, "contentType": "multipart-form-data",
        "bodyParameters": {"parameters": [
            {"parameterType": "formBinaryData", "name": "file", "inputDataFieldName": "audio"},
            {"name": "language", "value": "ar"}, {"name": "response_format", "value": "json"},
            {"name": "temperature", "value": "0"}]},
        "options": {"timeout": 120000}}, (220, 640))
    code(wf, "تنظيف النص", JS_STT, (440, 640))
    respond_json(wf, "إرسال النص", "={{ $json }}", (660, 640))
    wf.link("استقبال التسجيل الصوتي", "تحويل الكلام إلى نص (Whisper)")
    wf.link("تحويل الكلام إلى نص (Whisper)", "تنظيف النص")
    wf.link("تنظيف النص", "إرسال النص")
    # محاكاة بريد يصل من جهة خارجية إلى مكتب الرئيس (للعرض)
    webhook(wf, "محاكاة بريد وارد", "simulate-email", "POST", (0, 860))
    email(wf, "إرسال البريد إلى مكتب الرئيس", OFFICE_EMAIL, "={{ $json.body.subject }}",
          "={{ '<div dir=\"rtl\" style=\"font-family:Tahoma\">' + String($json.body.body || '').replace(/\\n/g, '<br>') + '</div>' }}", (220, 860),
          sender="={{ $json.body.from_name }} <{{ $json.body.from_email }}>")
    respond_json(wf, "تأكيد الإرسال", "={{ { ok: true, message: 'أُرسل البريد إلى مكتب الرئيس، وستعالجه السكرتيرة خلال ثوانٍ.' } }}", (440, 860))
    wf.link("محاكاة بريد وارد", "إرسال البريد إلى مكتب الرئيس")
    wf.link("إرسال البريد إلى مكتب الرئيس", "تأكيد الإرسال")
    wf.note("## 🖥️ الواجهة\n- **/webhook/dashboard** بيانات الجدول\n- **/webhook/voice** تحويل الصوت إلى نص عبر Whisper\n- **/webhook/simulate-email** محاكاة بريد يصل لمكتب الرئيس",
            (-20, -40), w=700, h=200, color=7)
    wf.save("05_interface.json")


# =====================================================================================
# 6) جهات الاتصال والتفضيلات
# =====================================================================================
SQL_CONTACTS = """SELECT COALESCE(json_agg(x ORDER BY x.is_boss DESC, x.id), '[]'::json) AS contacts FROM (
  SELECT c.id, c.name, c.role, c.keywords, c.groups, c.email, c.work_days, c.is_boss, c.internal,
         to_char(c.work_start, 'HH24:MI') AS work_start, to_char(c.work_end, 'HH24:MI') AS work_end,
         (SELECT count(*) FROM meeting_participants mp JOIN meetings m ON m.id = mp.meeting_id
           WHERE mp.contact_id = c.id AND mp.active AND m.status = 'scheduled' AND m.starts_at >= now()) AS upcoming
  FROM contacts c WHERE c.active
) x;"""

SQL_CONTACT_SAVE = """-- إضافة جهة اتصال جديدة (بدون رقم) أو تعديل موجودة (مع رقم)
WITH v AS (
  SELECT $1::int AS id, $2::text AS name, $3::text AS role, $4::text AS keywords, $5::text AS email,
         $6::int[] AS days, $7::time AS ws, $8::time AS we, $9::text AS groups
), upd AS (
  UPDATE contacts c SET name = v.name, role = v.role, keywords = v.keywords, email = v.email,
         work_days = v.days, work_start = v.ws, work_end = v.we, groups = v.groups
  FROM v WHERE c.id = v.id AND c.active RETURNING c.id, c.name, false AS created
), ins AS (
  INSERT INTO contacts (name, role, keywords, email, work_days, work_start, work_end, groups)
  SELECT name, role, keywords, email, days, ws, we, groups FROM v WHERE v.id IS NULL RETURNING id, name, true AS created
)
SELECT * FROM upd UNION ALL SELECT * FROM ins;"""

SQL_CONTACT_DELETE = """-- لا يُحذف رئيس الجامعة ولا من لديه اجتماعات قادمة؛ والحذف يخفيه ويحفظ سجله
WITH f AS (
  SELECT count(*) AS n FROM meeting_participants mp JOIN meetings m ON m.id = mp.meeting_id
   WHERE mp.contact_id = $1::int AND mp.active AND m.status = 'scheduled' AND m.starts_at >= now()
), del AS (
  UPDATE contacts SET active = false WHERE id = $1::int AND active AND NOT is_boss AND (SELECT n FROM f) = 0 RETURNING name
)
SELECT (SELECT name FROM del) AS deleted, (SELECT n FROM f) AS upcoming,
       (SELECT name FROM contacts WHERE id = $1::int) AS name, (SELECT is_boss FROM contacts WHERE id = $1::int) AS boss;"""

SQL_PREF_REMOVE = "UPDATE preferences SET active = false WHERE id = $1::int AND active RETURNING id, description;"

JS_CONTACT_VALIDATE = r"""
// التحقق من بيانات جهة الاتصال القادمة من الواجهة
const b = $input.first().json.body || {};
const errors = [];
const name = String(b.name || '').trim().replace(/\s+/g, ' ');
if (!name) errors.push('الاسم');
const role = String(b.role || '').trim();
if (!role) errors.push('المنصب');
const days = [...new Set((Array.isArray(b.work_days) ? b.work_days : []).map(Number).filter(d => d >= 0 && d <= 6))].sort();
if (!days.length) errors.push('يوم دوام واحد على الأقل');
const hm = t => /^\d{2}:\d{2}$/.test(String(t || '')) ? String(t) : null;
const ws = hm(b.work_start), we = hm(b.work_end);
if (!ws || !we || ws >= we) errors.push('ساعة بداية الدوام قبل ساعة نهايته');
const email = String(b.email || '').trim().toLowerCase();
if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) errors.push('بريد إلكتروني صحيح');
const base = role.replace(/^(عميد|عميدة|مدير|مديرة|رئيس|رئيسة)\s+/, '');
const keywords = String(b.keywords || '').trim() || [role, base].filter((v, i, a) => v && a.indexOf(v) === i).join('، ');
const groups = String(b.groups || '').trim();
const id = Number.isInteger(Number(b.id)) && Number(b.id) > 0 ? Number(b.id) : null;
return [{ json: { ok: errors.length === 0, errors, id, name, role, keywords, email, groups, days: '{' + days.join(',') + '}', ws, we } }];
"""

JS_CONTACT_SAVED = r"""
const r = $input.first().json;
if (!r.id) return [{ json: { ok: false, message: 'لم أجد جهة الاتصال لتعديلها.' } }];
return [{ json: { ok: true, id: r.id, message: r.created ? `✅ أُضيف ${r.name}، وصار بإمكانك تنظيم اجتماعات معه بالكلام.` : `✅ حُدّثت بيانات ${r.name}.` } }];
"""

JS_CONTACT_DELETED = r"""
const r = $input.first().json;
if (r.deleted) return [{ json: { ok: true, message: `🗑️ حُذف ${r.deleted} من جهات الاتصال، واجتماعاته السابقة محفوظة في السجل.` } }];
if (r.boss) return [{ json: { ok: false, message: 'لا يمكن حذف رئيس الجامعة.' } }];
if (Number(r.upcoming) > 0) return [{ json: { ok: false, message: `لا يمكن حذف ${r.name} لأن لديه ${r.upcoming} اجتماع قادم.` } }];
return [{ json: { ok: false, message: 'لم أجد جهة الاتصال.' } }];
"""


def build_contacts():
    wf = WF("wfDoctors0000001", "6. جهات الاتصال والتفضيلات")
    webhook(wf, "طلب جهات الاتصال", "contacts", "GET", (0, 200))
    pg(wf, "جلب جهات الاتصال", SQL_CONTACTS, None, (220, 200))
    respond_json(wf, "إرسال القائمة", "={{ $json }}", (440, 200))
    wf.link("طلب جهات الاتصال", "جلب جهات الاتصال")
    wf.link("جلب جهات الاتصال", "إرسال القائمة")
    Y = 480
    webhook(wf, "حفظ جهة اتصال", "contacts-save", "POST", (0, Y))
    code(wf, "التحقق من البيانات", JS_CONTACT_VALIDATE, (220, Y))
    if_node(wf, "البيانات صحيحة؟", cond("={{ $json.ok }}", "boolean", "true"), (440, Y))
    pg(wf, "حفظ في قاعدة البيانات", SQL_CONTACT_SAVE,
       "={{ [ $json.id, $json.name, $json.role, $json.keywords, $json.email, $json.days, $json.ws, $json.we, $json.groups ] }}", (680, Y - 100))
    code(wf, "رسالة الحفظ", JS_CONTACT_SAVED, (900, Y - 100))
    respond_json(wf, "رد الحفظ", "={{ $json }}", (1120, Y - 100))
    wf.add("تحديث قاعدة المعرفة (RAG)", "n8n-nodes-base.httpRequest", 4.2,
           {"method": "GET", "url": "http://127.0.0.1:5678/webhook/ingest", "options": {"timeout": 300000}}, (1340, Y - 100),
           onError="continueRegularOutput")
    respond_json(wf, "رد بالأخطاء", "={{ { ok: false, message: 'يرجى إكمال: ' + $json.errors.join('، ') } }}", (680, Y + 100))
    wf.link("حفظ جهة اتصال", "التحقق من البيانات")
    wf.link("التحقق من البيانات", "البيانات صحيحة؟")
    wf.link("البيانات صحيحة؟", "حفظ في قاعدة البيانات", 0)
    wf.link("البيانات صحيحة؟", "رد بالأخطاء", 1)
    wf.link("حفظ في قاعدة البيانات", "رسالة الحفظ")
    wf.link("رسالة الحفظ", "رد الحفظ")
    wf.link("رد الحفظ", "تحديث قاعدة المعرفة (RAG)")
    Y2 = 800
    webhook(wf, "حذف جهة اتصال", "contacts-delete", "POST", (0, Y2))
    pg(wf, "الحذف إن لم تكن لديه اجتماعات قادمة", SQL_CONTACT_DELETE, "={{ [ $json.body.id ] }}", (220, Y2))
    code(wf, "رسالة الحذف", JS_CONTACT_DELETED, (440, Y2))
    respond_json(wf, "رد الحذف", "={{ $json }}", (660, Y2))
    wf.link("حذف جهة اتصال", "الحذف إن لم تكن لديه اجتماعات قادمة")
    wf.link("الحذف إن لم تكن لديه اجتماعات قادمة", "رسالة الحذف")
    wf.link("رسالة الحذف", "رد الحذف")
    Y3 = 1020
    webhook(wf, "إلغاء تفضيل", "preferences-delete", "POST", (0, Y3))
    pg(wf, "إيقاف التفضيل", SQL_PREF_REMOVE, "={{ [ $json.body.id ] }}", (220, Y3))
    respond_json(wf, "رد الإلغاء", "={{ { ok: !!$json.id, message: $json.id ? '🗑️ أُلغي التفضيل: ' + $json.description : 'لم أجد التفضيل.' } }}", (440, Y3))
    wf.link("إلغاء تفضيل", "إيقاف التفضيل")
    wf.link("إيقاف التفضيل", "رد الإلغاء")
    wf.note("## 👥 جهات الاتصال والتفضيلات\nإضافة العمداء والمدراء وتعديلهم مع أيام وساعات دوامهم (تُستخدم في البحث عن وقت مشترك)، ثم تحديث قاعدة المعرفة تلقائياً. وإلغاء تفضيلات الرئيس من الواجهة.",
            (-20, -40), w=900, h=180, color=5)
    wf.save("06_contacts.json")


# =====================================================================================
# 7) الطلبات الواردة بالبريد: تعالجها السكرتيرة وحدها
# =====================================================================================
SYSTEM_INBOX = """أنت السكرتيرة الافتراضية في مكتب رئيس الجامعة. وصلتك رسالة بريد إلكتروني. حلّلها وأرجع كائن JSON واحداً فقط بالمفاتيح:
is_meeting_request, sender_name, sender_role, title, duration_min, date, time, date_from, date_to, summary

- is_meeting_request: true إذا كان المرسل يطلب موعداً أو اجتماعاً أو لقاءً مع رئيس الجامعة، وإلا false.
- sender_name: اسم المرسل كما وقّع الرسالة. sender_role: صفته أو جهته إن ذُكرت.
- title: موضوع الاجتماع بعبارة قصيرة.
- duration_min: المدة المطلوبة بالدقائق إن ذُكرت.
- date و time: اليوم والساعة إن طلب وقتاً محدداً (date بصيغة YYYY-MM-DD من التقويم، و time بصيغة HH:MM بنظام 24 ساعة).
- date_from و date_to: الفترة المناسبة له إن ذكر فترة (مثل الأسبوع القادم).
- summary: ملخص الرسالة بجملة واحدة.
- أي معلومة غير مذكورة قيمتها null."""

JS_INBOX_LIST = r"""
// الرسائل الجديدة غير المقروءة المرسلة إلى مكتب الرئيس
const msgs = ($input.first().json.messages || []).filter(m => !m.Read);
return msgs.map(m => ({ json: { id: m.ID, from_name: (m.From || {}).Name || '', from_email: ((m.From || {}).Address || '').toLowerCase(), subject: m.Subject || '' } }));
"""

JS_INBOX_PROMPT = r"""
// يجهّز رسالة البريد للنموذج مع تقويم الأيام القادمة
const m = $('رسالة جديدة').first().json;
const body = String($input.first().json.Text || '').trim().slice(0, 2500);
const DAYS = ['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت'];
const now = DateTime.now().setZone('Asia/Damascus');
const cal = [];
for (let i = 0; i < 14; i++) { const d = now.plus({ days: i }); cal.push(`${DAYS[d.weekday % 7]} ${d.toISODate()}${i === 0 ? ' (اليوم)' : i === 1 ? ' (غداً)' : ''}`); }
const prompt = `التقويم:\n${cal.join('\n')}\n\nمن: ${m.from_name} <${m.from_email}>\nالموضوع: ${m.subject}\n\nنص الرسالة:\n${body}`;
return [{ json: { ...m, body, prompt, now_iso: now.toISO(), today: now.toISODate() } }];
"""

JS_INBOX_NORMALIZE = r"""
// يتحقق من فهم الرسالة ويجهّز طلب الموعد
const m = $('تجهيز الرسالة').first().json;
const inp = $input.first().json;
const raw = typeof inp.text === 'string' ? inp.text : JSON.stringify(inp.text ?? inp);
let x = {}; try { x = JSON.parse(raw); } catch (e) { const g = raw.match(/\{[\s\S]*\}/); try { x = g ? JSON.parse(g[0]) : {}; } catch (e2) {} }
const nn = v => (v === null || v === undefined || String(v).trim() === '' || String(v) === 'null') ? null : String(v).trim();
const isDate = d => typeof d === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(d);
const now = DateTime.fromISO(m.now_iso, { zone: 'Asia/Damascus' });
const txt = m.subject + ' ' + m.body;
const isReq = x.is_meeting_request === true || x.is_meeting_request === 'true' || /(موعد|لقاء|اجتماع|مقابلة)/.test(txt);
let time = nn(x.time); if (time && !/^\d{1,2}:\d{2}$/.test(time)) time = null;
if (time) { let [h, mi] = time.split(':').map(Number); if (h >= 1 && h <= 7 && !/(صباح|الصبح)/.test(txt)) h += 12; time = String(h).padStart(2, '0') + ':' + String(mi).padStart(2, '0'); }
const date = isDate(x.date) ? x.date : null;
let minutes = parseInt(x.duration_min, 10);
if (!(minutes >= 15 && minutes <= 180)) minutes = /(نص|نصف)\s*ساعة/.test(txt) ? 30 : 60;
let from = isDate(x.date_from) ? x.date_from : now.plus({ days: 1 }).toISODate();
let to = isDate(x.date_to) ? x.date_to : now.plus({ days: 10 }).toISODate();
if (date) { from = date; to = date; }
const name = nn(x.sender_name) || m.from_name || m.from_email;
return [{ json: { is_request: isReq, message_id: m.id, from_name: name, from_email: m.from_email, role: nn(x.sender_role),
  subject: m.subject, body: m.body, title: nn(x.title) ? 'لقاء: ' + nn(x.title) : 'لقاء مع ' + name, summary: nn(x.summary),
  minutes, start: date && time ? `${date}T${time}:00+03:00` : null, from, to, parsed: x } }];
"""

SQL_SENDER = """-- المرسل: نجده في جهات الاتصال ببريده، أو نضيفه كجهة خارجية
WITH ex AS (SELECT id FROM contacts WHERE lower(email) = lower($1) LIMIT 1),
ins AS (
  INSERT INTO contacts (name, role, email, internal, work_days, work_start, work_end)
  SELECT $2, COALESCE($3, 'جهة خارجية'), lower($1), false, '{0,1,2,3,4}', '08:30', '16:00'
  WHERE NOT EXISTS (SELECT 1 FROM ex) RETURNING id)
SELECT id AS contact_id FROM ex UNION ALL SELECT id FROM ins;"""

JS_INBOX_DECIDE = r"""
// القرار دون تدخل أحد: الوقت المطلوب متاح ويحترم تفضيلات الرئيس ← نحجزه، وإلا ← أنسب وقت متاح
const n = $('فهم الطلب الوارد').first().json;
const r = $input.first().json;
const opts = r.options || [];
let d = { book: false, start: null, mode: n.is_request ? 'none' : 'other' };
if (n.is_request) {
  const exactOk = n.start && r.chk && r.chk.ok && !(r.chk.warnings || []).length;
  if (exactOk) d = { book: true, start: n.start, mode: 'exact' };
  else if (opts.length) d = { book: true, start: opts[0].start, mode: n.start ? 'moved' : 'auto' };
}
return [{ json: { ...d, chk: r.chk || null, options: opts, people: [$('تسجيل المرسل').first().json.contact_id],
  title: n.title, minutes: n.minutes, body: n.body } }];
"""

JS_INBOX_REPLY = r"""
// صياغة الرد على المرسل
const n = $('فهم الطلب الوارد').first().json;
const d = $('القرار').first().json;
const b = (($input.first().json || {}).r) || null;
const DAYS = ['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت'];
const dayName = s => { const dt = DateTime.fromISO(s); return `${DAYS[dt.weekday % 7]} ${dt.toFormat('d/M/yyyy')}`; };
let status = 'other', reply = '', meeting_id = null;
if (b && b.ok) {
  status = 'booked'; meeting_id = b.meeting_id;
  reply = `تحية طيبة ${n.from_name}،\n\nيسرّنا إعلامكم بأنه تم تحديد موعد لكم مع رئيس الجامعة يوم ${dayName(b.day)} من الساعة ${b.hm} إلى ${b.end_hm}، في ${b.location}، بخصوص: ${n.title.replace(/^لقاء: /, '')}.`;
  if (d.mode === 'moved') reply += `\nالوقت الذي طلبتموه غير متاح في جدول رئيس الجامعة، فاخترنا لكم أقرب وقت مناسب.`;
  reply += `\nستصلكم دعوة رسمية وتذكير قبل الموعد. للتعديل يُرجى الرد على هذه الرسالة.\n\nمع التحية،\nمكتب رئيس الجامعة`;
} else if (n.is_request) {
  status = 'proposed';
  reply = `تحية طيبة ${n.from_name}،\n\nاستلمنا طلبكم، ولا يتوفر حالياً وقت مناسب في جدول رئيس الجامعة خلال الفترة المطلوبة. سنتواصل معكم لتحديد موعد قريباً.\n\nمع التحية،\nمكتب رئيس الجامعة`;
} else {
  reply = `تحية طيبة ${n.from_name}،\n\nاستلمنا رسالتكم «${n.subject}» وأحلناها إلى المختصين في مكتب رئيس الجامعة.\n\nمع التحية،\nمكتب رئيس الجامعة`;
}
return [{ json: { status, reply, meeting_id, to: n.from_email, subject: 'رد: ' + n.subject, message_id: n.message_id,
  from_name: n.from_name, from_email: n.from_email, orig_subject: n.subject, body: n.body, parsed: JSON.stringify(n.parsed || {}) } }];
"""

SQL_INBOX_LOG = """INSERT INTO inbox_requests (message_id, from_name, from_email, subject, body, parsed, status, meeting_id, reply)
VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7, $8::int, $9) ON CONFLICT (message_id) DO NOTHING RETURNING id;"""

MAILPIT = "http://127.0.0.1:8025/api/v1"


def build_inbox():
    wf = WF("wfInbox000000001", "7. الطلبات الواردة بالبريد (معالجة ذاتية)")
    Y = 400
    wf.add("كل 20 ثانية", "n8n-nodes-base.scheduleTrigger", 1.2,
           {"rule": {"interval": [{"field": "seconds", "secondsInterval": 20}]}}, (0, Y))
    wf.add("فحص صندوق الوارد", "n8n-nodes-base.httpRequest", 4.2,
           {"method": "GET", "url": f"{MAILPIT}/search", "sendQuery": True,
            "queryParameters": {"parameters": [{"name": "query", "value": f"is:unread to:{OFFICE_EMAIL}"}, {"name": "limit", "value": "1"}]},
            "options": {}}, (220, Y))
    code(wf, "رسالة جديدة", JS_INBOX_LIST, (440, Y))
    wf.add("تعليمها كمقروءة", "n8n-nodes-base.httpRequest", 4.2,
           {"method": "PUT", "url": f"{MAILPIT}/messages", "sendBody": True, "specifyBody": "json",
            "jsonBody": "={{ JSON.stringify({ IDs: [$json.id], Read: true }) }}", "options": {}}, (660, Y), executeOnce=True)
    wf.add("قراءة نص الرسالة", "n8n-nodes-base.httpRequest", 4.2,
           {"method": "GET", "url": f"={MAILPIT}/message/{{{{ $('رسالة جديدة').first().json.id }}}}", "options": {}}, (880, Y))
    code(wf, "تجهيز الرسالة", JS_INBOX_PROMPT, (1100, Y))
    llm_chain(wf, "فهم الرسالة", "={{ $json.prompt }}", SYSTEM_INBOX, (1320, Y))
    ollama_model(wf, "Ollama qwen2.5 (JSON)", (1320, Y + 220), json_mode=True)
    code(wf, "فهم الطلب الوارد", JS_INBOX_NORMALIZE, (1640, Y))
    pg(wf, "تسجيل المرسل", SQL_SENDER, "={{ [ $json.from_email, $json.from_name, $json.role ] }}", (1860, Y))
    pg(wf, "فحص التوفر واقتراح الأوقات", SQL_PLAN,
       "={{ [ [$json.contact_id], $('فهم الطلب الوارد').item.json.minutes, $('فهم الطلب الوارد').item.json.start, $('فهم الطلب الوارد').item.json.from, $('فهم الطلب الوارد').item.json.to ] }}",
       (2080, Y))
    code(wf, "القرار", JS_INBOX_DECIDE, (2300, Y))
    if_node(wf, "هل نحجز؟", cond("={{ $json.book }}", "boolean", "true"), (2520, Y))
    pg(wf, "حجز الموعد وإرسال الدعوة", """SELECT book_meeting($1, $2::int[], $3::timestamptz, $4::int, NULL, 'email', $5) AS r;""",
       "={{ [ $json.title, $json.people, $json.start, $json.minutes, $json.body ] }}", (2760, Y - 120), always=False)
    code(wf, "صياغة الرد", JS_INBOX_REPLY, (2980, Y))
    email(wf, "الرد على المرسل", "={{ $json.to }}", "={{ $json.subject }}",
          "={{ '<div dir=\"rtl\" style=\"font-family:Tahoma;font-size:15px;line-height:1.8\">' + $json.reply.replace(/\\n/g, '<br>') + '</div>' }}", (3200, Y - 120))
    pg(wf, "أرشفة الطلب", SQL_INBOX_LOG,
       "={{ [ $('صياغة الرد').item.json.message_id, $('صياغة الرد').item.json.from_name, $('صياغة الرد').item.json.from_email, $('صياغة الرد').item.json.orig_subject, $('صياغة الرد').item.json.body, $('صياغة الرد').item.json.parsed, $('صياغة الرد').item.json.status, $('صياغة الرد').item.json.meeting_id, $('صياغة الرد').item.json.reply ] }}",
       (3420, Y - 120), always=False)
    for a, b_ in [("كل 20 ثانية", "فحص صندوق الوارد"), ("فحص صندوق الوارد", "رسالة جديدة"), ("رسالة جديدة", "تعليمها كمقروءة"),
                  ("تعليمها كمقروءة", "قراءة نص الرسالة"), ("قراءة نص الرسالة", "تجهيز الرسالة"), ("تجهيز الرسالة", "فهم الرسالة"),
                  ("فهم الرسالة", "فهم الطلب الوارد"), ("فهم الطلب الوارد", "تسجيل المرسل"), ("تسجيل المرسل", "فحص التوفر واقتراح الأوقات"),
                  ("فحص التوفر واقتراح الأوقات", "القرار"), ("القرار", "هل نحجز؟"), ("حجز الموعد وإرسال الدعوة", "صياغة الرد"),
                  ("صياغة الرد", "الرد على المرسل"), ("الرد على المرسل", "أرشفة الطلب")]:
        wf.link(a, b_)
    wf.link("Ollama qwen2.5 (JSON)", "فهم الرسالة", kind="ai_languageModel")
    wf.link("هل نحجز؟", "حجز الموعد وإرسال الدعوة", 0)
    wf.link("هل نحجز؟", "صياغة الرد", 1)
    wf.note("## 📥 السكرتيرة تعمل وحدها\nكل 20 ثانية تفحص بريد مكتب الرئيس. إذا طلب أحدهم موعداً: تفهم الرسالة، وتسجّل المرسل، وتبحث عن **أنسب وقت يحترم تفضيلات الرئيس**، وتحجزه، وترد على المرسل وترسل له الدعوة، **دون أن يتدخل أحد**.",
            (-20, Y - 300), w=1100, h=200, color=3)
    wf.save("07_inbox.json")


if __name__ == "__main__":
    build_assistant(); build_reminders(); build_documents(); build_knowledge(); build_ui(); build_contacts(); build_inbox()
