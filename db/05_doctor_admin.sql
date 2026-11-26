-- إدارة الأطباء من الواجهة: الحذف "ناعم" حتى لا يضيع سجل المواعيد القديمة
SET client_encoding = 'UTF8';
ALTER TABLE doctors ADD COLUMN IF NOT EXISTS active BOOLEAN NOT NULL DEFAULT true;
