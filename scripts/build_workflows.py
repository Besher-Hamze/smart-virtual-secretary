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
COLLECTION = "clinic_knowledge"
TZ = "Asia/Damascus"
SECRETARY_EMAIL = "secretary@clinic.local"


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
                   "messages": {"messageValues": [{"type": "SystemMessagePromptTemplate", "message": system}]}}, pos)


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
# 1) سير العمل الرئيسي: فهم الطلب وتنفيذه
# =====================================================================================
SYSTEM_NLU = """أنت وحدة فهم اللغة الطبيعية في نظام سكرتيرة آلية لعيادة. حلّل رسالة المستخدم (فصحى أو عامية) وأرجع كائن JSON واحداً فقط بدون أي شرح.

المفاتيح المطلوبة دائماً:
intent, patient_name, doctor_id, date, time, new_date, new_time, task_title, priority, reminder_text, in_minutes, reply

قيم intent المسموحة:
- book_appointment: حجز موعد جديد لمريض عند طبيب.
- cancel_appointment: إلغاء موعد مريض.
- reschedule_appointment: تأجيل أو تغيير موعد موجود. date و time للموعد القديم إن ذُكرا، و new_date و new_time للموعد الجديد.
- list_appointments: السؤال عن المواعيد أو الجدول في يوم ما، أو مواعيد مريض أو طبيب معين.
- check_availability: السؤال عن الأوقات المتاحة أو الفاضية للحجز عند طبيب في يوم ما. أما السؤال عن مَن يعالج حالة ما أو عن أيام وساعات دوام الطبيب فهو question.
- add_task: تسجيل مهمة أو عمل مطلوب. task_title نص المهمة، و priority إحدى القيم high أو normal أو low.
- list_tasks: عرض المهام.
- complete_task: إنهاء مهمة أو تعليمها كمنجزة. task_title نص المهمة.
- set_reminder: طلب تذكير. reminder_text نص التذكير، و in_minutes للمدة النسبية (بعد ربع ساعة تعني 15، بعد ساعتين تعني 120)، أو date و time لوقت محدد.
- list_reminders: عرض التذكيرات.
- question: سؤال عن العيادة أو الأطباء أو الخدمات أو الأسعار أو التأمين أو الدوام أو السياسات أو العنوان.
- smalltalk: تحية أو شكر أو كلام عام، وضع في reply رداً قصيراً لطيفاً بالعربية.

قواعد الاستخراج:
- date و new_date بصيغة YYYY-MM-DD وتؤخذ من التقويم المرفق فقط (اليوم، بكرا، بعد بكرا، أسماء أيام الأسبوع).
- time و new_time بصيغة HH:MM بنظام 24 ساعة. كلمات المساء والعصر وبعد الظهر تعني إضافة 12 ساعة.
- doctor_id هو رقم الطبيب من قائمة الأطباء حسب اسمه أو اختصاصه أو الكلمات الدالة عليه.
- patient_name هو اسم المريض فقط بدون كلمة المريض.
- إذا كانت الرسالة تكملة لطلب سابق فاستخدم آخر تبادل في المحادثة لإكمال الحقول.
- أي معلومة غير مذكورة قيمتها null. لا تخترع أسماء أو أوقات."""

JS_PREPARE = r"""
// يجهّز السياق للنموذج اللغوي: قائمة الأطباء + تقويم الأيام القادمة + آخر تبادل في المحادثة
const body = $('استقبال الطلب').first().json.body || {};
const text = String(body.text || '').trim();
const { doctors, last_turn } = $input.first().json;
const DAYS = ['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت'];
const now = DateTime.now().setZone('Asia/Damascus');
const cal = [];
for (let i = 0; i < 14; i++) {
  const d = now.plus({ days: i });
  const tag = i === 0 ? ' (اليوم)' : i === 1 ? ' (غداً / بكرا)' : i === 2 ? ' (بعد غد / بعد بكرا)' : i >= 7 ? ' (الأسبوع الذي بعده)' : '';
  cal.push(`${DAYS[d.weekday % 7]} ${d.toISODate()}${tag}`);
}
const docs = (doctors || []).map(d => `${d.id}: ${d.name} - ${d.specialty} (${d.keywords})`).join('\n');
let history = '';
if (last_turn) history = `آخر تبادل في المحادثة:\nالمستخدم: ${last_turn.user_text}\nالسكرتيرة: ${String(last_turn.reply || '').slice(0, 300)}\n\n`;
const prompt = `الأطباء:\n${docs}\n\nالتقويم:\n${cal.join('\n')}\nالساعة الآن: ${now.toFormat('HH:mm')}\n\n${history}رسالة المستخدم: ${text}`;
return [{ json: { text, session_id: body.session_id || 'default', channel: body.channel || 'text',
  started: Date.now(), today: now.toISODate(), now_iso: now.toISO(), doctors, last_turn, prompt } }];
"""

JS_NORMALIZE = r"""
// يتحقق من مخرجات النموذج ويطبّعها: النية، الطبيب، التاريخ والوقت، والحقول الناقصة
const ctx = $('تجهيز السياق والتقويم').first().json;
const inp = $input.first().json;
const raw = typeof inp.text === 'string' ? inp.text : JSON.stringify(inp.text ?? inp);
let x = inp.intent ? inp : (typeof inp.text === 'object' && inp.text ? inp.text : {});
if (!x.intent) try { x = JSON.parse(raw); } catch (e) {
  const m = raw.match(/\{[\s\S]*\}/); try { x = m ? JSON.parse(m[0]) : {}; } catch (e2) { x = {}; }
}
const text = ctx.text;
const now = DateTime.fromISO(ctx.now_iso, { zone: 'Asia/Damascus' });
const AR = '٠١٢٣٤٥٦٧٨٩';
const deAr = s => String(s).replace(/[٠-٩]/g, d => AR.indexOf(d));
const clean = v => {
  if (v === undefined || v === null) return null;
  if (typeof v === 'string') { const t = deAr(v).trim(); return (t === '' || /^(null|none|undefined)$/i.test(t)) ? null : t; }
  return v;
};
const KEYS = ['intent','patient_name','doctor_id','date','time','new_date','new_time','task_title','priority','reminder_text','in_minutes','reply'];
let f = {}; for (const k of KEYS) f[k] = clean(x[k]);

const INTENTS = ['book_appointment','cancel_appointment','reschedule_appointment','list_appointments','check_availability',
  'add_task','list_tasks','complete_task','set_reminder','list_reminders','question','smalltalk'];
if (!INTENTS.includes(f.intent)) f.intent = 'unknown';

// تفسير التعابير الزمنية الشائعة بشكل حتمي (لا نعتمد على النموذج في حساب التاريخ)
const DAYN = [['الأحد','الاحد'], ['الاثنين','الإثنين','الاتنين','التنين'], ['الثلاثاء','الثلاثا','التلاتا','التلاتاء'],
  ['الأربعاء','الاربعاء','الأربعا','الاربعا'], ['الخميس'], ['الجمعة','الجمعه'], ['السبت']];
const dateFromText = t => {
  const found = [];
  if (/بعد\s*(بكرا|بكرة|بكره|غد|غداً|غدا)/.test(t)) found.push(now.plus({ days: 2 }));
  else if (/(بكرا|بكرة|بكره|غداً|غدا|الغد)/.test(t)) found.push(now.plus({ days: 1 }));
  if (/اليوم/.test(t)) found.push(now);
  const nextWeek = /(الأسبوع|الاسبوع|الجمعة|الجمعه)\s*(الجاي|القادم|المقبل|الجاية|اللي بعدو)|بعد أسبوع|بعد اسبوع/.test(t);
  DAYN.forEach((names, dow) => {
    if (names.some(n => t.includes(n))) {
      let diff = (dow - (now.weekday % 7) + 7) % 7; if (diff === 0) diff = 7; if (nextWeek && diff < 7) diff += 7;
      found.push(now.plus({ days: diff }));
    }
  });
  return found.length === 1 ? found[0].toISODate() : null;
};
const textDate = dateFromText(text);
// حماية من الهلوسة: لا نقبل تاريخاً أو وقتاً لم يُذكر في النص
const hasDate = textDate !== null || /\d{1,2}\s*[\/\-.]\s*\d{1,2}|\d{4}-\d{2}-\d{2}|تاريخ/.test(text);
const hasTime = /\d|[٠-٩]|ساع|الظهر|العصر|المسا|الصبح|صباح|مساء|ونص|وربع|واحدة|ثنتين|تنتين|ثلاث|تلات|أربع|اربع|خمس|ست|سبع|ثمان|تمان|تسع|عشر/.test(text);
if (!hasDate) { f.date = null; f.new_date = null; }
if (!hasTime) { f.time = null; f.new_time = null; }

// دمج طلب سابق ناقص (عندما سألت السكرتيرة عن معلومة ناقصة)
const last = ctx.last_turn;
const pending = last && last.intent === 'clarify' && last.extracted && last.extracted.pending_intent ? last.extracted : null;
if (pending && (f.intent === pending.pending_intent || ['unknown', 'smalltalk'].includes(f.intent))) {
  const merged = { ...(pending.fields || {}) };
  for (const k of KEYS) if (f[k] !== null && k !== 'intent') merged[k] = f[k];
  f = { ...merged, intent: pending.pending_intent };
}

const isDate = d => typeof d === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(d);
const normTime = t => {
  if (t === null || t === undefined) return null;
  const m = String(t).match(/(\d{1,2})(?:[:.](\d{1,2}))?/); if (!m) return null;
  let h = +m[1], mi = +(m[2] || 0);
  const am = /(صباح|الصبح|صبح|فجر|\bam\b)/i.test(text);
  if (h >= 1 && h <= 7 && !am) h += 12;               // في العيادة: الساعة 4 تعني 4 عصراً
  if (h > 23 || mi > 59) return null;
  return String(h).padStart(2, '0') + ':' + String(mi).padStart(2, '0');
};
for (const k of ['date', 'new_date']) if (!isDate(f[k])) f[k] = null;


if (textDate && f.intent !== 'reschedule_appointment') f.date = textDate;
f.time = normTime(f.time); f.new_time = normTime(f.new_time);
if (f.in_minutes !== null) { f.in_minutes = parseInt(f.in_minutes, 10); if (!(f.in_minutes > 0)) f.in_minutes = null; }
if (f.patient_name) f.patient_name = String(f.patient_name).replace(/^(المريض|المريضة|للمريض|للمريضة|السيد|السيدة)\s+/, '').trim();
if (!['high', 'normal', 'low'].includes(f.priority)) f.priority = /(عاجل|ضروري|مهم جدا|مهمة جدا|أولوية عالية|اولوية عالية)/.test(text) ? 'high' : 'normal';

// تحديد الطبيب: من رقم النموذج، وإلا من الكلمات الدالة في النص
const docs = ctx.doctors || [];
let doctor = f.doctor_id !== null ? docs.find(d => d.id === Number(f.doctor_id)) || null : null;
if (!doctor && ['book_appointment', 'check_availability', 'list_appointments'].includes(f.intent)) {
  doctor = docs.find(d => text.includes(d.name.replace('د. ', ''))) ||
           docs.find(d => d.keywords.split('،').map(s => s.trim()).filter(Boolean).some(k => text.includes(k))) || null;
}
f.doctor_id = doctor ? doctor.id : null;

const iso = (d, t) => `${d}T${t}:00+03:00`;
const out = { intent: f.intent, f, doctor, missing: [], reply: f.reply || null };
const need = (cond, label) => { if (cond) out.missing.push(label); };
const today = ctx.today;

switch (f.intent) {
  case 'book_appointment':
    need(!f.patient_name, 'اسم المريض'); need(!doctor, 'الطبيب أو الاختصاص'); need(!f.date, 'اليوم'); need(!f.time, 'الساعة');
    if (f.date && f.time) out.starts_at = iso(f.date, f.time);
    break;
  case 'cancel_appointment':
    need(!f.patient_name, 'اسم المريض'); break;
  case 'reschedule_appointment':
    // إذا وضع النموذج الوقت الجديد في date/time فهو الموعد الجديد
    if (!f.new_date && !f.new_time) { f.new_date = f.date; f.new_time = f.time; f.date = null; f.time = null; }
    need(!f.patient_name, 'اسم المريض'); need(!f.new_time && !f.new_date, 'الموعد الجديد');
    break;
  case 'list_appointments':
    if (!f.date && !f.patient_name) f.date = today;
    break;
  case 'check_availability':
    need(!doctor, 'الطبيب أو الاختصاص'); if (!f.date) f.date = today; break;
  case 'add_task':
    need(!f.task_title, 'نص المهمة');
    if (f.date) out.due_at = iso(f.date, f.time || '09:00');
    break;
  case 'complete_task':
    need(!f.task_title, 'اسم المهمة'); break;
  case 'set_reminder': {
    if (!f.reminder_text) f.reminder_text = text.replace(/^(ذكري?ني|ذكّريني|ذكرني|فكريني)\s*/, '');
    if (f.in_minutes) { out.remind_at = now.plus({ minutes: f.in_minutes }).toISO(); f.date = null; f.time = null; }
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
  const what = { book_appointment: 'حجز الموعد', cancel_appointment: 'إلغاء الموعد', reschedule_appointment: 'تعديل الموعد',
    check_availability: 'معرفة الأوقات المتاحة', add_task: 'تسجيل المهمة', complete_task: 'إنهاء المهمة', set_reminder: 'ضبط التذكير' }[f.intent];
  out.reply = `حتى أكمل ${what} أحتاج إلى معرفة: ${out.missing.join('، ')}.`;
  out.pending_intent = f.intent;
  out.intent = 'clarify';
}
if (out.intent === 'unknown')
  out.reply = 'لم أفهم الطلب تماماً. أستطيع حجز المواعيد وإلغاءها وتعديلها، وعرض الجدول والأوقات المتاحة، وتسجيل المهام، وضبط التذكيرات، والإجابة عن أسئلة العيادة.';
if (out.intent === 'smalltalk' && !out.reply) out.reply = 'أهلاً بك! كيف أستطيع المساعدة؟';

// ما يُعرض في الواجهة تحت "ما فهمته السكرتيرة"
out.extracted = { intent: f.intent, patient_name: f.patient_name, doctor: doctor ? `${doctor.name} (${doctor.specialty})` : null,
  date: f.date, time: f.time, new_date: f.new_date, new_time: f.new_time, task_title: f.task_title,
  priority: f.intent === 'add_task' ? f.priority : null, reminder_text: f.intent === 'set_reminder' ? f.reminder_text : null,
  in_minutes: f.in_minutes, remind_at: out.remind_at ? DateTime.fromISO(out.remind_at).setZone('Asia/Damascus').toFormat('yyyy-MM-dd HH:mm') : null };
if (out.intent === 'clarify') { out.extracted.pending_intent = out.pending_intent; out.extracted.fields = f; }
out.focus_date = f.new_date || f.date || null;
return [{ json: out }];
"""

SQL_CONTEXT = """SELECT
  (SELECT json_agg(json_build_object('id', id, 'name', name, 'specialty', specialty, 'keywords', keywords,
          'work_days', work_days, 'ws', to_char(work_start, 'HH24:MI'), 'we', to_char(work_end, 'HH24:MI'), 'email', email) ORDER BY id)
     FROM doctors WHERE active) AS doctors,
  (SELECT row_to_json(c) FROM (
      SELECT user_text, reply, intent, extracted FROM chat_log
      WHERE session_id = $1 AND created_at > now() - interval '20 minutes'
      ORDER BY id DESC LIMIT 1) c) AS last_turn;"""

SQL_CHECK = "SELECT check_slot($1::int, $2::timestamptz) AS slot;"

SQL_BOOK = """-- حفظ الموعد: إيجاد المريض أو فتح ملف جديد، ثم الموعد، ثم تذكير للطبيب قبل الموعد بساعة
-- المطابقة: الاسم نفسه، أو بداية اسم مريض واحد فقط (مثل "سارة" -> "سارة علي")
WITH existing AS (
  SELECT id, full_name FROM (
    SELECT id, full_name, 1 AS rank FROM patients WHERE arnorm(full_name) = arnorm($1)
    UNION ALL
    SELECT id, full_name, 2 FROM patients
    WHERE arnorm(full_name) LIKE arnorm($1) || ' %'
      AND (SELECT count(*) FROM patients WHERE arnorm(full_name) LIKE arnorm($1) || ' %') = 1
  ) m ORDER BY rank LIMIT 1
), created AS (
  INSERT INTO patients (full_name) SELECT $1 WHERE NOT EXISTS (SELECT 1 FROM existing) RETURNING id, full_name
), p AS (
  SELECT id, full_name, false AS is_new FROM existing UNION ALL SELECT id, full_name, true FROM created
), a AS (
  INSERT INTO appointments (patient_id, doctor_id, starts_at, ends_at, source_text)
  SELECT p.id, $2::int, $3::timestamptz, $4::timestamptz, $5 FROM p RETURNING *
), r AS (
  INSERT INTO reminders (message, remind_at, recipient, appointment_id)
  SELECT 'تذكير: لديك موعد مع المريض ' || p.full_name || ' الساعة ' || to_char(a.starts_at, 'HH24:MI'),
         GREATEST(a.starts_at - interval '1 hour', now() + interval '1 minute'), $6, a.id
  FROM a, p RETURNING id, remind_at
)
SELECT a.id AS appointment_id, p.is_new, p.full_name AS patient, to_char(a.starts_at, 'YYYY-MM-DD') AS day, to_char(a.starts_at, 'HH24:MI') AS hm,
       to_char(r.remind_at, 'HH24:MI') AS remind_hm
FROM a, p, r;"""

SQL_CANCEL = """-- إلغاء أقرب موعد قادم للمريض (مع مطابقة مرنة للاسم العربي) وحذف تذكيره
WITH target AS (
  SELECT a.id FROM appointments a JOIN patients p ON p.id = a.patient_id
  WHERE a.status = 'scheduled' AND a.starts_at > now()
    AND (arnorm(p.full_name) LIKE '%' || arnorm($1) || '%' OR word_score(p.full_name, $1) >= 0.5)
    AND ($2::date IS NULL OR a.starts_at::date = $2::date)
    AND ($3::int IS NULL OR a.doctor_id = $3::int)
  ORDER BY word_score(p.full_name, $1) DESC, a.starts_at LIMIT 1
), upd AS (
  UPDATE appointments a SET status = 'cancelled' FROM target WHERE a.id = target.id RETURNING a.*
), del AS (
  DELETE FROM reminders r USING upd WHERE r.appointment_id = upd.id AND r.sent_at IS NULL
)
SELECT upd.id, p.full_name AS patient, d.name AS doctor, to_char(upd.starts_at, 'YYYY-MM-DD') AS day, to_char(upd.starts_at, 'HH24:MI') AS hm
FROM upd JOIN patients p ON p.id = upd.patient_id JOIN doctors d ON d.id = upd.doctor_id;"""

SQL_RESCHEDULE = "SELECT reschedule_appointment($1, $2::date, $3::date, $4::time) AS r;"

SQL_LIST_APPTS = """SELECT a.id, to_char(a.starts_at, 'YYYY-MM-DD') AS day, to_char(a.starts_at, 'HH24:MI') AS hm,
       p.full_name AS patient, d.name AS doctor, d.specialty
FROM appointments a JOIN patients p ON p.id = a.patient_id JOIN doctors d ON d.id = a.doctor_id
WHERE a.status = 'scheduled'
  AND (CASE WHEN $1::date IS NULL THEN a.starts_at >= now() ELSE a.starts_at::date = $1::date END)
  AND ($2::int IS NULL OR a.doctor_id = $2::int)
  AND ($3::text IS NULL OR arnorm(p.full_name) LIKE '%' || arnorm($3) || '%' OR word_score(p.full_name, $3) >= 0.5)
ORDER BY a.starts_at LIMIT 30;"""

SQL_FREE = "SELECT to_char(slot, 'HH24:MI') AS hm FROM free_slots($1::int, $2::date);"

SQL_ADD_TASK = """WITH t AS (
  INSERT INTO tasks (title, priority, due_at, source_text) VALUES ($1, $2, $3::timestamptz, $4) RETURNING *
), r AS (
  INSERT INTO reminders (message, remind_at, recipient, task_id)
  SELECT 'تذكير بمهمة: ' || t.title, t.due_at, $5, t.id FROM t WHERE t.due_at IS NOT NULL AND t.due_at > now()
  RETURNING id
)
SELECT t.id, t.title, t.priority, to_char(t.due_at, 'YYYY-MM-DD HH24:MI') AS due, (SELECT count(*) FROM r) AS reminders
FROM t;"""

SQL_LIST_TASKS = """SELECT id, title, priority, to_char(due_at, 'YYYY-MM-DD HH24:MI') AS due
FROM tasks WHERE status = 'open'
ORDER BY (priority = 'high') DESC, due_at NULLS LAST, id LIMIT 30;"""

SQL_DONE_TASK = """UPDATE tasks SET status = 'done'
WHERE id = (SELECT id FROM tasks WHERE status = 'open'
              AND (arnorm(title) LIKE '%' || arnorm($1) || '%' OR word_score(title, $1) >= 0.5)
            ORDER BY word_score(title, $1) DESC, id LIMIT 1)
RETURNING id, title;"""

SQL_REMINDER = """INSERT INTO reminders (message, remind_at, recipient) VALUES ($1, $2::timestamptz, $3)
RETURNING id, to_char(remind_at, 'YYYY-MM-DD') AS day, to_char(remind_at, 'HH24:MI') AS hm;"""

SQL_LIST_REM = """SELECT id, message, to_char(remind_at, 'YYYY-MM-DD') AS day, to_char(remind_at, 'HH24:MI') AS hm
FROM reminders WHERE sent_at IS NULL ORDER BY remind_at LIMIT 20;"""

SQL_LOG = """INSERT INTO chat_log (session_id, user_text, intent, extracted, reply, duration_ms)
VALUES ($1, $2, $3, $4::jsonb, $5, $6) RETURNING id;"""

JS_RAG_PROMPT = r"""
// RAG: دمج المقاطع المسترجعة من Qdrant مع سؤال المستخدم
const q = $('تجهيز السياق والتقويم').first().json.text;
const chunks = $input.all().map(i => i.json).filter(j => j.document && j.document.pageContent);
const context = chunks.map((c, i) => `[${i + 1}] ${c.document.pageContent}`).join('\n\n');
const sources = chunks.map(c => `${(c.document.metadata || {}).source || 'kb'} (${(c.score ?? 0).toFixed(2)})`);
const prompt = `المعلومات المسترجعة من قاعدة معرفة العيادة:\n${context || 'لا توجد معلومات.'}\n\nالسؤال: ${q}\n\nأجب بالعربية بإيجاز ودقة اعتماداً على المعلومات أعلاه فقط. إذا لم تجد الجواب فيها فقل إن المعلومة غير متوفرة لديك.`;
return [{ json: { prompt, sources } }];
"""

SYSTEM_QA = "أنت سكرتيرة عيادة الشفاء التخصصية. تجيبين عن أسئلة المراجعين والموظفين بالعربية بجمل قصيرة وواضحة، بالاعتماد فقط على المعلومات المسترجعة المعطاة."

JS_FORMAT = r"""
// صياغة الرد النهائي بالعربية حسب النية ونتيجة التنفيذ في قاعدة البيانات
const n = JSON.parse(JSON.stringify($('التحقق وتطبيع البيانات').first().json));
const ctx = $('تجهيز السياق والتقويم').first().json;
const rows = $input.all().map(i => i.json).filter(j => j && Object.keys(j).length);
const DAYS = ['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت'];
const run = name => { try { return $(name).first().json; } catch (e) { return null; } };
const dayName = d => { const dt = DateTime.fromISO(d); return `${DAYS[dt.weekday % 7]} ${dt.toFormat('d/M/yyyy')}`; };
const t12 = hm => { if (!hm) return ''; let [h, m] = hm.split(':').map(Number); const p = h < 12 ? 'صباحاً' : (h < 17 ? 'ظهراً' : 'مساءً');
  if (h > 12) h -= 12; if (h === 0) h = 12; return `${h}:${String(m).padStart(2, '0')} ${p}`; };
const dayRel = d => d === ctx.today ? 'اليوم' : dayName(d);
const workDays = arr => (arr || []).map(i => DAYS[i]).join('، ');
const f = n.f || {}; const doc = n.doctor;
let reply = n.reply || '';
let data = null;

switch (n.intent) {
  case 'book_appointment': {
    const slot = (run('التحقق من توفر الموعد') || {}).slot || {};
    const saved = rows.find(r => r.appointment_id);
    if (saved) {
      reply = `✅ تم حجز موعد للمريض ${saved.patient} مع ${slot.doctor} (${slot.specialty}) يوم ${dayName(saved.day)} الساعة ${t12(saved.hm)}.`;
      if (saved.is_new) reply += `\n🗂️ مريض جديد: تم فتح ملف له في النظام.`;
      reply += `\n🔔 سيصل تذكير بالبريد للطبيب الساعة ${t12(saved.remind_hm)}.`;
      data = saved;
    } else {
      const why = {
        past: 'هذا الوقت قد مضى.',
        day_off: `${slot.doctor} لا يداوم يوم ${DAYS[DateTime.fromISO(f.date).weekday % 7]}. أيام دوامه: ${workDays(slot.work_days)}.`,
        outside_hours: `الساعة ${t12(f.time)} خارج دوام ${slot.doctor} (من ${t12(slot.work_start)} إلى ${t12(slot.work_end)}).`,
        conflict: `هذا الوقت محجوز مسبقاً عند ${slot.doctor} للمريض ${slot.conflict_with}.`,
      }[slot.reason] || 'تعذر حجز هذا الموعد.';
      reply = `⚠️ ${why}`;
      if ((slot.suggestions || []).length)
        reply += `\nأقرب الأوقات المتاحة ${slot.suggest_day && slot.suggest_day !== f.date ? 'يوم ' + dayName(slot.suggest_day) : 'في نفس اليوم'}: ${slot.suggestions.map(t12).join('، ')}.\nهل أحجز أحدها؟`;
      n.focus_date = slot.suggest_day || f.date;
    }
    break;
  }
  case 'cancel_appointment': {
    const r = rows.find(x => x.id);
    reply = r ? `🗑️ تم إلغاء موعد المريض ${r.patient} مع ${r.doctor} يوم ${dayName(r.day)} الساعة ${t12(r.hm)}، وحُذف التذكير المرتبط به.`
              : `لم أجد موعداً قادماً للمريض ${f.patient_name}${f.date ? ' يوم ' + dayName(f.date) : ''}.`;
    if (r) n.focus_date = r.day;
    break;
  }
  case 'reschedule_appointment': {
    const r = (rows[0] || {}).r || {};
    if (r.ok) { reply = `🔁 تم نقل موعد المريض ${r.patient} مع ${r.doctor} من ${dayName(r.old_day)} ${t12(r.old_time)} إلى ${dayName(r.day)} الساعة ${t12(r.time)}.`; n.focus_date = r.day; }
    else if (r.reason === 'not_found') reply = `لم أجد موعداً قادماً للمريض ${f.patient_name}.`;
    else {
      const why = { past: 'الوقت الجديد قد مضى.', day_off: `${r.doctor} لا يداوم في ذلك اليوم.`,
        outside_hours: `الوقت الجديد خارج دوام ${r.doctor} (${t12(r.work_start)} - ${t12(r.work_end)}).`,
        conflict: `الوقت الجديد محجوز للمريض ${r.conflict_with}.` }[r.reason] || 'تعذر تعديل الموعد.';
      reply = `⚠️ ${why}` + ((r.suggestions || []).length ? `\nأوقات متاحة يوم ${dayName(r.suggest_day)}: ${r.suggestions.map(t12).join('، ')}.` : '');
    }
    break;
  }
  case 'list_appointments': {
    const list = rows.filter(x => x.hm);
    const who = [f.patient_name ? `للمريض ${f.patient_name}` : '', doc ? `عند ${doc.name}` : ''].filter(Boolean).join(' ');
    const when = f.date ? dayRel(f.date) : 'القادمة';
    if (!list.length) reply = `لا توجد مواعيد ${who} ${f.date ? dayRel(f.date) : 'قادمة'}.`.replace(/\s+/g, ' ');
    else {
      reply = `📅 ${['المواعيد', who, when].filter(Boolean).join(' ')} (${list.length}):\n` + list.map((a, i) =>
        `${i + 1}. ${f.date ? '' : dayName(a.day) + ' '}${t12(a.hm)} — ${a.patient} مع ${a.doctor} (${a.specialty})`).join('\n');
    }
    data = list;
    break;
  }
  case 'check_availability': {
    const list = rows.filter(x => x.hm).map(x => x.hm);
    const dow = DateTime.fromISO(f.date).weekday % 7;
    if (!doc.work_days.includes(dow)) reply = `${doc.name} لا يداوم يوم ${DAYS[dow]}. أيام دوامه: ${workDays(doc.work_days)}، من ${t12(doc.ws)} إلى ${t12(doc.we)}.`;
    else if (!list.length) reply = `لا توجد أوقات متاحة عند ${doc.name} ${dayRel(f.date)}.`;
    else reply = `🕒 الأوقات المتاحة عند ${doc.name} (${doc.specialty}) ${dayRel(f.date)} — ${list.length} موعد:\n${list.slice(0, 12).map(t12).join('، ')}${list.length > 12 ? '، ...' : ''}`;
    data = list;
    break;
  }
  case 'add_task': {
    const t = rows.find(x => x.id) || {};
    reply = `📝 تمت إضافة المهمة: "${t.title}"${t.priority === 'high' ? ' (أولوية عالية)' : ''}${t.due ? `، موعدها ${dayName(t.due.slice(0, 10))} ${t12(t.due.slice(11))}` : ''}.` +
            (Number(t.reminders) ? '\n🔔 سيصلك تذكير في وقتها.' : '');
    break;
  }
  case 'list_tasks': {
    const list = rows.filter(x => x.title);
    reply = list.length ? `📋 المهام المفتوحة (${list.length}):\n` + list.map((t, i) => `${i + 1}. ${t.title}${t.priority === 'high' ? ' 🔴' : ''}${t.due ? ' — ' + t.due : ''}`).join('\n')
                        : 'لا توجد مهام مفتوحة حالياً 👌';
    break;
  }
  case 'complete_task': {
    const t = rows.find(x => x.id);
    reply = t ? `✔️ تم تعليم المهمة "${t.title}" كمنجزة.` : `لم أجد مهمة مفتوحة باسم "${f.task_title}".`;
    break;
  }
  case 'set_reminder': {
    const r = rows.find(x => x.id) || {};
    reply = `🔔 تم ضبط تذكير "${f.reminder_text}" ${r.day === ctx.today ? 'اليوم' : 'يوم ' + dayName(r.day)} الساعة ${t12(r.hm)}، وسيصل بالبريد الإلكتروني.`;
    break;
  }
  case 'list_reminders': {
    const list = rows.filter(x => x.message);
    reply = list.length ? `🔔 التذكيرات القادمة:\n` + list.map((r, i) => `${i + 1}. ${dayRel(r.day)} ${t12(r.hm)} — ${r.message}`).join('\n') : 'لا توجد تذكيرات قادمة.';
    break;
  }
  case 'question': {
    reply = String((rows[0] || {}).text || '').trim() || 'المعلومة غير متوفرة لدي.';
    const rag = run('بناء سياق RAG');
    if (rag) n.extracted.rag_sources = rag.sources;
    break;
  }
}
const ms = Date.now() - ctx.started;
return [{ json: { reply, intent: n.intent, extracted: n.extracted, ms, focus_date: n.focus_date || null, data,
  session_id: ctx.session_id, text: ctx.text } }];
"""


def build_assistant():
    wf = WF("wfAssistant00001", "1. السكرتيرة الذكية - فهم الطلب وتنفيذه")
    X, Y = 0, 600
    webhook(wf, "استقبال الطلب", "assistant", "POST", (X, Y))
    pg(wf, "جلب الأطباء وسياق المحادثة", SQL_CONTEXT, "={{ [ $json.body.session_id || 'default' ] }}", (X + 220, Y))
    code(wf, "تجهيز السياق والتقويم", JS_PREPARE, (X + 440, Y))
    llm_chain(wf, "فهم الطلب واستخراج النية", "={{ $json.prompt }}", SYSTEM_NLU, (X + 660, Y))
    ollama_model(wf, "Ollama qwen2.5 (JSON)", (X + 660, Y + 220), json_mode=True)
    code(wf, "التحقق وتطبيع البيانات", JS_NORMALIZE, (X + 1000, Y))

    routes = [
        ("book_appointment", "حجز موعد"), ("cancel_appointment", "إلغاء موعد"), ("reschedule_appointment", "تعديل موعد"),
        ("list_appointments", "عرض الجدول"), ("check_availability", "الأوقات المتاحة"), ("add_task", "إضافة مهمة"),
        ("list_tasks", "عرض المهام"), ("complete_task", "إنهاء مهمة"), ("set_reminder", "ضبط تذكير"),
        ("list_reminders", "عرض التذكيرات"), ("question", "سؤال (RAG)")]
    rules = [{"conditions": conditions(cond("={{ $json.intent }}", "string", "equals", k)), "renameOutput": True, "outputKey": label}
             for k, label in routes]
    wf.add("توجيه حسب النية", "n8n-nodes-base.switch", 3.2,
           {"rules": {"values": rules}, "options": {"fallbackOutput": "extra", "renameFallbackOutput": "رد مباشر"}}, (X + 1220, Y))

    BX = X + 1520
    fmt = "صياغة الرد"
    rows_y = [Y - 700 + i * 125 for i in range(12)]
    # 0 حجز
    pg(wf, "التحقق من توفر الموعد", SQL_CHECK, "={{ [ $json.f.doctor_id, $json.starts_at ] }}", (BX, rows_y[0]))
    if_node(wf, "هل الموعد متاح؟", cond("={{ $json.slot.ok }}", "boolean", "true"), (BX + 220, rows_y[0]))
    pg(wf, "حفظ الموعد والتذكير", SQL_BOOK,
       "={{ [ $('التحقق وتطبيع البيانات').item.json.f.patient_name, $('التحقق وتطبيع البيانات').item.json.f.doctor_id, $json.slot.starts_at, $json.slot.ends_at, $('تجهيز السياق والتقويم').item.json.text, $json.slot.doctor_email ] }}",
       (BX + 440, rows_y[0] - 80), always=False)
    wf.link("التحقق من توفر الموعد", "هل الموعد متاح؟")
    wf.link("هل الموعد متاح؟", "حفظ الموعد والتذكير", 0)
    wf.link("هل الموعد متاح؟", fmt, 1)
    wf.link("حفظ الموعد والتذكير", fmt)
    # 1..9
    simple = [
        ("إلغاء الموعد", SQL_CANCEL, "={{ [ $json.f.patient_name, $json.f.date, $json.f.doctor_id ] }}"),
        ("تعديل الموعد", SQL_RESCHEDULE, "={{ [ $json.f.patient_name, $json.f.date, $json.f.new_date, $json.f.new_time ] }}"),
        ("جلب المواعيد", SQL_LIST_APPTS, "={{ [ $json.f.date, $json.f.doctor_id, $json.f.patient_name ] }}"),
        ("حساب الأوقات المتاحة", SQL_FREE, "={{ [ $json.f.doctor_id, $json.f.date ] }}"),
        ("حفظ المهمة", SQL_ADD_TASK, "={{ [ $json.f.task_title, $json.f.priority, $json.due_at || null, $('تجهيز السياق والتقويم').item.json.text, '" + SECRETARY_EMAIL + "' ] }}"),
        ("جلب المهام", SQL_LIST_TASKS, None),
        ("إنهاء المهمة", SQL_DONE_TASK, "={{ [ $json.f.task_title ] }}"),
        ("حفظ التذكير", SQL_REMINDER, "={{ [ $json.f.reminder_text, $json.remind_at, '" + SECRETARY_EMAIL + "' ] }}"),
        ("جلب التذكيرات", SQL_LIST_REM, None),
    ]
    wf.link("توجيه حسب النية", "التحقق من توفر الموعد", 0)
    for i, (nm, sql, prm) in enumerate(simple, start=1):
        pg(wf, nm, sql, prm, (BX, rows_y[i]))
        wf.link("توجيه حسب النية", nm, i)
        wf.link(nm, fmt)
    # 10 سؤال -> RAG
    qdrant_load(wf, "استرجاع من قاعدة المعرفة (Qdrant)", "={{ $('تجهيز السياق والتقويم').item.json.text }}", 4, (BX, rows_y[10]))
    embeddings(wf, "Embeddings bge-m3", (BX, rows_y[10] + 200))
    wf.link("Embeddings bge-m3", "استرجاع من قاعدة المعرفة (Qdrant)", kind="ai_embedding")
    code(wf, "بناء سياق RAG", JS_RAG_PROMPT, (BX + 300, rows_y[10]))
    llm_chain(wf, "توليد الإجابة", "={{ $json.prompt }}", SYSTEM_QA, (BX + 520, rows_y[10]))
    ollama_model(wf, "Ollama qwen2.5 (نص)", (BX + 520, rows_y[10] + 200), json_mode=False, temperature=0.2)
    wf.link("توجيه حسب النية", "استرجاع من قاعدة المعرفة (Qdrant)", 10)
    wf.link("استرجاع من قاعدة المعرفة (Qdrant)", "بناء سياق RAG")
    wf.link("بناء سياق RAG", "توليد الإجابة")
    wf.link("Ollama qwen2.5 (نص)", "توليد الإجابة", kind="ai_languageModel")
    wf.link("توليد الإجابة", fmt)
    # 11 fallback
    wf.link("توجيه حسب النية", fmt, 11)

    code(wf, fmt, JS_FORMAT, (BX + 900, Y))
    pg(wf, "حفظ سجل المحادثة", SQL_LOG,
       "={{ [ $json.session_id, $json.text, $json.intent, JSON.stringify($json.extracted), $json.reply, $json.ms ] }}", (BX + 1120, Y), always=False)
    respond_json(wf, "إرسال الرد", "={{ $('صياغة الرد').item.json }}", (BX + 1340, Y))

    wf.link("استقبال الطلب", "جلب الأطباء وسياق المحادثة")
    wf.link("جلب الأطباء وسياق المحادثة", "تجهيز السياق والتقويم")
    wf.link("تجهيز السياق والتقويم", "فهم الطلب واستخراج النية")
    wf.link("Ollama qwen2.5 (JSON)", "فهم الطلب واستخراج النية", kind="ai_languageModel")
    wf.link("فهم الطلب واستخراج النية", "التحقق وتطبيع البيانات")
    wf.link("التحقق وتطبيع البيانات", "توجيه حسب النية")
    wf.link(fmt, "حفظ سجل المحادثة")
    wf.link("حفظ سجل المحادثة", "إرسال الرد")

    wf.note("## 🧠 فهم اللغة الطبيعية\nيستقبل الطلب من الواجهة، ويجهّز التقويم وقائمة الأطباء، ثم يستخرج النموذج المحلي (Ollama) **النية والتاريخ والوقت والأسماء** بصيغة JSON.",
            (X - 20, Y - 230), w=1000, h=170, color=5)
    wf.note("## ⚙️ التنفيذ الآلي\nكل نية تذهب إلى فرعها: التحقق من توفر الموعد وحفظه في PostgreSQL، المهام، التذكيرات، أو الإجابة عن الأسئلة عبر **RAG** (Qdrant + bge-m3).",
            (BX - 40, rows_y[0] - 260), w=900, h=170, color=4)
    wf.save("01_assistant.json")


# =====================================================================================
# 2) التذكيرات وجدول اليوم بالبريد
# =====================================================================================
SQL_DUE = """-- يحجز التذكيرات المستحقة ويعلّمها كمُرسلة (آمن عند التشغيل المتكرر)
UPDATE reminders SET sent_at = now()
WHERE id IN (SELECT id FROM reminders WHERE sent_at IS NULL AND remind_at <= now() ORDER BY remind_at LIMIT 20 FOR UPDATE SKIP LOCKED)
RETURNING id, message, recipient, to_char(remind_at, 'YYYY-MM-DD HH24:MI') AS at, appointment_id, task_id;"""

SQL_AGENDA = """SELECT d.name AS doctor, d.email,
       json_agg(json_build_object('hm', to_char(a.starts_at, 'HH24:MI'), 'patient', p.full_name) ORDER BY a.starts_at) AS items
FROM appointments a JOIN doctors d ON d.id = a.doctor_id JOIN patients p ON p.id = a.patient_id
WHERE a.status = 'scheduled' AND a.starts_at::date = current_date
GROUP BY d.name, d.email;"""

REMINDER_HTML = """=<div dir="rtl" style="font-family:Tahoma,Arial;font-size:15px">
<h2 style="color:#0f766e">🔔 تذكير من السكرتيرة الذكية</h2>
<p style="font-size:16px"><b>{{ $json.message }}</b></p>
<p style="color:#666">الموعد المجدول للتذكير: {{ $json.at }}</p>
<hr><p style="color:#999;font-size:12px">عيادة الشفاء التخصصية · أُرسل تلقائياً عبر N8N</p></div>"""

AGENDA_HTML = """=<div dir="rtl" style="font-family:Tahoma,Arial;font-size:15px">
<h2 style="color:#0f766e">📅 جدول مواعيدك اليوم — {{ $json.doctor }}</h2>
<table cellpadding="8" style="border-collapse:collapse">{{ $json.items.map(i => '<tr><td style="border-bottom:1px solid #eee"><b>' + i.hm + '</b></td><td style="border-bottom:1px solid #eee">' + i.patient + '</td></tr>').join('') }}</table>
<p>عدد المواعيد: {{ $json.items.length }}</p>
<hr><p style="color:#999;font-size:12px">عيادة الشفاء التخصصية · أُرسل تلقائياً عبر N8N</p></div>"""


def email(wf, name, to, subject, html, pos, attach=None):
    opts = {"appendAttribution": False}
    if attach:
        opts["attachments"] = attach
    return wf.add(name, "n8n-nodes-base.emailSend", 2.1,
                  {"fromEmail": "السكرتيرة الذكية <assistant@clinic.local>", "toEmail": to, "subject": subject,
                   "emailFormat": "html", "html": html, "options": opts}, pos, "smtp")


def build_reminders():
    wf = WF("wfReminders00001", "2. التذكيرات التلقائية وجدول اليوم")
    wf.add("كل دقيقة", "n8n-nodes-base.scheduleTrigger", 1.2,
           {"rule": {"interval": [{"field": "minutes", "minutesInterval": 1}]}}, (0, 300))
    pg(wf, "جلب التذكيرات المستحقة", SQL_DUE, None, (220, 300), always=False)
    filt(wf, "يوجد تذكير مستحق؟", "={{ $json.id }}", (440, 300))
    email(wf, "إرسال التذكير بالبريد", "={{ $json.recipient }}", "=🔔 تذكير: {{ $json.message }}", REMINDER_HTML, (660, 300))
    wf.link("كل دقيقة", "جلب التذكيرات المستحقة")
    wf.link("جلب التذكيرات المستحقة", "يوجد تذكير مستحق؟")
    wf.link("يوجد تذكير مستحق؟", "إرسال التذكير بالبريد")

    wf.add("كل صباح 8:00", "n8n-nodes-base.scheduleTrigger", 1.2,
           {"rule": {"interval": [{"field": "days", "daysInterval": 1, "triggerAtHour": 8, "triggerAtMinute": 0}]}}, (0, 560))
    pg(wf, "جدول اليوم لكل طبيب", SQL_AGENDA, None, (220, 560), always=False)
    filt(wf, "يوجد مواعيد اليوم؟", "={{ $json.email }}", (440, 560))
    email(wf, "إرسال الجدول للطبيب", "={{ $json.email }}", "=📅 جدول مواعيدك اليوم ({{ $json.items.length }})", AGENDA_HTML, (660, 560))
    wf.link("كل صباح 8:00", "جدول اليوم لكل طبيب")
    wf.link("جدول اليوم لكل طبيب", "يوجد مواعيد اليوم؟")
    wf.link("يوجد مواعيد اليوم؟", "إرسال الجدول للطبيب")
    wf.note("## 🔔 التذكيرات\nيفحص قاعدة البيانات كل دقيقة ويرسل التذكيرات التي حان وقتها بالبريد، وكل صباح يرسل لكل طبيب جدول مواعيده.",
            (-20, 60), w=700, h=180, color=6)
    wf.save("02_reminders.json")


# =====================================================================================
# 3) قراءة الأوراق وتوجيهها
# =====================================================================================
SYSTEM_DOC = """أنت موظف أرشيف في عيادة. تقرأ نص ورقة وتحدد محتواها والقسم المسؤول عنها. أرجع كائن JSON واحداً فقط بالمفاتيح:
doc_type, title, summary, patient_name, department_code, urgency

- doc_type: نوع الورقة بالعربية (مثل: فاتورة، نتيجة تحليل، تقرير أشعة، إحالة طبية، شكوى، طلب إجازة، عقد...).
- title: عنوان قصير للورقة.
- summary: ملخص من جملة أو جملتين بالعربية.
- patient_name: اسم المريض إن وُجد وإلا null.
- department_code: رمز القسم من القائمة المعطاة فقط، ويُختار حسب نوع الورقة وموضوعها وليس حسب القسم الذي يعمل فيه كاتبها. طلبات الإجازة والشكاوى والعقود والمراسلات الرسمية تذهب دائماً إلى admin.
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
const prompt = `الأقسام المتاحة:\n${list}\n\nقواعد التوجيه في العيادة (مسترجعة من قاعدة المعرفة):\n${rules}\n\nاسم الملف: ${doc.filename}\nنص الورقة:\n-----\n${doc.text || '(لا يوجد نص مقروء)'}\n-----`;
return [{ json: { prompt } }];
"""

JS_DOC_ROUTE = r"""
// يتحقق من التصنيف ويحدد القسم والبريد ويعيد إرفاق الملف الأصلي لإرساله
const inp = $input.first().json;
const raw = typeof inp.text === 'string' ? inp.text : JSON.stringify(inp.text ?? inp);
let x = inp.department_code ? inp : {}; if (!x.department_code) try { x = JSON.parse(raw); } catch (e) { const m = raw.match(/\{[\s\S]*\}/); try { x = m ? JSON.parse(m[0]) : {}; } catch (e2) {} }
const deps = $('جلب الأقسام').all().map(i => i.json);
const doc = $('توحيد نص الورقة').first().json;
const dep = deps.find(d => d.code === x.department_code) || deps.find(d => d.code === 'reception');
const nn = v => (v === null || v === undefined || String(v).trim() === '' || String(v) === 'null') ? null : String(v).trim();
const out = {
  doc_type: nn(x.doc_type) || 'مستند', title: nn(x.title) || doc.filename, summary: nn(x.summary) || '',
  patient_name: nn(x.patient_name), urgency: x.urgency === 'high' ? 'high' : 'normal',
  department_id: dep.id, department: dep.name, department_email: dep.email, filename: doc.filename, mime: doc.mime, text: doc.text,
};
return [{ json: out, binary: $('استقبال الورقة').first().binary }];
"""

SQL_DOC_SAVE = """INSERT INTO documents (filename, mime_type, doc_type, title, summary, patient_name, department_id, extracted_text, routed_at)
VALUES ($1, $2, $3, $4, $5, $6, $7::int, $8, now()) RETURNING id;"""

DOC_EMAIL_HTML = """=<div dir="rtl" style="font-family:Tahoma,Arial;font-size:15px">
<h2 style="color:#0f766e">📄 ورقة جديدة موجّهة إلى قسم {{ $json.department }}</h2>
<table cellpadding="6">
<tr><td><b>النوع</b></td><td>{{ $json.doc_type }}</td></tr>
<tr><td><b>العنوان</b></td><td>{{ $json.title }}</td></tr>
<tr><td><b>المريض</b></td><td>{{ $json.patient_name || '—' }}</td></tr>
<tr><td><b>الأهمية</b></td><td>{{ $json.urgency === 'high' ? '🔴 عاجلة' : 'عادية' }}</td></tr>
<tr><td><b>الملخص</b></td><td>{{ $json.summary }}</td></tr></table>
<p>الملف الأصلي مرفق بهذه الرسالة.</p>
<hr><p style="color:#999;font-size:12px">قرأتها ووجّهتها السكرتيرة الذكية تلقائياً عبر N8N</p></div>"""

JS_DOC_REPLY = r"""
const d = $('التحقق وتحديد الجهة').first().json;
const reply = `📄 قرأت الورقة "${d.filename}".\n• النوع: ${d.doc_type}\n• العنوان: ${d.title}` +
  (d.patient_name ? `\n• المريض: ${d.patient_name}` : '') +
  `\n• الملخص: ${d.summary}\n\n📨 تم توجيهها إلى قسم ${d.department} (${d.department_email})${d.urgency === 'high' ? ' كورقة عاجلة 🔴' : ''}، وحُفظت في الأرشيف.`;
return [{ json: { reply, extracted: { doc_type: d.doc_type, title: d.title, summary: d.summary, patient_name: d.patient_name,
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
       "={{ [ $json.filename, $json.mime, $json.doc_type, $json.title, $json.summary, $json.patient_name, $json.department_id, $json.text ] }}",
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
    wf.note("## 📄 قراءة الأوراق وتوجيهها\nيستخرج النص (PDF / صورة / نص)، ثم يسترجع قواعد التوجيه عبر RAG، ويحدد النموذج نوع الورقة والمريض والقسم، فيؤرشفها ويرسلها بالبريد للقسم المختص مع المرفق.",
            (-20, Y - 420), w=1100, h=180, color=3)
    wf.save("03_documents.json")


# =====================================================================================
# 4) بناء قاعدة المعرفة (RAG)
# =====================================================================================
SQL_KB = """SELECT 'doctor' AS source,
  'الطبيب ' || name || '، الاختصاص: ' || specialty || '. يعالج: ' || keywords || '. أيام الدوام: ' ||
  (SELECT string_agg((ARRAY['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت'])[d + 1], '، ' ORDER BY d) FROM unnest(work_days) d) ||
  '. ساعات الدوام من ' || to_char(work_start, 'HH24:MI') || ' إلى ' || to_char(work_end, 'HH24:MI') ||
  '. مدة الموعد ' || slot_minutes || ' دقيقة. البريد: ' || email AS text
FROM doctors WHERE active
UNION ALL
SELECT 'department', 'قسم ' || name || ' (الرمز ' || code || ') يستقبل الأوراق التالية: ' || handles || '. البريد: ' || email FROM departments;"""

JS_KB_FILE = r"""
// تقسيم ملف المعرفة إلى مقاطع حسب العناوين
const out = [];
for (const item of $input.all()) {
  const md = String(item.json.text || '');
  for (const sec of md.split(/\n(?=# )/)) {
    const t = sec.trim(); if (t.length > 20) out.push({ json: { source: 'clinic_info.md', text: t.replace(/^# /, '') } });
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
    pg(wf, "معلومات الأطباء والأقسام", SQL_KB, None, (460, 300), always=False)
    wf.add("قراءة ملف معلومات العيادة", "n8n-nodes-base.readWriteFile", 1,
           {"fileSelector": ROOT_FWD + "/knowledge/clinic_info.md", "options": {}}, (460, 520), executeOnce=True)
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
    wf.link("حذف المجموعة القديمة", "معلومات الأطباء والأقسام")
    wf.link("حذف المجموعة القديمة", "قراءة ملف معلومات العيادة")
    wf.link("قراءة ملف معلومات العيادة", "استخراج النص")
    wf.link("استخراج النص", "تقسيم إلى مقاطع")
    wf.link("معلومات الأطباء والأقسام", "دمج المصادر", inp=0)
    wf.link("تقسيم إلى مقاطع", "دمج المصادر", inp=1)
    wf.link("دمج المصادر", "تخزين في Qdrant")
    wf.link("Embeddings bge-m3", "تخزين في Qdrant", kind="ai_embedding")
    wf.link("محمّل المستندات", "تخزين في Qdrant", kind="ai_document")
    wf.link("مقسّم النص", "محمّل المستندات", kind="ai_textSplitter")
    wf.link("تخزين في Qdrant", "ملخص")
    wf.note("## 📚 قاعدة المعرفة (RAG)\nتجمع معلومات الأطباء والأقسام من PostgreSQL ومعلومات العيادة من ملف نصي، وتحوّلها إلى متجهات عبر **bge-m3** وتخزنها في **Qdrant**. تُشغَّل عند تغيير المعلومات.",
            (-20, 60), w=900, h=180, color=4)
    wf.save("04_knowledge.json")


# =====================================================================================
# 5) الواجهة: صفحة الويب + لوحة الجدول + تحويل الصوت إلى نص
# =====================================================================================
SQL_DASH = """SELECT json_build_object(
  'date', $1::date,
  'appointments', COALESCE((SELECT json_agg(json_build_object('id', a.id, 'time', to_char(a.starts_at, 'HH24:MI'), 'patient', p.full_name,
        'doctor', d.name, 'specialty', d.specialty, 'status', a.status) ORDER BY a.starts_at)
     FROM appointments a JOIN patients p ON p.id = a.patient_id JOIN doctors d ON d.id = a.doctor_id
     WHERE a.starts_at::date = $1::date), '[]'::json),
  'tasks', COALESCE((SELECT json_agg(json_build_object('id', id, 'title', title, 'priority', priority, 'status', status,
        'due', to_char(due_at, 'YYYY-MM-DD HH24:MI')) ORDER BY status DESC, (priority = 'high') DESC, id DESC)
     FROM (SELECT * FROM tasks ORDER BY id DESC LIMIT 40) t), '[]'::json),
  'reminders', COALESCE((SELECT json_agg(json_build_object('id', id, 'message', message, 'recipient', recipient,
        'time', to_char(remind_at, 'HH24:MI'), 'day', to_char(remind_at, 'YYYY-MM-DD'), 'sent', sent_at IS NOT NULL) ORDER BY remind_at DESC)
     FROM (SELECT * FROM reminders ORDER BY remind_at DESC LIMIT 40) r), '[]'::json),
  'documents', COALESCE((SELECT json_agg(json_build_object('id', x.id, 'filename', x.filename, 'title', x.title, 'doc_type', x.doc_type,
        'summary', x.summary, 'patient_name', x.patient_name, 'department', dp.name) ORDER BY x.id DESC)
     FROM (SELECT * FROM documents ORDER BY id DESC LIMIT 30) x LEFT JOIN departments dp ON dp.id = x.department_id), '[]'::json),
  'stats', json_build_object(
     'appointments', (SELECT count(*) FROM appointments WHERE status = 'scheduled' AND starts_at::date = $1::date),
     'open_tasks', (SELECT count(*) FROM tasks WHERE status = 'open'),
     'pending_reminders', (SELECT count(*) FROM reminders WHERE sent_at IS NULL),
     'documents', (SELECT count(*) FROM documents))
) AS d;"""

JS_STT = r"""
// تنظيف النص الناتج من Whisper
const j = $input.first().json;
let text = String(j.text || '').replace(/\[[^\]]*\]|\([^)]*\)/g, ' ').replace(/\s+/g, ' ').trim();
return [{ json: { text } }];
"""


def build_ui():
    wf = WF("wfInterface00001", "5. الواجهة ولوحة الجدول وتحويل الصوت")
    # app page
    webhook(wf, "فتح الواجهة", "app", "GET", (0, 200))
    wf.add("قراءة صفحة الواجهة", "n8n-nodes-base.readWriteFile", 1,
           {"fileSelector": ROOT_FWD + "/web/index.html", "options": {}}, (220, 200))
    wf.add("عرض الصفحة", "n8n-nodes-base.respondToWebhook", 1.1,
           {"respondWith": "binary", "options": {"responseHeaders": {"entries": [
               {"name": "Content-Type", "value": "text/html; charset=utf-8"}, {"name": "Cache-Control", "value": "no-store"}]}}}, (440, 200))
    wf.link("فتح الواجهة", "قراءة صفحة الواجهة")
    wf.link("قراءة صفحة الواجهة", "عرض الصفحة")
    # dashboard
    webhook(wf, "طلب لوحة الجدول", "dashboard", "GET", (0, 420))
    pg(wf, "جلب بيانات اليوم", SQL_DASH, "={{ [ /^\\d{4}-\\d{2}-\\d{2}$/.test($json.query.date || '') ? $json.query.date : $now.setZone('Asia/Damascus').toISODate() ] }}", (220, 420))
    respond_json(wf, "إرسال بيانات اللوحة", "={{ $json.d }}", (440, 420))
    wf.link("طلب لوحة الجدول", "جلب بيانات اليوم")
    wf.link("جلب بيانات اليوم", "إرسال بيانات اللوحة")
    # voice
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
    wf.note("## 🖥️ الواجهة\n- **/webhook/app** صفحة السكرتيرة\n- **/webhook/dashboard** بيانات الجدول\n- **/webhook/voice** تحويل الصوت إلى نص محلياً عبر Whisper",
            (-20, -40), w=700, h=200, color=7)
    wf.save("05_interface.json")


# =====================================================================================
# 6) إدارة الأطباء: عرض / إضافة وتعديل / حذف
# =====================================================================================
SQL_DOCTORS = """SELECT COALESCE(json_agg(x ORDER BY x.id), '[]'::json) AS doctors FROM (
  SELECT d.id, d.name, d.specialty, d.keywords, d.email, d.work_days,
         to_char(d.work_start, 'HH24:MI') AS work_start, to_char(d.work_end, 'HH24:MI') AS work_end, d.slot_minutes,
         (SELECT count(*) FROM appointments a WHERE a.doctor_id = d.id AND a.status = 'scheduled' AND a.starts_at::date = current_date) AS today,
         (SELECT count(*) FROM appointments a WHERE a.doctor_id = d.id AND a.status = 'scheduled' AND a.starts_at >= now()) AS upcoming
  FROM doctors d WHERE d.active
) x;"""

SQL_DOCTOR_SAVE = """-- إضافة طبيب جديد (بدون رقم) أو تعديل طبيب موجود (مع رقم)
WITH v AS (
  SELECT $1::int AS id, $2::text AS name, $3::text AS specialty, $4::text AS keywords, $5::text AS email,
         $6::int[] AS days, $7::time AS ws, $8::time AS we, $9::int AS slot
), upd AS (
  UPDATE doctors d SET name = v.name, specialty = v.specialty, keywords = v.keywords, email = v.email,
         work_days = v.days, work_start = v.ws, work_end = v.we, slot_minutes = v.slot
  FROM v WHERE d.id = v.id AND d.active RETURNING d.id, d.name, false AS created
), ins AS (
  INSERT INTO doctors (name, specialty, keywords, email, work_days, work_start, work_end, slot_minutes)
  SELECT name, specialty, keywords, email, days, ws, we, slot FROM v WHERE v.id IS NULL RETURNING id, name, true AS created
)
SELECT * FROM upd UNION ALL SELECT * FROM ins;"""

SQL_DOCTOR_DELETE = """-- لا يُحذف طبيب لديه مواعيد قادمة؛ والحذف "ناعم" للحفاظ على سجل المواعيد القديمة
WITH f AS (
  SELECT count(*) AS n FROM appointments WHERE doctor_id = $1::int AND status = 'scheduled' AND starts_at >= now()
), del AS (
  UPDATE doctors SET active = false WHERE id = $1::int AND active AND (SELECT n FROM f) = 0 RETURNING name
)
SELECT (SELECT name FROM del) AS deleted, (SELECT n FROM f) AS upcoming, (SELECT name FROM doctors WHERE id = $1::int) AS name;"""

JS_DOCTOR_VALIDATE = r"""
// التحقق من بيانات الطبيب القادمة من الواجهة وتجهيزها للحفظ
const b = $input.first().json.body || {};
const errors = [];
let name = String(b.name || '').trim().replace(/\s+/g, ' ');
if (!name) errors.push('اسم الطبيب');
name = name.replace(/^(الدكتورة|الدكتور|دكتورة|دكتور|د\s*\.?)\s*/, '');
if (name) name = 'د. ' + name;
const specialty = String(b.specialty || '').trim();
if (!specialty) errors.push('الاختصاص');
const days = [...new Set((Array.isArray(b.work_days) ? b.work_days : []).map(Number).filter(d => d >= 0 && d <= 6))].sort();
if (!days.length) errors.push('يوم دوام واحد على الأقل');
const hm = t => /^\d{2}:\d{2}$/.test(String(t || '')) ? String(t) : null;
const ws = hm(b.work_start), we = hm(b.work_end);
if (!ws || !we || ws >= we) errors.push('ساعة بداية الدوام قبل ساعة نهايته');
const slot = parseInt(b.slot_minutes, 10);
if (!(slot >= 10 && slot <= 120)) errors.push('مدة الموعد بين 10 و 120 دقيقة');
const email = String(b.email || '').trim() || 'doctors@clinic.local';
if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) errors.push('بريد إلكتروني صحيح');
const base = specialty.replace(/^(طب|الطب|الأمراض|امراض|أمراض)\s+/, '');
const keywords = String(b.keywords || '').trim() || [specialty, base, 'دكتور ' + base].filter((v, i, a) => v && a.indexOf(v) === i).join('، ');
const id = Number.isInteger(Number(b.id)) && Number(b.id) > 0 ? Number(b.id) : null;
return [{ json: { ok: errors.length === 0, errors, id, name, specialty, keywords, email,
  days: '{' + days.join(',') + '}', ws, we, slot } }];
"""

JS_DOCTOR_SAVED = r"""
const r = $input.first().json;
const v = $('التحقق من بيانات الطبيب').first().json;
if (!r.id) return [{ json: { ok: false, message: 'لم أجد هذا الطبيب لتعديله.' } }];
return [{ json: { ok: true, id: r.id, message: r.created ? `✅ تمت إضافة ${r.name} (${v.specialty})، وأصبح متاحاً للحجز عبر المحادثة.` : `✅ تم تحديث بيانات ${r.name}.` } }];
"""

JS_DOCTOR_DELETED = r"""
const r = $input.first().json;
if (r.deleted) return [{ json: { ok: true, message: `🗑️ تم حذف ${r.deleted} من قائمة الأطباء. مواعيده السابقة محفوظة في السجل.` } }];
if (Number(r.upcoming) > 0) return [{ json: { ok: false, message: `لا يمكن حذف ${r.name} لأن لديه ${r.upcoming} موعد قادم. ألغِ مواعيده أو انقلها أولاً.` } }];
return [{ json: { ok: false, message: 'لم أجد هذا الطبيب.' } }];
"""


def build_doctors():
    wf = WF("wfDoctors0000001", "6. إدارة الأطباء")
    # عرض
    webhook(wf, "طلب قائمة الأطباء", "doctors", "GET", (0, 200))
    pg(wf, "جلب الأطباء", SQL_DOCTORS, None, (220, 200))
    respond_json(wf, "إرسال القائمة", "={{ $json }}", (440, 200))
    wf.link("طلب قائمة الأطباء", "جلب الأطباء")
    wf.link("جلب الأطباء", "إرسال القائمة")
    # إضافة / تعديل
    Y = 480
    webhook(wf, "حفظ طبيب", "doctors-save", "POST", (0, Y))
    code(wf, "التحقق من بيانات الطبيب", JS_DOCTOR_VALIDATE, (220, Y))
    if_node(wf, "البيانات صحيحة؟", cond("={{ $json.ok }}", "boolean", "true"), (440, Y))
    pg(wf, "حفظ في قاعدة البيانات", SQL_DOCTOR_SAVE,
       "={{ [ $json.id, $json.name, $json.specialty, $json.keywords, $json.email, $json.days, $json.ws, $json.we, $json.slot ] }}",
       (680, Y - 100))
    code(wf, "رسالة الحفظ", JS_DOCTOR_SAVED, (900, Y - 100))
    respond_json(wf, "رد الحفظ", "={{ $json }}", (1120, Y - 100))
    wf.add("تحديث قاعدة المعرفة (RAG)", "n8n-nodes-base.httpRequest", 4.2,
           {"method": "GET", "url": "http://127.0.0.1:5678/webhook/ingest", "options": {"timeout": 300000}}, (1340, Y - 100),
           onError="continueRegularOutput")
    respond_json(wf, "رد بالأخطاء", "={{ { ok: false, message: 'يرجى إكمال: ' + $json.errors.join('، ') } }}", (680, Y + 100))
    wf.link("حفظ طبيب", "التحقق من بيانات الطبيب")
    wf.link("التحقق من بيانات الطبيب", "البيانات صحيحة؟")
    wf.link("البيانات صحيحة؟", "حفظ في قاعدة البيانات", 0)
    wf.link("البيانات صحيحة؟", "رد بالأخطاء", 1)
    wf.link("حفظ في قاعدة البيانات", "رسالة الحفظ")
    wf.link("رسالة الحفظ", "رد الحفظ")
    wf.link("رد الحفظ", "تحديث قاعدة المعرفة (RAG)")
    # حذف
    Y2 = 800
    webhook(wf, "حذف طبيب", "doctors-delete", "POST", (0, Y2))
    pg(wf, "الحذف إن لم يكن لديه مواعيد قادمة", SQL_DOCTOR_DELETE, "={{ [ $json.body.id ] }}", (220, Y2))
    code(wf, "رسالة الحذف", JS_DOCTOR_DELETED, (440, Y2))
    respond_json(wf, "رد الحذف", "={{ $json }}", (660, Y2))
    wf.add("تحديث قاعدة المعرفة بعد الحذف", "n8n-nodes-base.httpRequest", 4.2,
           {"method": "GET", "url": "http://127.0.0.1:5678/webhook/ingest", "options": {"timeout": 300000}}, (880, Y2),
           onError="continueRegularOutput")
    wf.link("حذف طبيب", "الحذف إن لم يكن لديه مواعيد قادمة")
    wf.link("الحذف إن لم يكن لديه مواعيد قادمة", "رسالة الحذف")
    wf.link("رسالة الحذف", "رد الحذف")
    wf.link("رد الحذف", "تحديث قاعدة المعرفة بعد الحذف")
    wf.note("## 👨‍⚕️ إدارة الأطباء\nعرض الأطباء، وإضافتهم وتعديلهم من الواجهة مع التحقق من البيانات، وحذفهم إذا لم تكن لديهم مواعيد قادمة. بعد كل تغيير تُحدَّث قاعدة المعرفة (RAG) تلقائياً حتى تعرف السكرتيرة الطبيب الجديد.",
            (-20, -40), w=900, h=180, color=5)
    wf.save("06_doctors.json")


if __name__ == "__main__":
    build_assistant(); build_reminders(); build_documents(); build_knowledge(); build_ui(); build_doctors()
