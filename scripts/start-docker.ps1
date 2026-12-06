param([switch]$NoBuild)
$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent $PSScriptRoot
$dockerCommand = Get-Command docker.exe -ErrorAction SilentlyContinue
if ($dockerCommand) { $dockerPath = $dockerCommand.Source } else {
  $candidates = @(
    (Join-Path $env:LOCALAPPDATA 'Programs/DockerDesktop/resources/bin/docker.exe'),
    'C:/Program Files/Docker/Docker/resources/bin/docker.exe'
  )
  $dockerPath = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
  if (-not $dockerPath) { throw 'Docker CLI not found. Install/start Docker Desktop.' }
}
$env:PATH = (Split-Path -Parent $dockerPath) + ';' + $env:PATH
& (Join-Path $PSScriptRoot 'prepare-docker-env.ps1')
$composeArgs = @('compose', '-f', (Join-Path $repoDir 'compose.yaml'))
& $dockerPath @composeArgs config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Compose configuration invalid.' }
$upArgs = @('up', '-d', '--no-build', '--wait', '--wait-timeout', '240')
if (-not $NoBuild) {
  # Matcher is part of the default stack. It is removed from the build command
  # only when an already-built image is available and the model artifact is absent.
  $buildServices = @('frontend', 'gateway', 'user-service', 'workflow', 'parser', 'matcher', 'advisor')
  $modelDir = Join-Path $repoDir '.local/models/multilingual-e5-small'
  if (Test-Path -LiteralPath (Join-Path $modelDir 'config.json')) {
    # The wheel cache is optional, but Docker COPY requires the directory to exist.
    New-Item -ItemType Directory -Force -Path (Join-Path $repoDir '.local/wheels') | Out-Null
    $buildServices += 'matcher'
  } else {
    $matcherImage = & $dockerPath image ls --quiet cvision-matcher:local
    if ($LASTEXITCODE -ne 0) { throw 'Unable to inspect Docker images. Check Docker Desktop.' }
    if (-not $matcherImage) {
      throw 'Matcher model and local image are missing. Run python services/5.matching_gap-analysis/scripts/prepare_model.py --output .local/models/multilingual-e5-small, then run this launcher again.'
    }
    $buildServices = @($buildServices | Where-Object { $_ -ne 'matcher' })
    Write-Warning 'Matcher model files are missing; using existing cvision-matcher:local image. Matcher source changes will require preparing the model before rebuilding.'
  }
  & $dockerPath @composeArgs build @buildServices
  if ($LASTEXITCODE -ne 0) { throw 'Image build failed. See the build error above; running containers were kept.' }
}
& $dockerPath @composeArgs @upArgs
if ($LASTEXITCODE -ne 0) {
  & $dockerPath @composeArgs ps --all
  & $dockerPath @composeArgs logs --tail 30 parser
  throw 'Stack startup failed. Parser diagnostics shown above; inspect docker compose logs for the failing service.'
}
$webPort = if ($env:CVISION_WEB_PORT) { $env:CVISION_WEB_PORT } else { '8080' }
Write-Host "CVision AI: http://127.0.0.1:$webPort"
