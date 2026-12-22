-- قاعدة بيانات السكرتيرة الافتراضية لمكتب رئيس الجامعة
SET client_encoding = 'UTF8';
CREATE EXTENSION IF NOT EXISTS btree_gist;

DROP TABLE IF EXISTS chat_log, inbox_requests, choice_log, preferences, documents, reminders, tasks,
  meeting_participants, meetings, contacts, departments CASCADE;

-- أقسام الجامعة التي تُوجَّه إليها الأوراق
CREATE TABLE departments (
  id       SERIAL PRIMARY KEY,
  code     TEXT UNIQUE NOT NULL,
  name     TEXT NOT NULL,
  email    TEXT NOT NULL,
  handles  TEXT NOT NULL
);

-- جهات الاتصال: رئيس الجامعة نفسه + العمداء والمدراء + الجهات الخارجية
CREATE TABLE contacts (
  id            SERIAL PRIMARY KEY,
  name          TEXT NOT NULL,
  role          TEXT NOT NULL,
  keywords      TEXT NOT NULL DEFAULT '',          -- كلمات يُشار بها إليه: «عميد الهندسة»…
  groups        TEXT NOT NULL DEFAULT '',          -- مجموعات: «العمداء، مجلس الجامعة»
  email         TEXT NOT NULL UNIQUE,
  department_id INT REFERENCES departments(id),
  is_boss       BOOLEAN NOT NULL DEFAULT false,
  internal      BOOLEAN NOT NULL DEFAULT true,
  work_days     INT[] NOT NULL DEFAULT '{0,1,2,3,4}',   -- 0=الأحد … 6=السبت
  work_start    TIME NOT NULL DEFAULT '08:30',
  work_end      TIME NOT NULL DEFAULT '15:30',
  active        BOOLEAN NOT NULL DEFAULT true,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_boss ON contacts (is_boss) WHERE is_boss;

CREATE TABLE meetings (
  id          SERIAL PRIMARY KEY,
  title       TEXT NOT NULL,
  starts_at   TIMESTAMPTZ NOT NULL,
  ends_at     TIMESTAMPTZ NOT NULL,
  location    TEXT NOT NULL DEFAULT 'مكتب رئيس الجامعة',
  status      TEXT NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'cancelled', 'done')),
  source      TEXT NOT NULL DEFAULT 'chat' CHECK (source IN ('chat', 'email', 'system')),
  source_text TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- المشاركون: كل مشارك يحجز الفترة نفسها، والقيد يمنع أي شخص من حضور اجتماعين متداخلين
CREATE TABLE meeting_participants (
  meeting_id INT NOT NULL REFERENCES meetings(id) ON DELETE CASCADE,
  contact_id INT NOT NULL REFERENCES contacts(id),
  slot       TSTZRANGE NOT NULL,
  active     BOOLEAN NOT NULL DEFAULT true,
  PRIMARY KEY (meeting_id, contact_id),
  CONSTRAINT no_overlap EXCLUDE USING gist (contact_id WITH =, slot WITH &&) WHERE (active)
);

CREATE TABLE tasks (
  id          SERIAL PRIMARY KEY,
  title       TEXT NOT NULL,
  due_at      TIMESTAMPTZ,
  priority    TEXT NOT NULL DEFAULT 'normal' CHECK (priority IN ('low', 'normal', 'high')),
  status      TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done')),
  source_text TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- كل بريد يخرج من النظام يمر من هنا: تذكير، دعوة، إلغاء، تعديل
CREATE TABLE reminders (
  id             SERIAL PRIMARY KEY,
  kind           TEXT NOT NULL DEFAULT 'reminder' CHECK (kind IN ('reminder', 'invitation', 'cancellation', 'update')),
  subject        TEXT NOT NULL,
  message        TEXT NOT NULL,
  remind_at      TIMESTAMPTZ NOT NULL,
  recipient      TEXT NOT NULL,
  recipient_name TEXT,
  meeting_id     INT REFERENCES meetings(id) ON DELETE CASCADE,
  task_id        INT REFERENCES tasks(id) ON DELETE CASCADE,
  sent_at        TIMESTAMPTZ,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX reminders_due ON reminders (remind_at) WHERE sent_at IS NULL;

-- تفضيلات رئيس الجامعة التي تُحترم في كل اقتراح
CREATE TABLE preferences (
  id          SERIAL PRIMARY KEY,
  kind        TEXT NOT NULL CHECK (kind IN ('no_before', 'no_after', 'free_day', 'default_duration', 'buffer',
                                             'prefer_morning', 'prefer_afternoon', 'note')),
  value       TEXT,
  description TEXT NOT NULL,
  source_text TEXT,
  active      BOOLEAN NOT NULL DEFAULT true,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ما يختاره الرئيس من الاقتراحات، ليتعلم النظام أوقاته المفضلة
CREATE TABLE choice_log (
  id         SERIAL PRIMARY KEY,
  meeting_id INT REFERENCES meetings(id) ON DELETE SET NULL,
  hour       INT NOT NULL,
  dow        INT NOT NULL,
  rank       INT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- الطلبات التي تصل بالبريد وتعالجها السكرتيرة وحدها
CREATE TABLE inbox_requests (
  id         SERIAL PRIMARY KEY,
  message_id TEXT UNIQUE,
  from_name  TEXT,
  from_email TEXT,
  subject    TEXT,
  body       TEXT,
  parsed     JSONB,
  status     TEXT NOT NULL CHECK (status IN ('booked', 'proposed', 'other')),
  meeting_id INT REFERENCES meetings(id) ON DELETE SET NULL,
  reply      TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE documents (
  id             SERIAL PRIMARY KEY,
  filename       TEXT NOT NULL,
  mime_type      TEXT,
  doc_type       TEXT,
  title          TEXT,
  summary        TEXT,
  person_name   TEXT,                 -- اسم الشخص المعني بالورقة (طالب، موظف…)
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
