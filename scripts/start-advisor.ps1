param([int]$Port = 8003)
$ErrorActionPreference = 'Stop'
$serviceDir = Join-Path (Split-Path -Parent $PSScriptRoot) 'services/6.advisor_chatbot-service'
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
  throw "Port $Port is already in use; reuse or stop its current owner first."
}
if (-not (Test-Path -LiteralPath (Join-Path $serviceDir '.env'))) {
  throw 'Configure Service6 .env from .env.example before starting.'
}
Push-Location $serviceDir
try { python -m uvicorn app.main:app --host 127.0.0.1 --port $Port --no-access-log }
finally { Pop-Location }
