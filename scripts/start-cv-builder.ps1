param([switch]$NoBuild)
$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent $PSScriptRoot
$advisorEnv = Join-Path $repoDir 'sevices/6.advisor_chatbot-service/.env'
if (-not (Test-Path -LiteralPath $advisorEnv)) { throw 'Configure Advisor .env first.' }
$lines = [System.Collections.Generic.List[string]]::new()
Get-Content -LiteralPath $advisorEnv -Encoding UTF8 | ForEach-Object { $lines.Add($_) }
if (-not ($lines | Where-Object { $_ -match '^CV_BUILDER_INTERNAL_KEY=.+' })) {
  $bytes = New-Object byte[] 32
  $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
  try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
  $lines.Add('CV_BUILDER_INTERNAL_KEY=' + [Convert]::ToBase64String($bytes))
  [System.IO.File]::WriteAllLines($advisorEnv, $lines, [System.Text.UTF8Encoding]::new($false))
}
& (Join-Path $PSScriptRoot 'prepare-docker-env.ps1')
Push-Location $repoDir
try {
  # Read-only preflight: do not deploy API/worker before reviewed migrations exist.
  & (Join-Path $PSScriptRoot 'build-cv-builder-migrations.ps1')
  python (Join-Path $PSScriptRoot 'cv-builder-doctor.py') $advisorEnv
  if ($LASTEXITCODE -ne 0) { throw 'CV Builder preflight failed. Review .local/cv-builder/cv-builder-reviewed.sql and apply missing migrations; inspect individual checks above. Running stack kept.' }
  docker compose --profile cv-builder config --quiet
  if ($LASTEXITCODE -ne 0) { throw 'Compose configuration invalid.' }
  if (-not $NoBuild) {
    docker compose --profile cv-builder build cv-builder advisor gateway frontend
    if ($LASTEXITCODE -ne 0) { throw 'Build failed; running stack kept.' }
  }
  docker compose --profile cv-builder up -d --no-deps --wait --wait-timeout 180 advisor advisor-worker cv-builder cv-builder-worker gateway frontend
  if ($LASTEXITCODE -ne 0) { throw 'Inspect docker compose --profile cv-builder logs for failed readiness.' }
} finally { Pop-Location }
