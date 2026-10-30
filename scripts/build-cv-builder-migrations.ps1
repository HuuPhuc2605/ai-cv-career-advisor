$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent $PSScriptRoot
$outputDir = Join-Path $repoDir '.local/cv-builder'
New-Item -ItemType Directory -Force -Path $outputDir | Out-Null
$paths = @(
  'sevices/6.advisor_chatbot-service/migrations/202610200004_builder_evidence.sql',
  'sevices/7.cv-builder-service/migrations/202610200001_builder.sql',
  'sevices/7.cv-builder-service/migrations/202610210001_pdf_fast_path.sql',
  'sevices/7.cv-builder-service/migrations/202610210002_queue_age.sql',
  'sevices/7.cv-builder-service/migrations/202610210004_hard_delete_drafts.sql',
  'sevices/7.cv-builder-service/migrations/202610220001_draft_list.sql',
  'sevices/6.advisor_chatbot-service/migrations/202610210004_github_bulk_delete.sql',
  'sevices/7.cv-builder-service/migrations/202610280001_appearance_only_save.sql',
  'sevices/7.cv-builder-service/migrations/202610280002_approve_saved_snapshot.sql',
  'sevices/7.cv-builder-service/migrations/202610280003_claim_export_snapshot.sql',
  'sevices/7.cv-builder-service/migrations/202610280004_export_snapshot_lifecycle.sql',
  'sevices/7.cv-builder-service/migrations/202610290001_job_status.sql',
  'sevices/7.cv-builder-service/migrations/202610290002_profile_on_create.sql'
)
$parts = foreach ($path in $paths) {
  '-- Source: ' + $path
  Get-Content -LiteralPath (Join-Path $repoDir $path) -Raw -Encoding UTF8
}
$target = Join-Path $outputDir 'cv-builder-reviewed.sql'
[System.IO.File]::WriteAllText($target, ($parts -join "`n"), [System.Text.UTF8Encoding]::new($false))
Write-Host "Prepared $target; review and apply only after Advisor001/002 and Parser history are present."
