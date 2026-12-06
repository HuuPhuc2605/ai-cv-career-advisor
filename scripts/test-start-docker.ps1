$ErrorActionPreference = 'Stop'
$launcher = Get-Content -Raw (Join-Path $PSScriptRoot 'start-docker.ps1')
$testRoot = Join-Path ([System.IO.Path]::GetTempPath()) ('cvision-launcher-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path (Join-Path $testRoot 'scripts') -Force | Out-Null
# Execute the real launcher with Docker and environment preparation replaced by fixtures.
$launcher = $launcher.Replace('$dockerCommand = Get-Command docker.exe -ErrorAction SilentlyContinue',
  '$dockerCommand = [pscustomobject]@{ Source = ''Invoke-TestDocker'' }')
Set-Content (Join-Path $testRoot 'scripts/start-docker.ps1') $launcher
Set-Content (Join-Path $testRoot 'scripts/prepare-docker-env.ps1') '# No secrets in this fixture.'
function Invoke-TestDocker {
  $global:cvisionTestCalls += ,@($args)
  $global:LASTEXITCODE = 0
  if ($args[0] -eq 'image' -and $global:cvisionTestHasImage) { 'fixture-image' }
  if ($args -contains 'build' -and $global:cvisionTestFailBuild) { $global:LASTEXITCODE = 1 }
}
function Assert-True($condition, $message) {
  if (-not $condition) { throw $message }
}
try {
  $global:cvisionTestHasImage = $true; $global:cvisionTestFailBuild = $false; $global:cvisionTestCalls = @()
  & (Join-Path $testRoot 'scripts/start-docker.ps1')
  $build = @($global:cvisionTestCalls | Where-Object { $_ -contains 'build' })
  Assert-True ($build.Count -eq 1 -and $build[0] -notcontains 'matcher') 'Missing model must reuse the existing Matcher image.'
  Assert-True (@($global:cvisionTestCalls | Where-Object { $_ -contains '--no-build' }).Count -eq 1) 'Compose up must not rebuild skipped services.'

  $global:cvisionTestHasImage = $false; $global:cvisionTestCalls = @(); $failure = ''
  try { & (Join-Path $testRoot 'scripts/start-docker.ps1') } catch { $failure = $_.Exception.Message }
  Assert-True ($failure -like '*--output .local/models/multilingual-e5-small*') 'Missing model/image must explain preparation.'
  Assert-True (@($global:cvisionTestCalls | Where-Object { $_ -contains 'up' }).Count -eq 0) 'Do not start after failed preflight.'

  New-Item -ItemType Directory -Force (Join-Path $testRoot '.local/models/multilingual-e5-small') | Out-Null
  Set-Content (Join-Path $testRoot '.local/models/multilingual-e5-small/config.json') '{}'
  $global:cvisionTestCalls = @()
  & (Join-Path $testRoot 'scripts/start-docker.ps1')
  Assert-True (@($global:cvisionTestCalls | Where-Object { $_ -contains 'build' -and $_ -contains 'matcher' }).Count -eq 1) 'Prepared model must build Matcher.'
  Assert-True (Test-Path (Join-Path $testRoot '.local/wheels')) 'Optional wheel directory must be created.'

  $global:cvisionTestFailBuild = $true; $global:cvisionTestCalls = @(); $failure = ''
  try { & (Join-Path $testRoot 'scripts/start-docker.ps1') } catch { $failure = $_.Exception.Message }
  Assert-True ($failure -like 'Image build failed*') 'Build failures must be reported.'
  Assert-True (@($global:cvisionTestCalls | Where-Object { $_ -contains 'up' }).Count -eq 0) 'Do not start after failed build.'

  $global:cvisionTestCalls = @()
  & (Join-Path $testRoot 'scripts/start-docker.ps1') -NoBuild
  Assert-True (@($global:cvisionTestCalls | Where-Object { $_ -contains 'build' }).Count -eq 0) 'NoBuild must skip all builds.'
  Write-Host 'PASS: 5 launcher regression scenarios.'
} finally {
  # Keep temporary fixtures for inspection; no project or Docker state is changed.
  Write-Host "Fixtures: $testRoot"
}
