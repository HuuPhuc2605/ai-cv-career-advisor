$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent $PSScriptRoot
$outputDir = Join-Path $repoDir '.local/cv-builder'
New-Item -ItemType Directory -Force -Path $outputDir | Out-Null
$paths = @(
  'sevices/6.advisor_chatbot-service/migrations/202610200004_builder_evidence.sql',
  'sevices/7.cv-builder-service/migrations/202610200001_builder.sql'
)
$parts = foreach ($path in $paths) {
  '-- Source: ' + $path
  Get-Content -LiteralPath (Join-Path $repoDir $path) -Raw -Encoding UTF8
}
$target = Join-Path $outputDir 'cv-builder-reviewed.sql'
[System.IO.File]::WriteAllText($target, ($parts -join "`n"), [System.Text.UTF8Encoding]::new($false))
Write-Host "Prepared $target; review and apply only after Advisor001/002 and Parser history are present."
