-- بيانات تجريبية للعرض (أسماء وهمية). الاجتماعات تُحسب نسبةً لتاريخ اليوم.
SET client_encoding = 'UTF8';

INSERT INTO departments (code, name, email, handles) VALUES
 ('presidency', 'ديوان رئاسة الجامعة',        'diwan@uni.local',     'كتب رسمية من الوزارة والجهات الحكومية، التعاميم، القرارات، العقود والاتفاقيات العامة'),
 ('students',   'شؤون الطلاب',                'students@uni.local',  'طلبات الطلاب واعتراضاتهم، الوثائق الدراسية، التسجيل والانسحاب، المنح الطلابية'),
 ('finance',    'الشؤون المالية',             'finance@uni.local',   'الفواتير، عروض الأسعار، طلبات الشراء، الرواتب، الأقساط الجامعية'),
 ('hr',         'شؤون العاملين',              'hr@uni.local',        'طلبات الإجازة، التعيينات، عقود العمل، شكاوى الموظفين'),
 ('academic',   'الشؤون العلمية والبحث العلمي', 'academic@uni.local',  'دعوات المؤتمرات، الأبحاث العلمية، الخطط الدراسية، الاعتمادات الأكاديمية'),
 ('pr',         'العلاقات العامة والخارجية',   'pr@uni.local',        'مذكرات التفاهم مع الجامعات، الزيارات والوفود، الفعاليات، الإعلام');

INSERT INTO contacts (name, role, keywords, groups, email, department_id, is_boss, work_days, work_start, work_end) VALUES
 ('رئيس الجامعة', 'رئيس الجامعة', 'الرئيس، رئيس الجامعة', '', 'president@uni.local', 1, true, '{0,1,2,3,4}', '08:30', '16:00'),
 ('د. ليث سليمان', 'عميد كلية الهندسة', 'عميد الهندسة، كلية الهندسة، الهندسة', 'العمداء، مجلس الجامعة', 'dean.eng@uni.local', 5, false, '{0,1,2,3,4}', '09:00', '15:00'),
 ('د. ريم الخطيب', 'عميدة كلية الطب البشري', 'عميد الطب، عميدة الطب، كلية الطب، الطب', 'العمداء، مجلس الجامعة', 'dean.med@uni.local', 5, false, '{0,1,3,4}', '09:00', '14:00'),
 ('د. فادي منصور', 'عميد كلية إدارة الأعمال', 'عميد إدارة الأعمال، عميد الاقتصاد، كلية إدارة الأعمال، إدارة الأعمال', 'العمداء، مجلس الجامعة', 'dean.bus@uni.local', 5, false, '{0,1,2,3,4}', '10:00', '15:30'),
 ('د. سلمى العلي', 'عميدة كلية الصيدلة', 'عميد الصيدلة، عميدة الصيدلة، كلية الصيدلة، الصيدلة', 'العمداء، مجلس الجامعة', 'dean.pharm@uni.local', 5, false, '{0,1,2,3,4}', '08:30', '14:00'),
 ('د. باسم حداد', 'نائب رئيس الجامعة للشؤون العلمية', 'نائب الرئيس، نائب رئيس الجامعة، الشؤون العلمية', 'مجلس الجامعة', 'vp.academic@uni.local', 5, false, '{0,1,2,3,4}', '08:30', '15:30'),
 ('أ. نور الشامي', 'مديرة الشؤون المالية', 'المالية، الشؤون المالية، المديرة المالية، المدير المالي', '', 'finance.director@uni.local', 3, false, '{0,1,2,3,4}', '08:30', '15:00'),
 ('أ. مازن يوسف', 'مدير شؤون الطلاب', 'شؤون الطلاب، مدير شؤون الطلاب', '', 'students.director@uni.local', 2, false, '{0,1,2,3,4}', '08:30', '15:00'),
 ('أ. هالة درويش', 'مديرة شؤون العاملين', 'شؤون العاملين، الموارد البشرية، شؤون الموظفين', '', 'hr.director@uni.local', 4, false, '{0,1,2,3,4}', '08:30', '15:00'),
 ('أ. كريم نجار', 'مدير العلاقات العامة', 'العلاقات العامة، العلاقات الخارجية، الإعلام', '', 'pr.director@uni.local', 6, false, '{0,1,2,3,4}', '09:00', '16:00');

INSERT INTO preferences (kind, value, description, source_text) VALUES
 ('buffer', '15', 'ترك 15 دقيقة على الأقل بين الاجتماعات', 'اتركي ربع ساعة بين الاجتماعات');

-- اجتماعات قائمة في أيام العمل الثلاثة القادمة (الأحد–الخميس)
DO $$
DECLARE d DATE[] := '{}'; x DATE := current_date + 1; m INT;
BEGIN
  WHILE array_length(d, 1) IS NULL OR array_length(d, 1) < 3 LOOP
    IF EXTRACT(DOW FROM x)::int BETWEEN 0 AND 4 THEN d := d || x; END IF;
    x := x + 1;
  END LOOP;

  INSERT INTO meetings (title, starts_at, ends_at, source) VALUES ('اجتماع مجلس العمداء', d[1] + time '10:00', d[1] + time '11:00', 'system') RETURNING id INTO m;
  INSERT INTO meeting_participants (meeting_id, contact_id, slot) SELECT m, c.id, tstzrange(d[1] + time '10:00', d[1] + time '11:00') FROM contacts c WHERE c.id IN (1, 2, 3, 4, 5, 6);

  INSERT INTO meetings (title, starts_at, ends_at, source) VALUES ('متابعة ميزانية الفصل الثاني', d[1] + time '13:00', d[1] + time '13:30', 'system') RETURNING id INTO m;
  INSERT INTO meeting_participants (meeting_id, contact_id, slot) SELECT m, c.id, tstzrange(d[1] + time '13:00', d[1] + time '13:30') FROM contacts c WHERE c.id IN (1, 7);

  INSERT INTO meetings (title, starts_at, ends_at, location, source) VALUES ('استقبال وفد جامعة شريكة', d[2] + time '11:00', d[2] + time '12:00', 'قاعة الاجتماعات الكبرى', 'system') RETURNING id INTO m;
  INSERT INTO meeting_participants (meeting_id, contact_id, slot) SELECT m, c.id, tstzrange(d[2] + time '11:00', d[2] + time '12:00') FROM contacts c WHERE c.id IN (1, 10);

  -- انشغالات العمداء الخاصة (لا يحضرها الرئيس)
  INSERT INTO meetings (title, starts_at, ends_at, location, source) VALUES ('محاضرة', d[2] + time '09:00', d[2] + time '11:00', 'كلية الهندسة', 'system') RETURNING id INTO m;
  INSERT INTO meeting_participants (meeting_id, contact_id, slot) VALUES (m, 2, tstzrange(d[2] + time '09:00', d[2] + time '11:00'));
  INSERT INTO meetings (title, starts_at, ends_at, location, source) VALUES ('مناقشة مشاريع التخرج', d[3] + time '12:00', d[3] + time '14:00', 'كلية الهندسة', 'system') RETURNING id INTO m;
  INSERT INTO meeting_participants (meeting_id, contact_id, slot) VALUES (m, 2, tstzrange(d[3] + time '12:00', d[3] + time '14:00'));
  INSERT INTO meetings (title, starts_at, ends_at, location, source) VALUES ('عمليات في المشفى الجامعي', d[2] + time '09:00', d[2] + time '13:00', 'المشفى الجامعي', 'system') RETURNING id INTO m;
  INSERT INTO meeting_participants (meeting_id, contact_id, slot) VALUES (m, 3, tstzrange(d[2] + time '09:00', d[2] + time '13:00'));
END $$;
