# تثبيت السكرتيرة الذكية على جهاز جديد (مرة واحدة فقط)
# المتطلبات المسبقة: Node.js 24+  و  Ollama  و  PostgreSQL  و  Python 3
# التشغيل:  powershell -ExecutionPolicy Bypass -File setup.ps1
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$R = $PSScriptRoot
function Step($m) { Write-Host "`n== $m" -ForegroundColor Cyan }

Step 'التحقق من المتطلبات'
foreach ($c in 'node', 'npm', 'ollama', 'python') {
  if (-not (Get-Command $c -ErrorAction SilentlyContinue)) { throw "البرنامج غير مثبت: $c" }
}
$pgDir = Get-ChildItem 'C:\Program Files\PostgreSQL' -Directory -ErrorAction SilentlyContinue | Sort-Object { [int]$_.Name } -Descending | Select-Object -First 1
if (-not $pgDir) { throw 'PostgreSQL غير مثبت' }
$psql = Join-Path $pgDir.FullName 'bin\psql.exe'

Step 'تثبيت N8N'
if (-not (Get-Command n8n.cmd -ErrorAction SilentlyContinue)) { npm install -g n8n@2.46.7 }

Step 'تنزيل النماذج اللغوية (qwen2.5:7b للفهم، bge-m3 للمتجهات)'
$have = (ollama list) -join "`n"
foreach ($m in 'qwen2.5:7b', 'bge-m3') {
  # لا نعيد التنزيل إذا نُسخ النموذج يدوياً (قد يكون حجمه عدة GB)
  if ($have -match [regex]::Escape($m)) { Write-Host "$m موجود مسبقاً" } else { ollama pull $m }
}

Step 'تنزيل الأدوات: Qdrant و Mailpit و Whisper'
$T = "$R\tools"
New-Item -ItemType Directory -Force $T | Out-Null
function Get-File($url, $out) {
  if (Test-Path $out) { return }
  Invoke-WebRequest $url -OutFile "$out.part" -UseBasicParsing
  Move-Item "$out.part" $out
}
function Get-Tool($url, $name) {
  if (Test-Path "$T\$name") { return }
  Get-File $url "$T\$name.zip"
  Expand-Archive "$T\$name.zip" "$T\$name" -Force
  Remove-Item "$T\$name.zip"
}
Get-Tool 'https://github.com/qdrant/qdrant/releases/download/v1.20.0/qdrant-x86_64-pc-windows-msvc.zip' 'qdrant'
Get-Tool 'https://github.com/axllent/mailpit/releases/download/v1.33.1/mailpit-windows-amd64.zip' 'mailpit'
Get-Tool 'https://github.com/ggml-org/whisper.cpp/releases/download/b5454/whisper-bin-x64.zip' 'whisper'
New-Item -ItemType Directory -Force "$T\whisper\models" | Out-Null
Get-File 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin' "$T\whisper\models\ggml-small.bin"

Step 'إنشاء قاعدة البيانات secretary'
$env:PGCLIENTENCODING = 'UTF8'
$sec = Read-Host 'كلمة مرور المستخدم postgres في PostgreSQL' -AsSecureString
$env:PGPASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
$exists = & $psql -U postgres -h localhost -tAc "SELECT 1 FROM pg_database WHERE datname = 'secretary'"
if ($LASTEXITCODE -ne 0) { throw 'تعذر الاتصال بـ PostgreSQL، تحقق من كلمة المرور' }
if ("$exists".Trim() -ne '1') {
  & $psql -U postgres -h localhost -c "DO `$`$BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'secretary') THEN CREATE ROLE secretary LOGIN PASSWORD 'secretary_pass'; END IF; END`$`$;"
  & $psql -U postgres -h localhost -c "CREATE DATABASE secretary OWNER secretary ENCODING 'UTF8' TEMPLATE template0;"
  & $psql -U postgres -h localhost -d secretary -c "CREATE EXTENSION IF NOT EXISTS btree_gist;"
  & $psql -U postgres -h localhost -c "ALTER DATABASE secretary SET timezone TO 'Asia/Damascus';"
  $env:PGPASSWORD = 'secretary_pass'
  foreach ($f in '01_schema.sql', '02_seed.sql', '03_functions.sql') {
    & $psql -U secretary -h localhost -d secretary -q -f "$R\db\$f"
    if ($LASTEXITCODE -ne 0) { throw "فشل تنفيذ $f" }
  }
} else {
  Write-Host 'قاعدة البيانات موجودة مسبقاً، لن تُعدَّل.'
}
Remove-Item Env:PGPASSWORD

Step 'تجهيز سير العمل وبيانات الاتصال في N8N'
$env:N8N_USER_FOLDER = "$R\data"
python "$R\scripts\build_workflows.py"
n8n.cmd import:credentials --input="$R\setup\credentials.json"
n8n.cmd import:workflow --separate --input="$R\workflows"

Step 'تشغيل الخدمات'
& "$R\start-all.ps1"

Step 'إنشاء حساب N8N ونشر سير العمل وبناء قاعدة المعرفة'
$owner = @{ email = 'admin@clinic.local'; firstName = 'Office'; lastName = 'Admin'; password = 'Secretary2026!' } | ConvertTo-Json
for ($i = 0; $i -lt 40; $i++) {
  try { Invoke-RestMethod -Method Post 'http://localhost:5678/rest/owner/setup' -Body $owner -ContentType 'application/json' | Out-Null; break }
  catch {
    $code = $_.Exception.Response.StatusCode.value__
    if ($code -eq 400) { break }      # الحساب موجود مسبقاً
    Start-Sleep 3
  }
}
python "$R\scripts\deploy.py"
Invoke-WebRequest 'http://localhost:5678/webhook/ingest' -UseBasicParsing -TimeoutSec 600 | Out-Null

Write-Host "`nتم التثبيت. للتشغيل لاحقاً استخدم start-all.ps1" -ForegroundColor Green
