$ErrorActionPreference = 'Stop'
$repoDirectory = Split-Path -Parent $PSScriptRoot
Push-Location -LiteralPath $repoDirectory
try {
  # Read-only probe with a nonexistent owner; never inspect a user's CV/history.
  $probe = @'
from app.core.supabase import get_supabase
c=get_supabase()
h=c.request('POST','rpc/parser_history',{'p_user_id':'','p_args':{'operation':'health'}})
assert h.get('contractVersion')==1
for name in ['parser_history','matcher_history']:
 r=c.request('POST','rpc/'+name,{'p_user_id':'synthetic_history_probe_nonexistent','p_args':{}})
 assert r.get('items')==[]
print('History schema ready')
'@
  & docker exec cvision-parser-1 python -c $probe
  if ($LASTEXITCODE -ne 0) { throw 'Apply Parser007 then Matcher004 from the current workspace before deployment. No containers changed.' }
  & docker image inspect cvision-matcher:pre-history-20261015 --format '{{.Id}}' 2>$null | Out-Null
  if ($LASTEXITCODE -ne 0) {
    & docker tag cvision-matcher:local cvision-matcher:pre-history-20261015
    if ($LASTEXITCODE -ne 0) { throw 'Cannot preserve deployed Matcher base image.' }
  }
  & docker compose build parser parser-worker gateway frontend
  if ($LASTEXITCODE -ne 0) { throw 'History image build failed; running containers unchanged.' }
  & docker build -f services/5.matching_gap-analysis/Dockerfile.history -t cvision-matcher:history .
  if ($LASTEXITCODE -ne 0) { throw 'Matcher history overlay build failed.' }
  & docker tag cvision-matcher:history cvision-matcher:local
  if ($LASTEXITCODE -ne 0) { throw 'Cannot tag Matcher history image.' }
  & docker compose up -d --no-build --no-deps parser parser-worker matcher gateway frontend
  if ($LASTEXITCODE -ne 0) { throw 'History deployment failed; inspect container health.' }
  & docker compose ps
} finally {
  Pop-Location
}
