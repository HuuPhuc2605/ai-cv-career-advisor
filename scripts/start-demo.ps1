param([switch]$Install)
$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent $PSScriptRoot
$serviceDir = Join-Path $repoDir 'services/3.user-service'
$frontendDir = Join-Path $repoDir 'frontend'
$gatewayDir = Join-Path $repoDir 'services/1.api-gateway'
$logDir = Join-Path $repoDir '.local/demo'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
if (-not (Test-Path -LiteralPath (Join-Path $serviceDir '.env'))) {
  Copy-Item -LiteralPath (Join-Path $serviceDir '.env.example') -Destination (Join-Path $serviceDir '.env')
  throw 'Fill Supabase configuration in services/3.user-service/.env, then run again.'
}
foreach ($projectDir in @($serviceDir, $frontendDir)) {
  if ($Install -or -not (Test-Path -LiteralPath (Join-Path $projectDir 'node_modules'))) {
    Push-Location $projectDir
    try { & npm.cmd ci; if ($LASTEXITCODE -ne 0) { throw 'npm ci failed.' } } finally { Pop-Location }
  }
}
if (-not (Test-Path -LiteralPath (Join-Path $gatewayDir '.env'))) {
  Copy-Item -LiteralPath (Join-Path $gatewayDir '.env.example') -Destination (Join-Path $gatewayDir '.env')
  throw 'Fill SUPABASE_URL in services/1.api-gateway/.env, then run again.'
}
$targets = @(
  @{ Name = 'user-service'; Port = 3001; Directory = $serviceDir; Args = @('src/index.js') },
  @{ Name = 'api-gateway'; Port = 3000; Directory = $gatewayDir; Args = @('src/server.js') },
  @{ Name = 'frontend'; Port = 5173; Directory = $frontendDir; Args = @('node_modules/vite/bin/vite.js', '--host', '127.0.0.1') }
)
foreach ($target in $targets) {
  $existing = Get-NetTCPConnection -State Listen -LocalPort $target.Port -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($existing) { Write-Host "Port $($target.Port) already in use; keeping existing process $($existing.OwningProcess)."; continue }
  $process = Start-Process -WindowStyle Hidden -FilePath (Get-Command node.exe).Source -ArgumentList $target.Args -WorkingDirectory $target.Directory -PassThru -RedirectStandardOutput (Join-Path $logDir "$($target.Name).out.log") -RedirectStandardError (Join-Path $logDir "$($target.Name).err.log")
  Write-Host "$($target.Name) PID: $($process.Id)"
}
$available = $false
for ($attempt = 0; $attempt -lt 40; $attempt++) {
  try {
    $health = Invoke-RestMethod -Uri 'http://127.0.0.1:5173/health' -TimeoutSec 2
    $userHealth = Invoke-RestMethod -Uri 'http://127.0.0.1:3001/health' -TimeoutSec 2
    if ($health.service -eq 'api-gateway' -and $userHealth.service -eq 'user-service') { $available = $true; break }
  } catch { }
  Start-Sleep -Milliseconds 500
}
if (-not $available) { throw "Local demo did not start. Check logs in $logDir." }
Write-Host 'Local demo: http://127.0.0.1:5173'
Write-Host 'Supabase readiness: cd services/3.user-service; npm run doctor'
Write-Host 'Auth needs Supabase tables/email setup; guest workspace remains sample data.'
Write-Host 'Real upload/JSON also needs Workflow + Parser API + Parser worker. See LOCAL_DEMO_README.md.'
