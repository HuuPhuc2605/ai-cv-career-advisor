param([switch]$Restart, [switch]$Install)
$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent $PSScriptRoot
$serviceDir = Join-Path $repoDir 'services/5.matching_gap-analysis'
$logDir = Join-Path $repoDir '.local/matcher'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$pythonPath = (Get-Command python.exe).Source
if ($Install) {
  & $pythonPath -m pip install -r (Join-Path $serviceDir 'requirements-runtime.lock')
  if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
  & $pythonPath -m pip install -e (Join-Path $repoDir 'packages')
  if ($LASTEXITCODE -ne 0) { throw 'Shared runtime installation failed.' }
}
$listener = Get-NetTCPConnection -State Listen -LocalPort 8005 -ErrorAction SilentlyContinue | Select-Object -First 1
if ($listener) {
  $owner = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
  if ($owner.CommandLine -notmatch 'uvicorn.+app\.jd_main:app') { throw 'Port 8005 belongs to another application.' }
  if ($Restart) {
    Stop-Process -Id $listener.OwningProcess
    Wait-Process -Id $listener.OwningProcess -Timeout 15 -ErrorAction SilentlyContinue
    $listener = $null
  }
}
if (-not $listener) {
  $process = Start-Process -WindowStyle Hidden -FilePath $pythonPath -WorkingDirectory $serviceDir -ArgumentList @('-m','uvicorn','app.jd_main:app','--host','127.0.0.1','--port','8005') -PassThru -RedirectStandardOutput (Join-Path $logDir 'api.out.log') -RedirectStandardError (Join-Path $logDir 'api.err.log')
  Set-Content -LiteralPath (Join-Path $logDir 'api.pid') -Value $process.Id
  Write-Host "Matcher PID: $($process.Id)"
}
Write-Host 'Readiness: http://127.0.0.1:8005/ready ; requires deployed migrations and prepared model.'
