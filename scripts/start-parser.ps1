param([switch]$RestartApi, [switch]$RestartWorker)
$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent $PSScriptRoot
$parserDir = Join-Path $repoDir 'services/4.document_parser-service'
$logDir = Join-Path $repoDir '.local/parser'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$pythonPath = (Get-Command python.exe).Source
$listener = Get-NetTCPConnection -State Listen -LocalPort 8001 -ErrorAction SilentlyContinue | Select-Object -First 1
if ($listener) {
  $owner = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
  if ($owner.CommandLine -notmatch 'uvicorn.+app\.main:app') { throw 'Port 8001 belongs to another application; no process was stopped.' }
}
if ($listener -and $RestartApi) {
  $apiProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
  if ($apiProcess.CommandLine -notmatch 'uvicorn.+app\.main:app') { throw 'Port 8001 belongs to a different application.' }
  Stop-Process -Id $listener.OwningProcess
  Wait-Process -Id $listener.OwningProcess -Timeout 10 -ErrorAction SilentlyContinue
  $listener = $null
}
if ($listener) { Write-Host "Existing Parser API PID: $($listener.OwningProcess)" }
if (-not $listener) {
  $api = Start-Process -WindowStyle Hidden -FilePath $pythonPath -WorkingDirectory $parserDir -ArgumentList @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8001') -PassThru -RedirectStandardOutput (Join-Path $logDir 'api.out.log') -RedirectStandardError (Join-Path $logDir 'api.err.log')
  Write-Host "Parser API PID: $($api.Id)"
  Set-Content -LiteralPath (Join-Path $logDir 'api.pid') -Value $api.Id
}
if ($RestartWorker -and (Test-Path -LiteralPath (Join-Path $logDir 'worker.pid'))) {
  $workerPid = [int](Get-Content -LiteralPath (Join-Path $logDir 'worker.pid'))
  $managedWorker = Get-CimInstance Win32_Process -Filter "ProcessId=$workerPid"
  if ($managedWorker -and $managedWorker.CommandLine -match 'celery.+app\.workers\.parse_worker\.celery_app.+worker') {
    Stop-Process -Id $workerPid
    Wait-Process -Id $workerPid -Timeout 5 -ErrorAction SilentlyContinue
  }
}
$workers = Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^python(w)?\.exe$' -and $_.CommandLine -match 'celery.+app\.workers\.parse_worker\.celery_app.+worker' }
if (-not $workers) {
  $workerName = 'parser-' + [guid]::NewGuid().ToString('N').Substring(0,12) + '@%h'
  $worker = Start-Process -WindowStyle Hidden -FilePath $pythonPath -WorkingDirectory $parserDir -ArgumentList @('-m','celery','-A','app.workers.parse_worker.celery_app','worker','--loglevel=INFO','--pool=threads','--concurrency=1','--without-gossip','--without-mingle',"--hostname=$workerName") -PassThru -RedirectStandardOutput (Join-Path $logDir 'worker.out.log') -RedirectStandardError (Join-Path $logDir 'worker.err.log')
  Write-Host "Parser worker PID: $($worker.Id)"
  Set-Content -LiteralPath (Join-Path $logDir 'worker.pid') -Value $worker.Id
} else { Write-Host 'An existing Parser worker was kept.' }
Write-Host "Logs: $logDir"
$ready = $false
for ($attempt = 0; $attempt -lt 2; $attempt++) {
  try {
    $response = Invoke-RestMethod -Uri 'http://127.0.0.1:8001/ready' -TimeoutSec 30
    if ($response.status -eq 'ready') { $ready = $true; break }
  } catch { }
  Start-Sleep -Seconds 1
}
if ($ready) { Write-Host 'Parser API and worker are ready.' }
else { Write-Warning 'Parser started but dependencies are not ready; check the logs and /ready before uploading.' }
