param(
    [switch]$StatusOnly,
    [switch]$SkipDocker,
    [switch]$Quiet
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$StackPorts = @(5173, 8080, 8001)

function Test-CommandExists {
    param([Parameter(Mandatory = $true)][string]$Name)
    $null -ne (Get-Command $Name -ErrorAction SilentlyContinue)
}

function Get-ListeningPortInfo {
    param([Parameter(Mandatory = $true)][int[]]$Ports)

    Get-NetTCPConnection -LocalPort $Ports -State Listen -ErrorAction SilentlyContinue |
        Sort-Object LocalPort, OwningProcess |
        Select-Object LocalPort, OwningProcess
}

function Get-CimProcessById {
    param([Parameter(Mandatory = $true)][int]$ProcessId)

    Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction SilentlyContinue
}

function Test-IsPathFinderPortProcess {
    param(
        [Parameter(Mandatory = $true)]$Process,
        [Parameter(Mandatory = $true)][int]$Port
    )

    $commandLine = [string]$Process.CommandLine

    switch ($Port) {
        5173 {
            return ($commandLine -match "vite" -and $commandLine -match "5173")
        }
        8080 {
            return ($commandLine -match "manage\.py" -and $commandLine -match "runserver" -and $commandLine -match "8080")
        }
        8001 {
            return ($commandLine -match "uvicorn" -and $commandLine -match "app\.main:app" -and $commandLine -match "8001")
        }
        default {
            return $false
        }
    }
}

function Test-IsPathFinderHelperProcess {
    param([Parameter(Mandatory = $true)]$Process)

    $commandLine = [string]$Process.CommandLine
    return (
        ($commandLine -match "manage\.py" -and $commandLine -match "runserver" -and $commandLine -match "8080") -or
        ($commandLine -match "vite" -and $commandLine -match "5173") -or
        ($commandLine -match "uvicorn" -and $commandLine -match "app\.main:app" -and $commandLine -match "8001")
    )
}

function Get-DescendantProcessIds {
    param([Parameter(Mandatory = $true)][int[]]$RootProcessIds)

    $allProcesses = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)
    $seen = @{}
    $queue = New-Object System.Collections.Queue

    foreach ($id in $RootProcessIds) {
        if (-not $seen.ContainsKey($id)) {
            $seen[$id] = $true
            $queue.Enqueue($id)
        }
    }

    while ($queue.Count -gt 0) {
        $parentId = [int]$queue.Dequeue()
        foreach ($child in $allProcesses | Where-Object { $_.ParentProcessId -eq $parentId }) {
            $childId = [int]$child.ProcessId
            if (-not $seen.ContainsKey($childId)) {
                $seen[$childId] = $true
                $queue.Enqueue($childId)
            }
        }
    }

    $seen.Keys | ForEach-Object { [int]$_ }
}

function Get-PathFinderProcessTargets {
    $targetIds = New-Object System.Collections.Generic.HashSet[int]

    foreach ($portInfo in @(Get-ListeningPortInfo -Ports $StackPorts)) {
        $process = Get-CimProcessById -ProcessId ([int]$portInfo.OwningProcess)
        if ($process -and (Test-IsPathFinderPortProcess -Process $process -Port ([int]$portInfo.LocalPort))) {
            $null = $targetIds.Add([int]$process.ProcessId)
        }
    }

    foreach ($process in @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { Test-IsPathFinderHelperProcess -Process $_ })) {
        $null = $targetIds.Add([int]$process.ProcessId)
    }

    if ($targetIds.Count -eq 0) {
        return @()
    }

    Get-DescendantProcessIds -RootProcessIds ([int[]]$targetIds)
}

function Write-LocalStatus {
    $portInfo = @(Get-ListeningPortInfo -Ports $StackPorts)
    foreach ($port in $StackPorts) {
        $matches = @($portInfo | Where-Object { $_.LocalPort -eq $port })
        if (-not $matches) {
            Write-Host "port ${port}: stopped"
            continue
        }

        foreach ($match in $matches) {
            $process = Get-Process -Id $match.OwningProcess -ErrorAction SilentlyContinue
            $name = if ($process) { $process.ProcessName } else { "unknown" }
            Write-Host "port ${port}: running pid $($match.OwningProcess) ($name)"
        }
    }
}

function Invoke-DockerComposeDown {
    if ($SkipDocker -or -not (Test-CommandExists "docker")) {
        return
    }

    Push-Location $RepoRoot
    try {
        & docker compose down --remove-orphans
    } catch {
        Write-Host "Docker stack was not stopped: $($_.Exception.Message)" -ForegroundColor Yellow
    } finally {
        Pop-Location
    }
}

if (-not $Quiet) {
    Write-Host "PathFinder AI server status"
    Write-LocalStatus
}

if ($StatusOnly) {
    exit 0
}

$targets = @(Get-PathFinderProcessTargets | Sort-Object -Unique)
if ($targets.Count -eq 0) {
    if (-not $Quiet) {
        Write-Host "No local PathFinder dev server processes were found."
    }
} else {
    if (-not $Quiet) {
        Write-Host "Stopping local PathFinder dev server processes: $($targets -join ', ')"
    }
    foreach ($processId in $targets) {
        $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
        if (-not $process) {
            continue
        }

        & cmd.exe /c "taskkill.exe /PID $processId /T /F >NUL 2>NUL"
    }
}

Invoke-DockerComposeDown

Start-Sleep -Seconds 1
if (-not $Quiet) {
    Write-Host ""
    Write-Host "PathFinder AI server status after stop"
    Write-LocalStatus
}
