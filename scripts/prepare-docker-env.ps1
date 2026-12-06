$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent $PSScriptRoot
$envDir = Join-Path $repoDir '.local/docker/env'
New-Item -ItemType Directory -Force -Path $envDir | Out-Null
$sources = @{
  'gateway' = 'services/1.api-gateway'
  'user-service' = 'services/3.user-service'
  'workflow' = 'services/2.workflow-orchestrator'
  'parser' = 'services/4.document_parser-service'
  'matcher' = 'services/5.matching_gap-analysis'
  'advisor' = 'services/6.advisor_chatbot-service'
}

function Get-EnvValue([string[]]$lines, [string]$name) {
  $line = $lines | Where-Object { $_ -match "^\s*$([regex]::Escape($name))\s*=\s*(.*)$" } | Select-Object -First 1
  if (-not $line) { return $null }
  $value = [regex]::Match($line, "^\s*$([regex]::Escape($name))\s*=\s*(.*)$").Groups[1].Value.Trim()
  if (($value.StartsWith("'") -and $value.EndsWith("'")) -or
      ($value.StartsWith('"') -and $value.EndsWith('"'))) {
    $value = $value.Substring(1, $value.Length - 2)
  }
  return $value
}

# Workflow, Parser, Matcher and Advisor use the same Supabase project. Keep the
# generated backend env aligned with the currently active key so a rotated key
# in another service cannot leave the stack unhealthy.
$sharedSupabasePath = Join-Path $repoDir 'services/5.matching_gap-analysis/.env'
$sharedSupabaseLines = Get-Content -LiteralPath $sharedSupabasePath -Encoding UTF8
$sharedSupabaseUrl = Get-EnvValue $sharedSupabaseLines 'SUPABASE_URL'
$sharedSupabaseSecret = Get-EnvValue $sharedSupabaseLines 'SUPABASE_SECRET_KEY'
if ([string]::IsNullOrWhiteSpace($sharedSupabaseUrl) -or [string]::IsNullOrWhiteSpace($sharedSupabaseSecret)) {
  throw 'Matcher .env must contain the active SUPABASE_URL and SUPABASE_SECRET_KEY before preparing Docker env.'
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
  if ($name -in @('workflow', 'parser')) {
    $backendSupabaseUrl = Get-EnvValue $lines 'SUPABASE_URL'
    if ($backendSupabaseUrl -ne $sharedSupabaseUrl) {
      throw "$name and Matcher must use the same SUPABASE_URL before preparing Docker env."
    }
    $clean = @($clean | Where-Object { $_ -notmatch '^SUPABASE_SECRET_KEY=' })
    $clean += 'SUPABASE_SECRET_KEY=' + $sharedSupabaseSecret.Replace('$', '$$')
  }
  if ($name -eq 'advisor') {
    # Keep Advisor on the same verified Gemini credential as Parser. This
    # prevents chat from using a stale key after a provider key rotation.
    $parserPath = Join-Path $repoDir 'services/4.document_parser-service/.env'
    $parserLines = Get-Content -LiteralPath $parserPath -Encoding UTF8
    $sharedGeminiKey = Get-EnvValue $parserLines 'GOOGLE_AI_API_KEY'
    if ([string]::IsNullOrWhiteSpace($sharedGeminiKey)) {
      $sharedGeminiKey = Get-EnvValue $parserLines 'LLM_API_KEY'
    }
    if ([string]::IsNullOrWhiteSpace($sharedGeminiKey)) {
      throw 'Parser .env must contain GOOGLE_AI_API_KEY or LLM_API_KEY before preparing Advisor env.'
    }
    $clean = @($clean | Where-Object { $_ -notmatch '^GEMINI_API_KEY=' })
    $clean += 'GEMINI_API_KEY=' + $sharedGeminiKey.Replace('$', '$$')
  }
  [System.IO.File]::WriteAllLines((Join-Path $envDir "$name.env"), $clean,
    [System.Text.UTF8Encoding]::new($false))
  Write-Host "Prepared $name environment (source unchanged)."
}
