-- دوال مساعدة تستدعيها عقد Postgres داخل سير العمل في N8N
SET client_encoding = 'UTF8';

-- توحيد الكتابة العربية: الهمزات، التاء المربوطة، الألف المقصورة، التشكيل
CREATE OR REPLACE FUNCTION arnorm(t TEXT) RETURNS TEXT IMMUTABLE LANGUAGE sql AS $$
  SELECT trim(regexp_replace(translate(COALESCE(t, ''), 'أإآىةًٌٍَُِّْـ', 'ااايه'), '\s+', ' ', 'g'))
$$;

-- نسبة كلمات الاستعلام الموجودة في النص (بعد حذف "ال" التعريف)
CREATE OR REPLACE FUNCTION word_score(a TEXT, b TEXT) RETURNS FLOAT IMMUTABLE LANGUAGE sql AS $$
  WITH q AS (SELECT DISTINCT regexp_replace(w, '^(وال|بال|لل|ال)', '') AS w
             FROM regexp_split_to_table(arnorm(b), '\s+') w WHERE length(w) > 1),
       t AS (SELECT DISTINCT regexp_replace(w, '^(وال|بال|لل|ال)', '') AS w
             FROM regexp_split_to_table(arnorm(a), '\s+') w)
  SELECT CASE WHEN count(*) = 0 THEN 0
              ELSE (count(*) FILTER (WHERE q.w IN (SELECT w FROM t)))::float / count(*) END
  FROM q
$$;

-- الأوقات المتاحة لطبيب في يوم محدد
CREATE OR REPLACE FUNCTION free_slots(p_doctor INT, p_day DATE, p_exclude INT DEFAULT NULL)
RETURNS TABLE(slot TIMESTAMPTZ) LANGUAGE sql STABLE AS $$
  SELECT s
  FROM doctors d,
       generate_series((p_day + d.work_start)::timestamptz,
                       (p_day + d.work_end)::timestamptz - make_interval(mins => d.slot_minutes),
                       make_interval(mins => d.slot_minutes)) AS s
  WHERE d.id = p_doctor
    AND EXTRACT(DOW FROM p_day)::int = ANY (d.work_days)
    AND s > now()
    AND NOT EXISTS (
      SELECT 1 FROM appointments a
      WHERE a.doctor_id = d.id AND a.status = 'scheduled'
        AND (p_exclude IS NULL OR a.id <> p_exclude)
        AND tstzrange(a.starts_at, a.ends_at) && tstzrange(s, s + make_interval(mins => d.slot_minutes)))
  ORDER BY s;
$$;

-- التحقق من إمكانية حجز موعد، مع اقتراح بدائل عند التعذر
CREATE OR REPLACE FUNCTION check_slot(p_doctor INT, p_start TIMESTAMPTZ, p_exclude INT DEFAULT NULL)
RETURNS JSONB LANGUAGE plpgsql STABLE AS $$
DECLARE
  d doctors%ROWTYPE;
  v_day DATE := (p_start AT TIME ZONE 'Asia/Damascus')::date;
  v_time TIME := (p_start AT TIME ZONE 'Asia/Damascus')::time;
  v_reason TEXT := NULL;
  v_conflict TEXT;
  v_sugg JSONB;
  v_next DATE;
BEGIN
  SELECT * INTO d FROM doctors WHERE id = p_doctor;
  IF NOT FOUND THEN RETURN jsonb_build_object('ok', false, 'reason', 'no_doctor'); END IF;

  IF p_start <= now() THEN
    v_reason := 'past';
  ELSIF NOT (EXTRACT(DOW FROM v_day)::int = ANY (d.work_days)) THEN
    v_reason := 'day_off';
  ELSIF v_time < d.work_start OR v_time + make_interval(mins => d.slot_minutes) > d.work_end THEN
    v_reason := 'outside_hours';
  ELSE
    SELECT p.full_name INTO v_conflict
    FROM appointments a JOIN patients p ON p.id = a.patient_id
    WHERE a.doctor_id = p_doctor AND a.status = 'scheduled'
      AND (p_exclude IS NULL OR a.id <> p_exclude)
      AND tstzrange(a.starts_at, a.ends_at) && tstzrange(p_start, p_start + make_interval(mins => d.slot_minutes))
    LIMIT 1;
    IF v_conflict IS NOT NULL THEN v_reason := 'conflict'; END IF;
  END IF;

  IF v_reason IS NULL THEN
    RETURN jsonb_build_object('ok', true, 'doctor', d.name, 'specialty', d.specialty, 'doctor_email', d.email,
      'starts_at', p_start, 'ends_at', p_start + make_interval(mins => d.slot_minutes));
  END IF;

  -- البدائل: أقرب الأوقات في نفس اليوم، وإلا فأول يوم عمل لاحق فيه أوقات متاحة
  SELECT jsonb_agg(to_char(slot, 'HH24:MI') ORDER BY abs(EXTRACT(EPOCH FROM slot - p_start)))
  INTO v_sugg
  FROM (SELECT slot FROM free_slots(p_doctor, v_day, p_exclude)
        ORDER BY abs(EXTRACT(EPOCH FROM slot - p_start)) LIMIT 4) s;

  IF v_sugg IS NULL THEN
    SELECT g::date INTO v_next
    FROM generate_series(GREATEST(v_day, current_date) + 1, GREATEST(v_day, current_date) + 14, interval '1 day') g
    WHERE EXISTS (SELECT 1 FROM free_slots(p_doctor, g::date, p_exclude))
    ORDER BY g LIMIT 1;
    IF v_next IS NOT NULL THEN
      SELECT jsonb_agg(to_char(slot, 'HH24:MI')) INTO v_sugg
      FROM (SELECT slot FROM free_slots(p_doctor, v_next, p_exclude) LIMIT 4) s;
    END IF;
  END IF;

  RETURN jsonb_build_object('ok', false, 'reason', v_reason, 'conflict_with', v_conflict,
    'doctor', d.name, 'specialty', d.specialty,
    'work_days', d.work_days, 'work_start', to_char(d.work_start, 'HH24:MI'), 'work_end', to_char(d.work_end, 'HH24:MI'),
    'suggest_day', COALESCE(v_next, v_day), 'suggestions', COALESCE(v_sugg, '[]'::jsonb));
END $$;

-- تعديل موعد موجود: يبحث عن أقرب موعد قادم للمريض ثم يتحقق من الوقت الجديد
CREATE OR REPLACE FUNCTION reschedule_appointment(p_patient TEXT, p_old_date DATE, p_new_date DATE, p_new_time TIME)
RETURNS JSONB LANGUAGE plpgsql AS $$
DECLARE
  a appointments%ROWTYPE; v_name TEXT; v_new TIMESTAMPTZ; v_check JSONB; v_len INTERVAL;
BEGIN
  SELECT ap.id, p.full_name INTO a.id, v_name
  FROM appointments ap JOIN patients p ON p.id = ap.patient_id
  WHERE ap.status = 'scheduled' AND ap.starts_at > now()
    AND (arnorm(p.full_name) LIKE '%' || arnorm(p_patient) || '%' OR word_score(p.full_name, p_patient) >= 0.5)
    AND (p_old_date IS NULL OR ap.starts_at::date = p_old_date)
  ORDER BY word_score(p.full_name, p_patient) DESC, ap.starts_at LIMIT 1;
  IF a.id IS NULL THEN RETURN jsonb_build_object('ok', false, 'reason', 'not_found'); END IF;
  SELECT * INTO a FROM appointments WHERE id = a.id;
  IF p_new_time IS NULL AND p_new_date IS NULL THEN RETURN jsonb_build_object('ok', false, 'reason', 'no_new_time'); END IF;

  v_new := (COALESCE(p_new_date, a.starts_at::date) + COALESCE(p_new_time, a.starts_at::time))::timestamptz;
  v_check := check_slot(a.doctor_id, v_new, a.id);
  IF NOT (v_check->>'ok')::boolean THEN
    RETURN v_check || jsonb_build_object('patient', v_name, 'old_day', to_char(a.starts_at, 'YYYY-MM-DD'), 'old_time', to_char(a.starts_at, 'HH24:MI'));
  END IF;

  v_len := a.ends_at - a.starts_at;
  UPDATE appointments SET starts_at = v_new, ends_at = v_new + v_len WHERE id = a.id;
  UPDATE reminders SET remind_at = GREATEST(v_new - interval '1 hour', now() + interval '1 minute'),
         message = 'تذكير: موعد المريض ' || v_name || ' الساعة ' || to_char(v_new, 'HH24:MI')
   WHERE appointment_id = a.id AND sent_at IS NULL;
  RETURN v_check || jsonb_build_object('patient', v_name, 'appointment_id', a.id,
    'old_day', to_char(a.starts_at, 'YYYY-MM-DD'), 'old_time', to_char(a.starts_at, 'HH24:MI'),
    'day', to_char(v_new, 'YYYY-MM-DD'), 'time', to_char(v_new, 'HH24:MI'));
END $$;
