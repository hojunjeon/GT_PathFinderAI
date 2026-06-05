param(
  [switch]$SkipBackend,
  [switch]$SkipFrontend,
  [switch]$SkipStartup
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

function Invoke-SmokeStep {
  param(
    [string]$Name,
    [string]$WorkingDirectory,
    [string]$Command,
    [string[]]$Arguments
  )

  Write-Host "[smoke] $Name"
  Push-Location $WorkingDirectory
  try {
    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) {
      throw "$Name failed with exit code $LASTEXITCODE"
    }
  }
  finally {
    Pop-Location
  }
}

function Assert-NoSourceMatch {
  param(
    [string]$Name,
    [string]$RelativePath,
    [string]$Pattern
  )

  $fullPath = Join-Path $Root $RelativePath
  $matches = Get-ChildItem -Path $fullPath -Recurse -File |
    Where-Object { $_.Name -notmatch "\.test\." -and $_.FullName -notmatch "\\tests\\" } |
    Select-String -Pattern $Pattern

  if ($matches) {
    Write-Host "[smoke] $Name failed"
    $matches | ForEach-Object {
      Write-Host ("{0}:{1}: {2}" -f $_.Path, $_.LineNumber, $_.Line.Trim())
    }
    throw "$Name found forbidden source matches"
  }
}

if (-not $SkipStartup) {
  Invoke-SmokeStep "Local startup" $Root "powershell.exe" @(
    "-NoProfile",
    "-ExecutionPolicy",
    "Bypass",
    "-File",
    (Join-Path $Root "scripts\smoke-startup.ps1")
  )
}

if (-not $SkipBackend) {
  Invoke-SmokeStep "Django system check" (Join-Path $Root "backend\django_api") "python" @("manage.py", "check")
  Invoke-SmokeStep "Django tests" (Join-Path $Root "backend\django_api") "python" @("-m", "pytest", "-q")
  Invoke-SmokeStep "FastAPI tests" (Join-Path $Root "backend\ai_service") "python" @("-m", "pytest", "-q")
}

if (-not $SkipFrontend) {
  Invoke-SmokeStep "Frontend tests" (Join-Path $Root "frontend") "npm.cmd" @("test", "--", "--reporter=dot")
  Invoke-SmokeStep "Frontend production build" (Join-Path $Root "frontend") "npm.cmd" @("run", "build")
  Invoke-SmokeStep "Frontend dependency audit" (Join-Path $Root "frontend") "npm.cmd" @("audit", "--audit-level=moderate")
}

Assert-NoSourceMatch "No frontend session key" "frontend\src" "session_key"
Assert-NoSourceMatch "No fake AI fallback source" "backend" "rule_based|template_fallback|mock_result|fake_result"

Write-Host "[smoke] OK"
