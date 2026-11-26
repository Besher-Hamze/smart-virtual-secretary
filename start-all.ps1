# تشغيل كل خدمات السكرتيرة الذكية محلياً
# الاستخدام: انقر بزر الفأرة الأيمن > Run with PowerShell   أو:   powershell -ExecutionPolicy Bypass -File start-all.ps1
$ErrorActionPreference = 'Continue'
$R = $PSScriptRoot
New-Item -ItemType Directory -Force "$R\data\qdrant", "$R\data\logs" | Out-Null

function Test-Port($port) { (Test-NetConnection 127.0.0.1 -Port $port -InformationLevel Quiet -WarningAction SilentlyContinue) }
function Say($msg, $color = 'Gray') { Write-Host $msg -ForegroundColor $color }

Say "=== السكرتيرة الافتراضية الذكية ===" Cyan

# 1) PostgreSQL (خدمة Windows)
$pg = Get-Service postgresql* -ErrorAction SilentlyContinue | Select-Object -First 1
if ($pg -and $pg.Status -ne 'Running') { Start-Service $pg.Name }
Say ("PostgreSQL : " + $(if (Test-Port 5432) { 'يعمل' } else { 'متوقف!' }))

# 2) Ollama
if (-not (Test-Port 11434)) { Start-Process ollama -ArgumentList 'serve' -WindowStyle Hidden; Start-Sleep 3 }
Say ("Ollama     : " + $(if (Test-Port 11434) { 'يعمل' } else { 'متوقف!' }))

# 3) Qdrant (قاعدة المتجهات لـ RAG)
if (-not (Test-Port 6333)) {
  $env:QDRANT__STORAGE__STORAGE_PATH = "$R\data\qdrant"; $env:QDRANT__SERVICE__HOST = '127.0.0.1'; $env:QDRANT__TELEMETRY_DISABLED = 'true'
  Start-Process "$R\tools\qdrant\qdrant.exe" -WorkingDirectory "$R\data" -WindowStyle Hidden `
    -RedirectStandardOutput "$R\data\logs\qdrant.log" -RedirectStandardError "$R\data\logs\qdrant.err.log"
}

# 4) Mailpit (صندوق بريد محلي للتذكيرات)
if (-not (Test-Port 8025)) {
  Start-Process "$R\tools\mailpit\mailpit.exe" -ArgumentList '--listen', '127.0.0.1:8025', '--smtp', '127.0.0.1:1025', '--database', "$R\data\mailpit.db", '--smtp-auth-accept-any', '--smtp-auth-allow-insecure' `
    -WindowStyle Hidden -RedirectStandardOutput "$R\data\logs\mailpit.log" -RedirectStandardError "$R\data\logs\mailpit.err.log"
}

# 5) Whisper (تحويل الكلام إلى نص)
if (-not (Test-Port 8080)) {
  $model = Get-ChildItem "$R\tools\whisper\models" -Filter 'ggml-*.bin' | Sort-Object Length -Descending | Select-Object -First 1
  $exe = Get-ChildItem "$R\tools\whisper" -Recurse -Filter 'whisper-server.exe' | Select-Object -First 1
  if ($model -and $exe) {
    Start-Process $exe.FullName -ArgumentList '-m', $model.FullName, '--host', '127.0.0.1', '--port', '8080', '-l', 'ar', '-t', '6' `
      -WorkingDirectory $exe.DirectoryName -WindowStyle Hidden -RedirectStandardOutput "$R\data\logs\whisper.log" -RedirectStandardError "$R\data\logs\whisper.err.log"
  }
}

# 6) N8N
if (-not (Test-Port 5678)) {
  $env:N8N_USER_FOLDER = "$R\data"
  $env:GENERIC_TIMEZONE = 'Asia/Damascus'; $env:TZ = 'Asia/Damascus'
  $env:N8N_DEFAULT_LOCALE = 'en'
  $env:N8N_RESTRICT_FILE_ACCESS_TO = "$R\web;$R\knowledge;$R\samples"
  $env:N8N_DIAGNOSTICS_ENABLED = 'false'; $env:N8N_VERSION_NOTIFICATIONS_ENABLED = 'false'; $env:N8N_PERSONALIZATION_ENABLED = 'false'
  $env:N8N_SECURE_COOKIE = 'false'; $env:N8N_HOST = 'localhost'; $env:WEBHOOK_URL = 'http://localhost:5678/'
  $env:N8N_RUNNERS_ENABLED = 'true'; $env:N8N_BLOCK_ENV_ACCESS_IN_NODE = 'false'
  $env:N8N_PAYLOAD_SIZE_MAX = '32'
  $env:EXECUTIONS_DATA_PRUNE = 'true'; $env:EXECUTIONS_DATA_MAX_AGE = '168'
  Start-Process cmd.exe -ArgumentList '/c', 'n8n', 'start' -WorkingDirectory $R -WindowStyle Minimized `
    -RedirectStandardOutput "$R\data\logs\n8n.log" -RedirectStandardError "$R\data\logs\n8n.err.log"
  Say "N8N        : جارِ التشغيل..."
  for ($i = 0; $i -lt 60 -and -not (Test-Port 5678); $i++) { Start-Sleep 2 }
}

Start-Sleep 2
Say ""
foreach ($s in @(@('N8N', 5678), @('Qdrant', 6333), @('Mailpit', 8025), @('Whisper', 8080), @('Ollama', 11434), @('PostgreSQL', 5432))) {
  $ok = Test-Port $s[1]
  Say ("{0,-11}: {1}" -f $s[0], $(if ($ok) { "يعمل  (المنفذ $($s[1]))" } else { 'متوقف' })) $(if ($ok) { 'Green' } else { 'Red' })
}
Say ""
Say "واجهة السكرتيرة : $R\web\index.html   (تعمل مع الميكروفون)" Cyan
Say "                  أو http://localhost:5678/webhook/app   (بدون ميكروفون)" Cyan
Say "محرر N8N        : http://localhost:5678   (admin@clinic.local / Secretary2026!)" Cyan
Say "صندوق البريد    : http://localhost:8025" Cyan
Say "لوحة Qdrant     : http://localhost:6333/dashboard" Cyan
Start-Process "$R\web\index.html"
