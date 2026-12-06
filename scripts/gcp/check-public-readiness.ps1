[CmdletBinding()]
param(
  [string]$EnvFile = 'deploy/gcp/.env.production',
  [string]$EvidenceFile = '.local/gcp/public-readiness.json'
)

$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location -LiteralPath $repoDir
$blockers = [System.Collections.Generic.List[string]]::new()

function Add-Blocker([string]$Message) { $blockers.Add($Message) }

function Get-EnvValue([string]$Name) {
  if (-not (Test-Path -LiteralPath $EnvFile)) { return $null }
  $line = Get-Content -LiteralPath $EnvFile | Where-Object { $_ -match "^$Name=" } | Select-Object -First 1
  if (-not $line) { return $null }
  return ($line -replace "^$Name=", '').Trim()
}

if (-not (Test-Path -LiteralPath $EnvFile)) {
  Add-Blocker "Missing $EnvFile; create it from deploy/gcp/.env.production.example and never commit the real file."
} else {
  foreach ($name in @('IMAGE_REGISTRY', 'IMAGE_TAG', 'PUBLIC_ORIGIN', 'RABBITMQ_USER', 'RABBITMQ_PASSWORD', 'REDIS_PASSWORD')) {
    $value = Get-EnvValue $name
    if ([string]::IsNullOrWhiteSpace($value)) { Add-Blocker "Missing $name in $EnvFile." }
  }
  $origin = Get-EnvValue 'PUBLIC_ORIGIN'
  if ($origin -notmatch '^https://') { Add-Blocker 'PUBLIC_ORIGIN must be a real HTTPS origin before public traffic.' }
  if ((Get-Content -LiteralPath $EnvFile -Raw) -match '(?im)replace-with|your-project|example\.com') {
    Add-Blocker "$EnvFile still contains a placeholder value."
  }
}

$runtimeEnvDir = Join-Path (Split-Path -Parent $EnvFile) 'env'
foreach ($service in @('gateway', 'user-service', 'workflow', 'parser', 'matcher', 'advisor', 'cv-builder')) {
  $serviceEnv = Join-Path $runtimeEnvDir "$service.env"
  if (-not (Test-Path -LiteralPath $serviceEnv)) { Add-Blocker "Missing runtime env: $serviceEnv." }
}

$gcloud = Get-Command gcloud.exe -ErrorAction SilentlyContinue
if (-not $gcloud) {
  Add-Blocker 'Google Cloud CLI (gcloud) is not installed; project and deploy permissions cannot be verified.'
} else {
  $activeAccount = (& $gcloud.Source auth list --filter=status:ACTIVE --format='value(account)' 2>$null | Select-Object -First 1)
  $project = (& $gcloud.Source config get-value project 2>$null | Select-Object -First 1)
  if ([string]::IsNullOrWhiteSpace($activeAccount)) { Add-Blocker 'gcloud has no ACTIVE account.' }
  if ([string]::IsNullOrWhiteSpace($project) -or $project -eq '(unset)') { Add-Blocker 'gcloud has no configured project.' }
}

$docker = Get-Command docker.exe -ErrorAction SilentlyContinue
if (-not $docker) {
  Add-Blocker 'Docker CLI is not installed; production image manifests cannot be checked.'
} elseif ((Test-Path -LiteralPath $EnvFile)) {
  $registry = Get-EnvValue 'IMAGE_REGISTRY'
  $tag = Get-EnvValue 'IMAGE_TAG'
  if (-not [string]::IsNullOrWhiteSpace($registry) -and -not [string]::IsNullOrWhiteSpace($tag) -and $tag -notmatch 'replace-with|your-project') {
    foreach ($image in @('cvision-frontend', 'cvision-gateway', 'cvision-workflow', 'cvision-user-service', 'cvision-parser', 'cvision-matcher', 'cvision-advisor', 'cvision-cv-builder')) {
      & $docker.Source manifest inspect "$registry/$image`:$tag" *> $null
      if ($LASTEXITCODE -ne 0) { Add-Blocker "Image is missing or registry login failed: $registry/$image`:$tag." }
    }
  }
}

if (Test-Path -LiteralPath $EnvFile) {
  & (Join-Path $PSScriptRoot 'validate-production-config.ps1') -EnvFile $EnvFile *> $null
  if ($LASTEXITCODE -ne 0) { Add-Blocker 'Production Compose/env validation failed.' }
}

$trackedEnv = @(git ls-files | Where-Object { $_ -match '(^|/)(\.env$|\.env\.(?!example$)|.*\.pem$|.*service-account.*\.json$)' })
if ($trackedEnv.Count -gt 0) { Add-Blocker ('Sensitive files are tracked by Git: ' + ($trackedEnv -join ', ')) }

if ((git status --porcelain)) { Add-Blocker 'Working tree is dirty; review and commit the release before going public.' }

$requiredEvidence = @('migrationsApplied', 'e2eSyntheticPassed', 'tenantIsolationPassed', 'backupRestoreTested', 'monitoringConfigured', 'tlsVerified')
if (-not (Test-Path -LiteralPath $EvidenceFile)) {
  Add-Blocker "Missing cloud evidence $EvidenceFile; set fields true only after real checks."
} else {
  try { $evidence = Get-Content -LiteralPath $EvidenceFile -Raw | ConvertFrom-Json }
  catch { Add-Blocker "Cloud evidence is not valid JSON: $EvidenceFile."; $evidence = $null }
  if ($null -ne $evidence) {
    foreach ($name in $requiredEvidence) {
      if ($evidence.$name -ne $true) { Add-Blocker "Evidence field is not confirmed true: $name." }
    }
  }
}

if ($blockers.Count -gt 0) {
  Write-Host 'PUBLIC BLOCKED. Unmet conditions:' -ForegroundColor Red
  $blockers | ForEach-Object { Write-Host "- $_" }
  exit 1
}

Write-Host 'PUBLIC READY: local, cloud access, image, migration, E2E, backup, monitoring and TLS gates passed.' -ForegroundColor Green
