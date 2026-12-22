-- منطق الجدولة: تستدعيه عقد Postgres داخل سير العمل في N8N
SET client_encoding = 'UTF8';

-- ===================================================================== أدوات نصية
-- توحيد الكتابة العربية: الهمزات، التاء المربوطة، الألف المقصورة، التشكيل
CREATE OR REPLACE FUNCTION arnorm(t TEXT) RETURNS TEXT IMMUTABLE LANGUAGE sql AS $$
  SELECT trim(regexp_replace(translate(COALESCE(t, ''), 'أإآىةًٌٍَُِّْـ', 'ااايه'), '\s+', ' ', 'g'))
$$;

-- نسبة كلمات الاستعلام الموجودة في النص (بعد حذف «ال» التعريف)
CREATE OR REPLACE FUNCTION word_score(a TEXT, b TEXT) RETURNS FLOAT IMMUTABLE LANGUAGE sql AS $$
  WITH q AS (SELECT DISTINCT regexp_replace(w, '^(وال|بال|لل|ال)', '') AS w
             FROM regexp_split_to_table(arnorm(b), '\s+') w WHERE length(w) > 1),
       t AS (SELECT DISTINCT regexp_replace(w, '^(وال|بال|لل|ال)', '') AS w
             FROM regexp_split_to_table(arnorm(a), '\s+') w)
  SELECT CASE WHEN count(*) = 0 THEN 0
              ELSE (count(*) FILTER (WHERE q.w IN (SELECT w FROM t)))::float / count(*) END
  FROM q
$$;

CREATE OR REPLACE FUNCTION ar_day(d INT) RETURNS TEXT IMMUTABLE LANGUAGE sql AS $$
  SELECT (ARRAY['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت'])[d + 1]
$$;

CREATE OR REPLACE FUNCTION boss_id() RETURNS INT STABLE LANGUAGE sql AS $$
  SELECT id FROM contacts WHERE is_boss LIMIT 1
$$;

-- قيمة تفضيل فعّال (الأحدث)
CREATE OR REPLACE FUNCTION pref(p_kind TEXT) RETURNS TEXT STABLE LANGUAGE sql AS $$
  SELECT COALESCE(value, 'on') FROM preferences WHERE active AND kind = p_kind ORDER BY id DESC LIMIT 1
$$;

-- الرئيس يُضاف دائماً إلى المشاركين
CREATE OR REPLACE FUNCTION with_boss(p INT[]) RETURNS INT[] STABLE LANGUAGE sql AS $$
  SELECT ARRAY(SELECT DISTINCT x FROM unnest(COALESCE(p, '{}') || boss_id()) x WHERE x IS NOT NULL ORDER BY 1)
$$;

-- ===================================================================== التحقق من وقت محدد
CREATE OR REPLACE FUNCTION check_meeting(p_people INT[], p_start TIMESTAMPTZ, p_minutes INT, p_exclude INT DEFAULT NULL)
RETURNS JSONB LANGUAGE plpgsql STABLE AS $$
DECLARE
  ppl INT[] := with_boss(p_people); boss INT := boss_id();
  v_end TIMESTAMPTZ := p_start + make_interval(mins => p_minutes);
  v_dow INT := EXTRACT(DOW FROM p_start)::int;
  v_t TIME := p_start::time; v_te TIME := v_end::time;
  buf INT := COALESCE(pref('buffer')::int, 0);
  probs JSONB := '[]'; warns JSONB := '[]'; c RECORD; v_title TEXT;
BEGIN
  IF p_start <= now() THEN probs := probs || jsonb_build_object('who', '', 'reason', 'past', 'detail', 'هذا الوقت قد مضى'); END IF;
  FOR c IN SELECT * FROM contacts WHERE id = ANY(ppl) ORDER BY is_boss DESC, id LOOP
    IF NOT (v_dow = ANY(c.work_days)) THEN
      probs := probs || jsonb_build_object('who', c.name, 'reason', 'day_off', 'detail', 'يوم ' || ar_day(v_dow) || ' ليس من أيام الدوام');
    ELSIF v_t < c.work_start OR v_te > c.work_end THEN
      probs := probs || jsonb_build_object('who', c.name, 'reason', 'outside_hours',
        'detail', 'الدوام من ' || to_char(c.work_start, 'HH24:MI') || ' إلى ' || to_char(c.work_end, 'HH24:MI'));
    END IF;
    SELECT m.title INTO v_title FROM meeting_participants mp JOIN meetings m ON m.id = mp.meeting_id
     WHERE mp.contact_id = c.id AND mp.active AND (p_exclude IS NULL OR mp.meeting_id <> p_exclude)
       AND mp.slot && tstzrange(p_start, v_end) LIMIT 1;
    IF v_title IS NOT NULL THEN
      probs := probs || jsonb_build_object('who', c.name, 'reason', 'busy', 'detail', 'مرتبط بـ«' || v_title || '» في هذا الوقت');
    END IF;
  END LOOP;
  -- تفضيلات الرئيس: تحذيرات لا تمنع الحجز إذا طلب الرئيس الوقت بنفسه
  IF pref('no_before') IS NOT NULL AND v_t < pref('no_before')::time THEN
    warns := warns || to_jsonb('قبل الساعة ' || pref('no_before') || '، خلاف تفضيلك'); END IF;
  IF pref('no_after') IS NOT NULL AND v_te > pref('no_after')::time THEN
    warns := warns || to_jsonb('بعد الساعة ' || pref('no_after') || '، خلاف تفضيلك'); END IF;
  IF EXISTS (SELECT 1 FROM preferences WHERE active AND kind = 'free_day' AND value::int = v_dow) THEN
    warns := warns || to_jsonb('يوم ' || ar_day(v_dow) || ' مخصص عندك بلا اجتماعات'); END IF;
  IF buf > 0 AND EXISTS (SELECT 1 FROM meeting_participants mp WHERE mp.contact_id = boss AND mp.active
       AND (p_exclude IS NULL OR mp.meeting_id <> p_exclude)
       AND mp.slot && tstzrange(p_start - make_interval(mins => buf), v_end + make_interval(mins => buf))
       AND NOT mp.slot && tstzrange(p_start, v_end)) THEN
    warns := warns || to_jsonb('لا يترك ' || buf || ' دقيقة بينه وبين اجتماع آخر'); END IF;
  RETURN jsonb_build_object('ok', jsonb_array_length(probs) = 0, 'problems', probs, 'warnings', warns,
                            'start', p_start, 'end', v_end, 'day', to_char(p_start, 'YYYY-MM-DD'), 'hm', to_char(p_start, 'HH24:MI'));
END $$;

-- ===================================================================== اقتراح أفضل الأوقات
-- يمر على أوقات العمل المشتركة لكل المشاركين (كل نصف ساعة)، ويستبعد الانشغالات وتفضيلات الرئيس،
-- ثم يعطي كل وقت درجة: الأقرب أفضل، ويُكافأ ما يوافق تفضيلات الرئيس وما اعتاد اختياره.
CREATE OR REPLACE FUNCTION suggest_slots(p_people INT[], p_minutes INT, p_from DATE, p_to DATE,
                                         p_limit INT DEFAULT 3, p_exclude INT DEFAULT NULL)
RETURNS JSONB LANGUAGE plpgsql STABLE AS $$
DECLARE
  ppl INT[] := with_boss(p_people); boss INT := boss_id();
  d0 DATE := GREATEST(p_from, current_date); d DATE := GREATEST(p_from, current_date);
  dmax DATE := LEAST(GREATEST(p_to, GREATEST(p_from, current_date)), GREATEST(p_from, current_date) + 21);
  nb TIME := pref('no_before')::time; na TIME := pref('no_after')::time;
  buf INT := COALESCE(pref('buffer')::int, 0);
  pm BOOLEAN := pref('prefer_morning') IS NOT NULL; pa BOOLEAN := pref('prefer_afternoon') IS NOT NULL;
  fav INT[]; ws TIME; we TIME; t TIME; s TIMESTAMPTZ; e TIMESTAMPTZ;
  score INT; reasons TEXT[]; cand JSONB := '[]'; picked JSONB := '[]'; item JSONB;
BEGIN
  SELECT array_agg(hour) INTO fav FROM (SELECT hour FROM choice_log GROUP BY hour HAVING count(*) >= 2 ORDER BY count(*) DESC LIMIT 2) q;
  WHILE d <= dmax LOOP
    IF NOT EXISTS (SELECT 1 FROM preferences WHERE active AND kind = 'free_day' AND value::int = EXTRACT(DOW FROM d)::int)
       AND NOT EXISTS (SELECT 1 FROM contacts WHERE id = ANY(ppl) AND NOT (EXTRACT(DOW FROM d)::int = ANY(work_days))) THEN
      SELECT max(work_start), min(work_end) INTO ws, we FROM contacts WHERE id = ANY(ppl);
      IF nb IS NOT NULL AND nb > ws THEN ws := nb; END IF;
      IF na IS NOT NULL AND na < we THEN we := na; END IF;
      t := make_time(EXTRACT(HOUR FROM ws)::int, 0, 0) + CASE WHEN EXTRACT(MINUTE FROM ws) = 0 THEN interval '0'
                                                              WHEN EXTRACT(MINUTE FROM ws) <= 30 THEN interval '30 min' ELSE interval '60 min' END;
      WHILE t + make_interval(mins => p_minutes) <= we AND t >= ws LOOP
        s := (d + t)::timestamptz; e := s + make_interval(mins => p_minutes);
        IF s > now() + interval '30 minutes' AND NOT EXISTS (
             SELECT 1 FROM meeting_participants mp
             WHERE mp.active AND mp.contact_id = ANY(ppl) AND (p_exclude IS NULL OR mp.meeting_id <> p_exclude)
               AND mp.slot && tstzrange(s - CASE WHEN mp.contact_id = boss THEN make_interval(mins => buf) ELSE interval '0' END,
                                        e + CASE WHEN mp.contact_id = boss THEN make_interval(mins => buf) ELSE interval '0' END)) THEN
          score := 100 - (d - d0) * 4;
          reasons := ARRAY['جميع المشاركين متفرغون'];
          IF nb IS NOT NULL THEN reasons := array_append(reasons, 'بعد الساعة ' || to_char(nb, 'HH24:MI') || ' كما تفضّل'); END IF;
          IF pm AND t < '12:00' THEN score := score + 15; reasons := array_append(reasons, 'صباحاً كما تفضّل'); END IF;
          IF pa AND t >= '12:00' THEN score := score + 15; reasons := array_append(reasons, 'بعد الظهر كما تفضّل'); END IF;
          IF fav IS NOT NULL AND EXTRACT(HOUR FROM t)::int = ANY(fav) THEN
            score := score + 10; reasons := array_append(reasons, 'في ساعة اعتدت اختيارها'); END IF;
          IF NOT EXISTS (SELECT 1 FROM meeting_participants mp WHERE mp.active AND mp.contact_id = boss
                           AND (p_exclude IS NULL OR mp.meeting_id <> p_exclude)
                           AND mp.slot && tstzrange(s - interval '60 min', e + interval '60 min')) THEN
            score := score + 5; reasons := array_append(reasons, 'بعيد عن اجتماعاتك الأخرى'); END IF;
          cand := cand || jsonb_build_object('start', s, 'end', e, 'day', to_char(d, 'YYYY-MM-DD'), 'dow', EXTRACT(DOW FROM d)::int,
                                             'hm', to_char(t, 'HH24:MI'), 'score', score, 'reasons', to_jsonb(reasons));
        END IF;
        t := t + interval '30 minutes';
      END LOOP;
    END IF;
    d := d + 1;
  END LOOP;
  -- أفضل الخيارات مع تنويعها (لا خياران في اليوم نفسه بفارق أقل من ساعتين)
  FOR item IN SELECT v FROM jsonb_array_elements(cand) v ORDER BY (v->>'score')::int DESC, (v->>'start')::timestamptz LOOP
    IF NOT EXISTS (SELECT 1 FROM jsonb_array_elements(picked) p
                   WHERE p->>'day' = item->>'day'
                     AND abs(EXTRACT(EPOCH FROM (p->>'start')::timestamptz - (item->>'start')::timestamptz)) < 7200) THEN
      picked := picked || item;
    END IF;
    EXIT WHEN jsonb_array_length(picked) >= p_limit;
  END LOOP;
  RETURN picked;
END $$;

-- ===================================================================== البريد الصادر للمشاركين
CREATE OR REPLACE FUNCTION queue_meeting_mail(p_meeting INT, p_kind TEXT) RETURNS VOID LANGUAGE plpgsql AS $$
DECLARE r meetings%ROWTYPE; names TEXT; subj TEXT; msg TEXT;
BEGIN
  SELECT * INTO r FROM meetings WHERE id = p_meeting;
  SELECT string_agg(c.name || ' (' || c.role || ')', '، ' ORDER BY c.is_boss DESC, c.id) INTO names
    FROM meeting_participants mp JOIN contacts c ON c.id = mp.contact_id WHERE mp.meeting_id = p_meeting;
  IF p_kind = 'invitation' THEN
    subj := 'دعوة لاجتماع: ' || r.title;
    msg := 'يدعوكم مكتب رئيس الجامعة إلى اجتماع «' || r.title || '» يوم ' || ar_day(EXTRACT(DOW FROM r.starts_at)::int) || ' '
           || to_char(r.starts_at, 'DD/MM/YYYY') || ' من الساعة ' || to_char(r.starts_at, 'HH24:MI') || ' إلى ' || to_char(r.ends_at, 'HH24:MI')
           || '، المكان: ' || r.location || '. المشاركون: ' || names || '.';
  ELSIF p_kind = 'cancellation' THEN
    subj := 'إلغاء اجتماع: ' || r.title;
    msg := 'نعتذر منكم، أُلغي اجتماع «' || r.title || '» الذي كان مقرراً يوم ' || ar_day(EXTRACT(DOW FROM r.starts_at)::int) || ' '
           || to_char(r.starts_at, 'DD/MM/YYYY') || ' الساعة ' || to_char(r.starts_at, 'HH24:MI') || '.';
  ELSE
    subj := 'تعديل موعد اجتماع: ' || r.title;
    msg := 'نُقل اجتماع «' || r.title || '» إلى يوم ' || ar_day(EXTRACT(DOW FROM r.starts_at)::int) || ' '
           || to_char(r.starts_at, 'DD/MM/YYYY') || ' الساعة ' || to_char(r.starts_at, 'HH24:MI') || '، المكان: ' || r.location || '.';
  END IF;
  INSERT INTO reminders (kind, subject, message, remind_at, recipient, recipient_name, meeting_id)
  SELECT p_kind, subj, msg, now(), c.email, c.name, p_meeting
    FROM meeting_participants mp JOIN contacts c ON c.id = mp.contact_id
   WHERE mp.meeting_id = p_meeting AND NOT c.is_boss;
END $$;

-- ===================================================================== الحجز
CREATE OR REPLACE FUNCTION book_meeting(p_title TEXT, p_people INT[], p_start TIMESTAMPTZ, p_minutes INT,
                                        p_location TEXT DEFAULT NULL, p_source TEXT DEFAULT 'chat', p_source_text TEXT DEFAULT NULL)
RETURNS JSONB LANGUAGE plpgsql AS $$
DECLARE ppl INT[] := with_boss(p_people); m INT; e TIMESTAMPTZ := p_start + make_interval(mins => p_minutes);
        loc TEXT := COALESCE(NULLIF(trim(p_location), ''), 'مكتب رئيس الجامعة'); names TEXT;
BEGIN
  INSERT INTO meetings (title, starts_at, ends_at, location, source, source_text)
  VALUES (COALESCE(NULLIF(trim(p_title), ''), 'اجتماع'), p_start, e, loc, COALESCE(p_source, 'chat'), p_source_text) RETURNING id INTO m;
  INSERT INTO meeting_participants (meeting_id, contact_id, slot) SELECT m, x, tstzrange(p_start, e) FROM unnest(ppl) x;
  PERFORM queue_meeting_mail(m, 'invitation');
  -- تذكير للرئيس قبل نصف ساعة، ولكل مشارك قبل ساعة
  INSERT INTO reminders (kind, subject, message, remind_at, recipient, recipient_name, meeting_id)
  SELECT 'reminder', 'تذكير: ' || p_title,
         'لديك اجتماع «' || p_title || '» الساعة ' || to_char(p_start, 'HH24:MI') || '، المكان: ' || loc || '.',
         GREATEST(p_start - CASE WHEN c.is_boss THEN interval '30 min' ELSE interval '60 min' END, now() + interval '1 min'),
         c.email, c.name, m
    FROM contacts c WHERE c.id = ANY(ppl);
  SELECT string_agg(name, '، ' ORDER BY id) INTO names FROM contacts WHERE id = ANY(ppl) AND NOT is_boss;
  RETURN jsonb_build_object('ok', true, 'meeting_id', m, 'title', p_title, 'day', to_char(p_start, 'YYYY-MM-DD'),
                            'hm', to_char(p_start, 'HH24:MI'), 'end_hm', to_char(e, 'HH24:MI'), 'location', loc,
                            'participants', COALESCE(names, ''), 'invited', cardinality(ppl) - 1);
EXCEPTION WHEN exclusion_violation THEN
  RETURN jsonb_build_object('ok', false, 'reason', 'busy');
END $$;

-- ===================================================================== البحث عن اجتماع بالكلام
-- كلمات الموضوع فقط: نحذف الكلمات العامة مثل «اجتماع» و«لقاء» حتى لا تتطابق كل الاجتماعات معها
CREATE OR REPLACE FUNCTION topic_words(t TEXT) RETURNS TEXT IMMUTABLE LANGUAGE sql AS $$
  SELECT COALESCE(string_agg(w, ' '), '') FROM regexp_split_to_table(arnorm(t), '\s+') w
   WHERE length(w) > 1 AND regexp_replace(w, '^(وال|بال|لل|ال)', '') NOT IN
     ('اجتماع', 'اجتماعات', 'لقاء', 'جلسه', 'موعد', 'مع', 'عن', 'حول', 'بخصوص', 'مناقشه', 'اجتماعي', 'اجتماعنا')
$$;

CREATE OR REPLACE FUNCTION find_meeting(p_query TEXT, p_date DATE, p_people INT[]) RETURNS INT LANGUAGE sql STABLE AS $$
  WITH q AS (SELECT NULLIF(topic_words(p_query), '') AS t)
  SELECT m.id FROM meetings m, q
   WHERE m.status = 'scheduled' AND m.starts_at > now()
     AND EXISTS (SELECT 1 FROM meeting_participants mp WHERE mp.meeting_id = m.id AND mp.contact_id = boss_id() AND mp.active)
     AND (p_date IS NULL OR m.starts_at::date = p_date)
     AND (  (q.t IS NOT NULL AND (word_score(m.title, q.t) >= 0.34 OR arnorm(m.title) LIKE '%' || q.t || '%'))
         OR (cardinality(COALESCE(p_people, '{}')) > 0 AND EXISTS (SELECT 1 FROM meeting_participants mp
               WHERE mp.meeting_id = m.id AND mp.active AND mp.contact_id = ANY(p_people) AND mp.contact_id <> boss_id()))
         OR (q.t IS NULL AND cardinality(COALESCE(p_people, '{}')) = 0 AND p_date IS NOT NULL))
   ORDER BY word_score(m.title, COALESCE(q.t, '')) DESC,
            (SELECT count(*) FROM meeting_participants mp WHERE mp.meeting_id = m.id AND mp.contact_id = ANY(COALESCE(p_people, '{}'))) DESC,
            m.starts_at
   LIMIT 1
$$;

-- ===================================================================== الإلغاء
CREATE OR REPLACE FUNCTION cancel_meeting(p_meeting INT) RETURNS JSONB LANGUAGE plpgsql AS $$
DECLARE r meetings%ROWTYPE; names TEXT;
BEGIN
  UPDATE meetings SET status = 'cancelled' WHERE id = p_meeting AND status = 'scheduled' RETURNING * INTO r;
  IF NOT FOUND THEN RETURN jsonb_build_object('ok', false, 'reason', 'not_found'); END IF;
  UPDATE meeting_participants SET active = false WHERE meeting_id = p_meeting;
  DELETE FROM reminders WHERE meeting_id = p_meeting AND sent_at IS NULL;
  PERFORM queue_meeting_mail(p_meeting, 'cancellation');
  SELECT string_agg(c.name, '، ') INTO names FROM meeting_participants mp JOIN contacts c ON c.id = mp.contact_id
   WHERE mp.meeting_id = p_meeting AND NOT c.is_boss;
  RETURN jsonb_build_object('ok', true, 'meeting_id', r.id, 'title', r.title, 'day', to_char(r.starts_at, 'YYYY-MM-DD'),
                            'hm', to_char(r.starts_at, 'HH24:MI'), 'participants', COALESCE(names, ''));
END $$;

-- ===================================================================== التعديل (نقل الموعد)
CREATE OR REPLACE FUNCTION reschedule_meeting(p_meeting INT, p_date DATE, p_time TIME) RETURNS JSONB LANGUAGE plpgsql AS $$
DECLARE r meetings%ROWTYPE; ppl INT[]; mins INT; s TIMESTAMPTZ; e TIMESTAMPTZ; chk JSONB;
BEGIN
  SELECT * INTO r FROM meetings WHERE id = p_meeting AND status = 'scheduled';
  IF NOT FOUND THEN RETURN jsonb_build_object('ok', false, 'reason', 'not_found'); END IF;
  IF p_date IS NULL AND p_time IS NULL THEN RETURN jsonb_build_object('ok', false, 'reason', 'no_new_time', 'title', r.title); END IF;
  ppl := ARRAY(SELECT contact_id FROM meeting_participants WHERE meeting_id = p_meeting);
  mins := EXTRACT(EPOCH FROM r.ends_at - r.starts_at)::int / 60;
  s := (COALESCE(p_date, r.starts_at::date) + COALESCE(p_time, r.starts_at::time))::timestamptz;
  e := s + make_interval(mins => mins);
  chk := check_meeting(ppl, s, mins, p_meeting);
  IF NOT (chk->>'ok')::boolean THEN
    RETURN chk || jsonb_build_object('ok', false, 'reason', 'conflict', 'title', r.title, 'meeting_id', r.id,
      'options', suggest_slots(ppl, mins, s::date, s::date + 7, 3, p_meeting));
  END IF;
  UPDATE meetings SET starts_at = s, ends_at = e WHERE id = p_meeting;
  UPDATE meeting_participants SET slot = tstzrange(s, e) WHERE meeting_id = p_meeting;
  UPDATE reminders rm SET remind_at = GREATEST(s - CASE WHEN c.is_boss THEN interval '30 min' ELSE interval '60 min' END, now() + interval '1 min'),
         message = 'لديك اجتماع «' || r.title || '» الساعة ' || to_char(s, 'HH24:MI') || '، المكان: ' || r.location || '.'
    FROM contacts c WHERE rm.meeting_id = p_meeting AND rm.kind = 'reminder' AND rm.sent_at IS NULL AND c.email = rm.recipient;
  DELETE FROM reminders WHERE meeting_id = p_meeting AND kind IN ('invitation', 'update') AND sent_at IS NULL;
  PERFORM queue_meeting_mail(p_meeting, 'update');
  RETURN jsonb_build_object('ok', true, 'meeting_id', r.id, 'title', r.title, 'old_day', to_char(r.starts_at, 'YYYY-MM-DD'),
                            'old_hm', to_char(r.starts_at, 'HH24:MI'), 'day', to_char(s, 'YYYY-MM-DD'), 'hm', to_char(s, 'HH24:MI'),
                            'warnings', chk->'warnings');
EXCEPTION WHEN exclusion_violation THEN
  RETURN jsonb_build_object('ok', false, 'reason', 'busy', 'title', r.title);
END $$;

-- ===================================================================== اعتماد خيار مقترح (والتعلم منه)
CREATE OR REPLACE FUNCTION apply_choice(p_meeting INT, p_title TEXT, p_people INT[], p_start TIMESTAMPTZ, p_minutes INT,
                                        p_location TEXT, p_rank INT, p_source_text TEXT) RETURNS JSONB LANGUAGE plpgsql AS $$
DECLARE res JSONB;
BEGIN
  IF p_meeting IS NOT NULL AND EXISTS (SELECT 1 FROM meetings WHERE id = p_meeting AND status = 'scheduled') THEN
    res := reschedule_meeting(p_meeting, p_start::date, p_start::time);
  ELSE
    res := book_meeting(p_title, p_people, p_start, p_minutes, p_location, 'chat', p_source_text);
  END IF;
  IF (res->>'ok')::boolean THEN
    INSERT INTO choice_log (meeting_id, hour, dow, rank)
    VALUES ((res->>'meeting_id')::int, EXTRACT(HOUR FROM p_start)::int, EXTRACT(DOW FROM p_start)::int, p_rank);
  END IF;
  RETURN res;
END $$;
