-- قاعدة بيانات السكرتيرة الافتراضية الذكية
SET client_encoding = 'UTF8';
CREATE EXTENSION IF NOT EXISTS btree_gist;

DROP TABLE IF EXISTS chat_log, documents, reminders, tasks, appointments, patients, doctors, departments CASCADE;

CREATE TABLE departments (
  id          SERIAL PRIMARY KEY,
  code        TEXT UNIQUE NOT NULL,
  name        TEXT NOT NULL,
  email       TEXT NOT NULL,
  handles     TEXT NOT NULL            -- وصف أنواع الأوراق التي يستقبلها القسم
);

CREATE TABLE doctors (
  id          SERIAL PRIMARY KEY,
  name        TEXT NOT NULL,
  specialty   TEXT NOT NULL,
  keywords    TEXT NOT NULL,           -- كلمات يذكرها المستخدم للإشارة إلى الطبيب
  email       TEXT NOT NULL,
  work_days   INT[] NOT NULL,          -- 0=الأحد ... 6=السبت
  work_start  TIME NOT NULL DEFAULT '09:00',
  work_end    TIME NOT NULL DEFAULT '17:00',
  slot_minutes INT NOT NULL DEFAULT 30
);

CREATE TABLE patients (
  id          SERIAL PRIMARY KEY,
  full_name   TEXT UNIQUE NOT NULL,
  phone       TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE appointments (
  id          SERIAL PRIMARY KEY,
  patient_id  INT NOT NULL REFERENCES patients(id),
  doctor_id   INT NOT NULL REFERENCES doctors(id),
  starts_at   TIMESTAMPTZ NOT NULL,
  ends_at     TIMESTAMPTZ NOT NULL,
  status      TEXT NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled','cancelled','done')),
  notes       TEXT,
  source_text TEXT,                    -- الطلب الأصلي باللغة الطبيعية
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  -- يمنع حجز موعدين متداخلين لنفس الطبيب على مستوى قاعدة البيانات
  CONSTRAINT no_double_booking EXCLUDE USING gist (
    doctor_id WITH =, tstzrange(starts_at, ends_at) WITH &&
  ) WHERE (status = 'scheduled')
);

CREATE TABLE tasks (
  id          SERIAL PRIMARY KEY,
  title       TEXT NOT NULL,
  due_at      TIMESTAMPTZ,
  priority    TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('low','normal','high')),
  status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','done')),
  source_text TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE reminders (
  id             SERIAL PRIMARY KEY,
  message        TEXT NOT NULL,
  remind_at      TIMESTAMPTZ NOT NULL,
  recipient      TEXT NOT NULL,
  appointment_id INT REFERENCES appointments(id) ON DELETE CASCADE,
  task_id        INT REFERENCES tasks(id) ON DELETE CASCADE,
  sent_at        TIMESTAMPTZ,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX reminders_due ON reminders (remind_at) WHERE sent_at IS NULL;

CREATE TABLE documents (
  id             SERIAL PRIMARY KEY,
  filename       TEXT NOT NULL,
  mime_type      TEXT,
  doc_type       TEXT,
  title          TEXT,
  summary        TEXT,
  patient_name   TEXT,
  department_id  INT REFERENCES departments(id),
  extracted_text TEXT,
  routed_at      TIMESTAMPTZ,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE chat_log (
  id          SERIAL PRIMARY KEY,
  session_id  TEXT NOT NULL,
  user_text   TEXT NOT NULL,
  intent      TEXT,
  extracted   JSONB,
  reply       TEXT,
  duration_ms INT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
