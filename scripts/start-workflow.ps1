param([switch]$Restart)
$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent $PSScriptRoot
$workflowDir = Join-Path $repoDir 'services/2.workflow-orchestrator'
$logDir = Join-Path $repoDir '.local/workflow'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$listener = Get-NetTCPConnection -State Listen -LocalPort 8002 -ErrorAction SilentlyContinue | Select-Object -First 1
if ($listener) {
  $owner = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
  if ($owner.CommandLine -notmatch 'com\.aicv\.workflow\.WorkflowApplication') { throw 'Port 8002 belongs to another application; no process was stopped.' }
}
if ($listener -and $Restart) {
  $workflowProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
  if ($workflowProcess.CommandLine -notmatch 'com\.aicv\.workflow\.WorkflowApplication') { throw 'Port 8002 belongs to another application.' }
  Stop-Process -Id $listener.OwningProcess
  Wait-Process -Id $listener.OwningProcess -Timeout 10 -ErrorAction SilentlyContinue
  $listener = $null
}
if (-not $listener) {
  $launcher = Start-Process -WindowStyle Hidden -FilePath (Get-Command node.exe).Source -ArgumentList @('scripts/start.cjs') -WorkingDirectory $workflowDir -PassThru -RedirectStandardOutput (Join-Path $logDir 'workflow.out.log') -RedirectStandardError (Join-Path $logDir 'workflow.err.log')
  Write-Host "Workflow launcher PID: $($launcher.Id)"
} else { Write-Host 'Existing Workflow was kept.' }
