-- يمسح بيانات التجارب ويعيد قاعدة البيانات لحالة العرض الأولية
SET client_encoding = 'UTF8';
TRUNCATE chat_log, documents, reminders, tasks, appointments RESTART IDENTITY CASCADE;
DELETE FROM patients WHERE full_name NOT IN ('أحمد محمد', 'سارة علي', 'خالد إبراهيم', 'مريم حسن');
