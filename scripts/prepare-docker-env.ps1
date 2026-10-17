$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent $PSScriptRoot
$envDir = Join-Path $repoDir '.local/docker/env'
New-Item -ItemType Directory -Force -Path $envDir | Out-Null
$sources = @{
  'gateway' = 'sevices/1.api-gateway'
  'user-service' = 'sevices/3.user-service'
  'workflow' = 'sevices/2.workflow-orchestrator'
  'parser' = 'sevices/4.document_parser-service'
  'matcher' = 'sevices/5.matching_gap-analysis'
  'advisor' = 'sevices/6.advisor_chatbot-service'
}
foreach ($name in $sources.Keys) {
  $sourcePath = Join-Path $repoDir ($sources[$name] + '/.env')
  if (-not (Test-Path -LiteralPath $sourcePath)) {
    throw "Missing $($sources[$name])/.env; fill its .env.example first."
  }
  $lines = Get-Content -LiteralPath $sourcePath -Encoding UTF8
  $clean = @()
  $lineNumber = 0
  foreach ($line in $lines) {
    $lineNumber++
    if ($line -match '^\s*(#.*)?$') { continue }
    if ($line -match '^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$') {
      $key = $Matches[1]
      $value = $Matches[2]
      # Compose interpolates unquoted/double-quoted dollars; keep secret values literal.
      if (-not $value.TrimStart().StartsWith("'")) { $value = $value.Replace('$', '$$') }
      $clean += $key + '=' + $value
    } else {
      Write-Warning "$name env line $lineNumber ignored: not a KEY=value assignment."
    }
  }
  [System.IO.File]::WriteAllLines((Join-Path $envDir "$name.env"), $clean,
    [System.Text.UTF8Encoding]::new($false))
  Write-Host "Prepared $name environment (source unchanged)."
}
