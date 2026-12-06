[CmdletBinding()]
param(
  [string]$EnvFile = 'deploy/gcp/.env.production'
)

$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location -LiteralPath $repoDir

if (-not (Test-Path -LiteralPath $EnvFile)) {
  throw "Missing production env file: $EnvFile"
}

$content = Get-Content -LiteralPath $EnvFile -Raw
foreach ($name in @('IMAGE_REGISTRY', 'IMAGE_TAG', 'PUBLIC_ORIGIN', 'RABBITMQ_USER', 'RABBITMQ_PASSWORD', 'REDIS_PASSWORD')) {
  if ($content -notmatch "(?m)^$name=.+$") { throw "Missing $name in $EnvFile" }
}
if ($content -match '(?im)replace-with|your-project|example\.com') {
  throw 'Production env still contains a placeholder value.'
}
if ($content -notmatch '(?m)^PUBLIC_ORIGIN=https://') {
  throw 'PUBLIC_ORIGIN must use HTTPS.'
}

$runtimeEnvDir = Join-Path (Split-Path -Parent $EnvFile) 'env'
foreach ($service in @('gateway', 'user-service', 'workflow', 'parser', 'matcher', 'advisor', 'cv-builder')) {
  $serviceEnv = Join-Path $runtimeEnvDir "$service.env"
  if (-not (Test-Path -LiteralPath $serviceEnv)) {
    throw "Missing runtime env file: $serviceEnv"
  }
}

$compose = 'deploy/gcp/compose.production.yaml'
docker compose --env-file $EnvFile -f $compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Production Compose configuration is invalid.' }

Write-Host 'Production Compose configuration is valid and required metadata is present.'
