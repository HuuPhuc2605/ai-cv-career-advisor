[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)]
  [string]$Registry,
  [Parameter(Mandatory = $true)]
  [string]$Tag
)

$ErrorActionPreference = 'Stop'
$repoDir = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location -LiteralPath $repoDir

$images = @(
  @{ Name = 'cvision-frontend'; Dockerfile = 'frontend/Dockerfile' },
  @{ Name = 'cvision-gateway'; Dockerfile = 'services/1.api-gateway/Dockerfile' },
  @{ Name = 'cvision-workflow'; Dockerfile = 'services/2.workflow-orchestrator/Dockerfile' },
  @{ Name = 'cvision-user-service'; Dockerfile = 'services/3.user-service/Dockerfile' },
  @{ Name = 'cvision-parser'; Dockerfile = 'services/4.document_parser-service/Dockerfile' },
  @{ Name = 'cvision-matcher'; Dockerfile = 'services/5.matching_gap-analysis/Dockerfile' },
  @{ Name = 'cvision-advisor'; Dockerfile = 'services/6.advisor_chatbot-service/Dockerfile' },
  @{ Name = 'cvision-cv-builder'; Dockerfile = 'services/7.cv-builder-service/Dockerfile' }
)

if (-not (Test-Path -LiteralPath '.local/models/multilingual-e5-small/config.json')) {
  throw 'Matcher model is missing: prepare .local/models/multilingual-e5-small before building.'
}
if (-not (Test-Path -LiteralPath '.local/wheels')) {
  New-Item -ItemType Directory -Force -Path '.local/wheels' | Out-Null
}

foreach ($image in $images) {
  $fullName = "$Registry/$($image.Name):$Tag"
  Write-Host "Building $fullName"
  docker build --pull --platform linux/amd64 -f $image.Dockerfile -t $fullName .
  if ($LASTEXITCODE -ne 0) { throw "Build failed: $($image.Name)" }
  docker push $fullName
  if ($LASTEXITCODE -ne 0) { throw "Push failed: $($image.Name)" }
}

Write-Host "Pushed $($images.Count) images with tag $Tag."
