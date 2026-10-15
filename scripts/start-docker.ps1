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
$upArgs = @('up', '-d', '--wait', '--wait-timeout', '240')
if (-not $NoBuild) { $upArgs += '--build' }
& $dockerPath @composeArgs @upArgs
if ($LASTEXITCODE -ne 0) {
  & $dockerPath @composeArgs ps --all
  & $dockerPath @composeArgs logs --tail 30 parser
  throw 'Stack startup failed. Parser diagnostics shown above; inspect docker compose logs for the failing service.'
}
$webPort = if ($env:CVISION_WEB_PORT) { $env:CVISION_WEB_PORT } else { '8080' }
Write-Host "CVision AI: http://127.0.0.1:$webPort"
