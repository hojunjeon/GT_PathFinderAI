param(
  [int]$TimeoutSec = 90
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Ports = @(5173, 8080, 8001)

function Get-Listener {
  param([Parameter(Mandatory = $true)][int[]]$LocalPorts)

  if (Get-Command Get-NetTCPConnection -ErrorAction SilentlyContinue) {
    Get-NetTCPConnection -LocalPort $LocalPorts -State Listen -ErrorAction SilentlyContinue |
      Select-Object -Property LocalPort, OwningProcess -Unique
    return
  }

  $portPattern = ($LocalPorts | ForEach-Object { [Regex]::Escape([string]$_) }) -join "|"
  & netstat.exe -ano -p tcp |
    Select-String -Pattern "^\s*TCP\s+\S+:(?<port>$portPattern)\s+\S+\s+LISTENING\s+(?<pid>\d+)\s*$" |
    ForEach-Object {
      [PSCustomObject]@{
        LocalPort = [int]$_.Matches[0].Groups["port"].Value
        OwningProcess = [int]$_.Matches[0].Groups["pid"].Value
      }
    } |
    Select-Object -Property LocalPort, OwningProcess -Unique
}

function Assert-PortsFree {
  $listeners = @(Get-Listener -LocalPorts $Ports)
  if (-not $listeners) {
    return
  }

  $listeners | ForEach-Object {
    $process = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
    $name = if ($process) { $process.ProcessName } else { "unknown" }
    Write-Host ("[startup-smoke] port {0} is already used by pid {1} ({2})" -f $_.LocalPort, $_.OwningProcess, $name)
  }
  throw "Startup smoke requires ports 5173, 8080, and 8001 to be free."
}

function Stop-StartupProcesses {
  param([System.Diagnostics.Process]$Controller)

  if ($Controller -and -not $Controller.HasExited) {
    & taskkill.exe /PID $Controller.Id /T /F 2>$null | Out-Null
  }

  Start-Sleep -Seconds 1
  @(Get-Listener -LocalPorts $Ports) | ForEach-Object {
    & taskkill.exe /PID $_.OwningProcess /T /F 2>$null | Out-Null
  }
}

function Assert-PortsStopped {
  $listeners = @(Get-Listener -LocalPorts $Ports)
  if (-not $listeners) {
    return
  }

  $listeners | ForEach-Object {
    $process = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue
    $name = if ($process) { $process.ProcessName } else { "unknown" }
    Write-Host ("[startup-smoke] port {0} survived cleanup as pid {1} ({2})" -f $_.LocalPort, $_.OwningProcess, $name)
  }
  throw "Startup smoke cleanup left one or more dev-server ports occupied."
}

function Wait-HttpOk {
  param(
    [Parameter(Mandatory = $true)][string]$Url,
    [Parameter(Mandatory = $true)][datetime]$Deadline
  )

  while ((Get-Date) -lt $Deadline) {
    try {
      $response = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 5
      if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) {
        Write-Host ("[startup-smoke] OK {0} {1}" -f $Url, $response.StatusCode)
        return
      }
    } catch {
      Start-Sleep -Seconds 2
    }
  }

  throw "Timed out waiting for $Url"
}

$contextDir = Join-Path $Root ".context"
New-Item -ItemType Directory -Force -Path $contextDir | Out-Null
$stdout = Join-Path $contextDir "smoke-startup.out.log"
$stderr = Join-Path $contextDir "smoke-startup.err.log"
Remove-Item -Path $stdout, $stderr -ErrorAction SilentlyContinue

Assert-PortsFree

$controller = $null
try {
  $controller = Start-Process -FilePath "powershell.exe" `
    -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $PSScriptRoot "start-dev.ps1"), "-Mode", "local", "-NoBrowser") `
    -WorkingDirectory $Root `
    -RedirectStandardOutput $stdout `
    -RedirectStandardError $stderr `
    -WindowStyle Hidden `
    -PassThru

  $deadline = (Get-Date).AddSeconds($TimeoutSec)
  Wait-HttpOk "http://127.0.0.1:8001/health" $deadline
  Wait-HttpOk "http://127.0.0.1:8080/admin/login/" $deadline
  Wait-HttpOk "http://127.0.0.1:5173/" $deadline

  Write-Host "[startup-smoke] OK"
} catch {
  if (Test-Path $stdout) {
    Get-Content $stdout -Tail 120
  }
  if (Test-Path $stderr) {
    Get-Content $stderr -Tail 120
  }
  throw
} finally {
  Stop-StartupProcesses $controller
  Assert-PortsStopped
}
