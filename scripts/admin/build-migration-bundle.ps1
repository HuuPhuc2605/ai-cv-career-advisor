$ErrorActionPreference = 'Stop'
$adminRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$adminMigrations = @(
  'services/3.user-service/supabase/migrations/202610190002_admin.sql',
  'services/5.matching_gap-analysis/migrations/202610190005_admin.sql',
  'services/2.workflow-orchestrator/supabase/migrations/202610190008_admin.sql',
  'services/4.document_parser-service/migrations/202610190008_admin.sql',
  'services/6.advisor_chatbot-service/migrations/202610190003_admin.sql'
)
$adminOutput = Join-Path $adminRoot '.local/admin/admin-reviewed.sql'
New-Item -ItemType Directory -Force -Path (Split-Path $adminOutput) | Out-Null
$adminSql = $adminMigrations | ForEach-Object {
  "-- SOURCE: $_`n" + [IO.File]::ReadAllText((Join-Path $adminRoot $_))
}
[IO.File]::WriteAllText($adminOutput, ($adminSql -join "`n`n"), [Text.UTF8Encoding]::new($false))
Write-Output "Prepared SQL only; no database was changed: $adminOutput"
