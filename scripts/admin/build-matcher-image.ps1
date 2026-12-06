param([string]$BaseImage = 'cvision-matcher:local', [string]$Container = 'cvision-matcher-1')
$ErrorActionPreference = 'Stop'
$adminRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$adminHashCode = @'
import pathlib, hashlib
result = hashlib.sha256()
for root in (pathlib.Path('app'), pathlib.Path('/opt/model')):
    for path in sorted(root.rglob('*')):
        if not path.is_file() or '__pycache__' in path.parts:
            continue
        if root.name == 'app' and (path.suffix != '.py' or path.name in ('jd_main.py', 'admin_api.py')):
            continue
        result.update(str(path).encode())
        with path.open('rb') as file:
            result.update(hashlib.file_digest(file, 'sha256').digest())
print(result.hexdigest())
'@
$adminLiveHash = docker exec $Container python -c $adminHashCode
if ($LASTEXITCODE -ne 0) { throw 'Cannot verify deployed Matcher core/model' }
$adminBaseHash = docker run --rm --entrypoint python $BaseImage -c $adminHashCode
if ($LASTEXITCODE -ne 0 -or $adminLiveHash -notmatch '^[0-9a-f]{64}$' -or $adminLiveHash -ne $adminBaseHash) {
  throw 'Base image differs from deployed Matcher core/model. Choose a matching base image; do not roll out accuracy-v3.'
}
$adminBaseId = docker image inspect $BaseImage --format '{{.Id}}'
if ($LASTEXITCODE -ne 0) { throw 'Base image unavailable' }
docker image tag $adminBaseId cvision-matcher:admin-base
if ($LASTEXITCODE -ne 0) { throw 'Cannot tag verified local base' }
docker build -f (Join-Path $adminRoot 'services/5.matching_gap-analysis/Dockerfile.admin') --build-arg MATCHER_BASE=cvision-matcher:admin-base -t cvision-matcher:admin $adminRoot
if ($LASTEXITCODE -ne 0) { throw 'Admin Matcher build failed' }
$adminBuiltHash = docker run --rm --entrypoint python cvision-matcher:admin -c $adminHashCode
if ($LASTEXITCODE -ne 0 -or $adminBuiltHash -ne $adminLiveHash) { throw 'Built core/model differs from deployed Matcher' }
docker run --rm --entrypoint python cvision-matcher:admin -c "from app.jd_main import app; assert any(getattr(route,'path','')=='/admin/catalog' for route in app.routes); print('Admin routes import successfully')"
if ($LASTEXITCODE -ne 0) { throw 'Admin route import failed' }
Write-Output "Built cvision-matcher:admin; deployed core/model SHA256 preserved: $adminBuiltHash. No service was restarted."
