param(
    [ValidateSet("auto", "docker", "local")]
    [string]$Mode = "auto",
    [switch]$Detached,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$FrontendUrl = "http://localhost:5173"
$AdminUrl = "http://localhost:8080/admin/"

function Test-Command {
    param([Parameter(Mandatory = $true)][string]$Name)

    $null -ne (Get-Command $Name -ErrorAction SilentlyContinue)
}

function Write-Section {
    param([Parameter(Mandatory = $true)][string]$Message)

    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Import-DotEnv {
    param([Parameter(Mandatory = $true)][string]$Path)

    if (-not (Test-Path $Path)) {
        return
    }

    foreach ($line in Get-Content $Path) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith("#") -or -not $trimmed.Contains("=")) {
            continue
        }

        $parts = $trimmed.Split("=", 2)
        $name = $parts[0].Trim()
        $value = $parts[1].Trim()
        if (($value.StartsWith('"') -and $value.EndsWith('"')) -or ($value.StartsWith("'") -and $value.EndsWith("'"))) {
            $value = $value.Substring(1, $value.Length - 2)
        }

        [Environment]::SetEnvironmentVariable($name, $value, "Process")
    }
}

function Set-DotEnvValue {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string]$Value
    )

    $lines = if (Test-Path $Path) { @(Get-Content $Path) } else { @() }
    $updated = $false
    $nextLines = foreach ($line in $lines) {
        if ($line -match "^\s*$([Regex]::Escape($Name))\s*=") {
            "$Name=$Value"
            $updated = $true
        } else {
            $line
        }
    }
    if (-not $updated) {
        $nextLines += "$Name=$Value"
    }
    Set-Content -Path $Path -Value $nextLines -Encoding utf8
    [Environment]::SetEnvironmentVariable($Name, $Value, "Process")
}

function New-LocalPassword {
    $bytes = New-Object byte[] 24
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    [Convert]::ToBase64String($bytes).TrimEnd("=") + "!"
}

function Start-BrowserWaitJob {
    param([Parameter(Mandatory = $true)][string]$Url)

    Start-Job -ScriptBlock {
        param([string]$TargetUrl)

        for ($attempt = 0; $attempt -lt 90; $attempt++) {
            try {
                Invoke-WebRequest -UseBasicParsing -Uri $TargetUrl -TimeoutSec 2 | Out-Null
                Start-Process $TargetUrl
                return
            } catch {
                Start-Sleep -Seconds 2
            }
        }
    } -ArgumentList $Url
}

Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;

public static class NativeJob
{
    public const int JobObjectExtendedLimitInformation = 9;
    public const uint JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000;

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    public static extern IntPtr CreateJobObject(IntPtr lpJobAttributes, string lpName);

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool SetInformationJobObject(IntPtr hJob, int infoType, IntPtr lpJobObjectInfo, uint cbJobObjectInfoLength);

    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool AssignProcessToJobObject(IntPtr hJob, IntPtr hProcess);

    [StructLayout(LayoutKind.Sequential)]
    public struct IO_COUNTERS
    {
        public ulong ReadOperationCount;
        public ulong WriteOperationCount;
        public ulong OtherOperationCount;
        public ulong ReadTransferCount;
        public ulong WriteTransferCount;
        public ulong OtherTransferCount;
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct JOBOBJECT_BASIC_LIMIT_INFORMATION
    {
        public long PerProcessUserTimeLimit;
        public long PerJobUserTimeLimit;
        public uint LimitFlags;
        public UIntPtr MinimumWorkingSetSize;
        public UIntPtr MaximumWorkingSetSize;
        public uint ActiveProcessLimit;
        public UIntPtr Affinity;
        public uint PriorityClass;
        public uint SchedulingClass;
    }

    [StructLayout(LayoutKind.Sequential)]
    public struct JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    {
        public JOBOBJECT_BASIC_LIMIT_INFORMATION BasicLimitInformation;
        public IO_COUNTERS IoInfo;
        public UIntPtr ProcessMemoryLimit;
        public UIntPtr JobMemoryLimit;
        public UIntPtr PeakProcessMemoryUsed;
        public UIntPtr PeakJobMemoryUsed;
    }
}
"@

function New-DevProcessJob {
    $jobHandle = [NativeJob]::CreateJobObject([IntPtr]::Zero, $null)
    if ($jobHandle -eq [IntPtr]::Zero) {
        Write-Host "Could not create a Windows job object. Abrupt terminal closes may leave child servers running." -ForegroundColor Yellow
        return [IntPtr]::Zero
    }

    $info = New-Object NativeJob+JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    $info.BasicLimitInformation.LimitFlags = [NativeJob]::JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    $length = [Runtime.InteropServices.Marshal]::SizeOf($info)
    $pointer = [Runtime.InteropServices.Marshal]::AllocHGlobal($length)
    try {
        [Runtime.InteropServices.Marshal]::StructureToPtr($info, $pointer, $false)
        if (-not [NativeJob]::SetInformationJobObject($jobHandle, [NativeJob]::JobObjectExtendedLimitInformation, $pointer, $length)) {
            Write-Host "Could not enable kill-on-close for the Windows job object. Abrupt terminal closes may leave child servers running." -ForegroundColor Yellow
            return [IntPtr]::Zero
        }
    } finally {
        [Runtime.InteropServices.Marshal]::FreeHGlobal($pointer)
    }

    $jobHandle
}

$script:devProcessJob = New-DevProcessJob

function Add-ProcessToDevJob {
    param([Parameter(Mandatory = $true)][System.Diagnostics.Process]$Process)

    if ($script:devProcessJob -eq [IntPtr]::Zero) {
        return
    }

    if (-not [NativeJob]::AssignProcessToJobObject($script:devProcessJob, $Process.Handle)) {
        Write-Host "Could not attach pid $($Process.Id) to the cleanup job. It will still be stopped during normal shutdown." -ForegroundColor Yellow
    }
}

function Get-BusyPortInfo {
    param([Parameter(Mandatory = $true)][int[]]$Ports)

    if (Test-Command "Get-NetTCPConnection") {
        Get-NetTCPConnection -LocalPort $Ports -State Listen -ErrorAction SilentlyContinue |
            Select-Object -Property LocalPort, OwningProcess -Unique |
            Sort-Object LocalPort
        return
    }

    $portPattern = ($Ports | ForEach-Object { [Regex]::Escape([string]$_) }) -join "|"
    & netstat.exe -ano -p tcp |
        Select-String -Pattern "^\s*TCP\s+\S+:(?<port>$portPattern)\s+\S+\s+LISTENING\s+(?<pid>\d+)\s*$" |
        ForEach-Object {
            [PSCustomObject]@{
                LocalPort = [int]$_.Matches[0].Groups["port"].Value
                OwningProcess = [int]$_.Matches[0].Groups["pid"].Value
            }
        } |
        Select-Object -Property LocalPort, OwningProcess -Unique |
        Sort-Object LocalPort
}

function Write-BusyPortInfo {
    param([Parameter(Mandatory = $true)]$BusyPorts)

    foreach ($port in $BusyPorts) {
        $process = Get-Process -Id $port.OwningProcess -ErrorAction SilentlyContinue
        $processName = if ($process) { $process.ProcessName } else { "unknown" }
        Write-Host "  port $($port.LocalPort): pid $($port.OwningProcess) ($processName)" -ForegroundColor Yellow
    }
}

function Assert-PortsAvailable {
    param([Parameter(Mandatory = $true)][int[]]$Ports)

    $busyPorts = @(Get-BusyPortInfo -Ports $Ports)
    if ($busyPorts) {
        Write-Host "Previous PathFinder dev servers may still be running. Cleaning them up before start..." -ForegroundColor Yellow
        Stop-ExistingPathFinderLocalStack

        $deadline = (Get-Date).AddSeconds(15)
        do {
            Start-Sleep -Seconds 1
            $busyPorts = @(Get-BusyPortInfo -Ports $Ports)
        } while ($busyPorts -and (Get-Date) -lt $deadline)
    }

    if (-not $busyPorts) {
        return
    }

    Write-Host "Dev startup needs these ports to be free:" -ForegroundColor Yellow
    Write-BusyPortInfo -BusyPorts $busyPorts
    throw "The ports above are still busy. If they are not PathFinder servers, close that app and run start-servers.cmd again."
}

function Stop-ExistingPathFinderLocalStack {
    $stopScript = Join-Path $PSScriptRoot "stop-dev.ps1"
    if (-not (Test-Path $stopScript)) {
        return
    }

    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $stopScript -SkipDocker -Quiet
}

function Start-LoggedProcess {
    param(
        [Parameter(Mandatory = $true)][string]$Title,
        [Parameter(Mandatory = $true)][string]$WorkingDirectory,
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string]$Arguments
    )

    $processInfo = New-Object System.Diagnostics.ProcessStartInfo
    $processInfo.FileName = $FilePath
    $processInfo.Arguments = $Arguments
    $processInfo.WorkingDirectory = $WorkingDirectory
    $processInfo.UseShellExecute = $false
    $processInfo.RedirectStandardOutput = $true
    $processInfo.RedirectStandardError = $true
    $processInfo.CreateNoWindow = $true

    $process = New-Object System.Diagnostics.Process
    $process.StartInfo = $processInfo
    $process.EnableRaisingEvents = $true

    $label = $Title
    $process.add_OutputDataReceived({
        param($sender, $eventArgs)
        if ($eventArgs.Data) {
            Write-Host "[$label] $($eventArgs.Data)"
        }
    })
    $process.add_ErrorDataReceived({
        param($sender, $eventArgs)
        if ($eventArgs.Data) {
            Write-Host "[$label] $($eventArgs.Data)" -ForegroundColor DarkYellow
        }
    })

    if (-not $process.Start()) {
        throw "Failed to start $Title."
    }
    Add-ProcessToDevJob $process
    $process.BeginOutputReadLine()
    $process.BeginErrorReadLine()
    Write-Host "Started $Title (pid $($process.Id))"
    $process
}

function Stop-DevProcesses {
    param([System.Diagnostics.Process[]]$Processes)

    foreach ($process in $Processes) {
        if (-not $process -or $process.HasExited) {
            continue
        }

        Write-Host "Stopping pid $($process.Id)..." -ForegroundColor Yellow
        try {
            & taskkill.exe /PID $process.Id /T /F | Out-Null
        } catch {
            try {
                $process.Kill()
            } catch {
                Write-Host "Could not stop pid $($process.Id): $($_.Exception.Message)" -ForegroundColor Yellow
            }
        }
    }
}

function Test-DockerReady {
    if (-not (Test-Command "docker")) {
        return $false
    }

    & docker compose version *> $null
    if ($LASTEXITCODE -ne 0) {
        return $false
    }

    & docker info *> $null
    $LASTEXITCODE -eq 0
}

function Assert-NodeVersion {
    if (-not (Test-Command "node")) {
        throw "Node.js is not available in PATH. Install Node.js 20.19+ or 22.12+ first."
    }

    $nodeVersion = (& node -p "process.versions.node").Trim()
    if ($LASTEXITCODE -ne 0 -or -not $nodeVersion) {
        throw "Could not determine the Node.js version."
    }

    $parts = @($nodeVersion.Split(".") | ForEach-Object { [int]$_ })
    $major = $parts[0]
    $minor = $parts[1]
    $supported = ($major -gt 22) -or ($major -eq 22 -and $minor -ge 12) -or ($major -eq 20 -and $minor -ge 19)
    if (-not $supported) {
        throw "Node.js $nodeVersion is not supported by this frontend. Install Node.js 20.19+ or 22.12+ first."
    }
}

Set-Location $RepoRoot

Write-Section "PathFinder AI server startup"

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Set GMS_KEY when AI generation should call GMS." -ForegroundColor Yellow
}

Import-DotEnv ".env"

if (-not $env:DJANGO_SUPERUSER_PASSWORD) {
    Set-DotEnvValue -Path ".env" -Name "DJANGO_SUPERUSER_PASSWORD" -Value (New-LocalPassword)
    Write-Host "Generated DJANGO_SUPERUSER_PASSWORD in .env. The password is not printed to the console." -ForegroundColor Yellow
}

$dockerAvailable = Test-DockerReady

if ($Mode -eq "auto") {
    $Mode = if ($dockerAvailable) { "docker" } else { "local" }
}

if ($Mode -eq "docker" -and -not $dockerAvailable) {
    throw "Docker is not installed, Docker Compose is not available, or the Docker engine is not running. Run scripts\start-dev.ps1 -Mode local, or start Docker Desktop."
}

Write-Host "Frontend: $FrontendUrl"
Write-Host "Django admin: $AdminUrl"
$AdminUsername = if ($env:DJANGO_SUPERUSER_USERNAME) { $env:DJANGO_SUPERUSER_USERNAME } else { "admin" }
Write-Host "Admin username: $AdminUsername"
Write-Host "Admin password: configured in .env"
Write-Host "Mode: $Mode"
Write-Host "Stop: press Ctrl+C in this window"

if ($Mode -eq "docker") {
    Assert-PortsAvailable -Ports @(5173, 8080)

    if (-not $NoBrowser) {
        Start-BrowserWaitJob $FrontendUrl | Out-Null
    }

    $composeArgs = @("compose", "up", "--build")
    if ($Detached) {
        $composeArgs += "-d"
    }

    Write-Section "Running docker $($composeArgs -join ' ')"
    & docker @composeArgs
    exit $LASTEXITCODE
}

Assert-PortsAvailable -Ports @(5173, 8080, 8001)

if (-not (Test-Command "python")) {
    throw "Python is not available in PATH. Install Python or run this from an environment where python works."
}

$npmCommand = if (Test-Command "npm.cmd") {
    "npm.cmd"
} elseif (Test-Command "npm") {
    "npm"
} else {
    throw "npm is not available in PATH. Install Node.js first."
}
Assert-NodeVersion

$sqlitePath = (Join-Path $RepoRoot "backend\django_api\db.sqlite3").Replace("\", "/")
$env:DATABASE_URL = "sqlite:///$sqlitePath"
$env:CACHE_URL = ""
$env:FASTAPI_BASE_URL = "http://localhost:8001"
$env:VITE_API_BASE_URL = $FrontendUrl.Replace("5173", "8080")
$env:ENABLE_DJANGO_ADMIN = "true"
if (-not $env:AI_SERVICE_TOKEN) {
    $env:AI_SERVICE_TOKEN = "dev-ai-service-token"
}

$frontendFilePath = $npmCommand
$frontendArguments = "run dev -- --host 127.0.0.1"
if ($npmCommand -like "*.cmd" -or $npmCommand -like "*.bat") {
    $frontendFilePath = "cmd.exe"
    $frontendArguments = "/c `"$npmCommand`" $frontendArguments"
}

Write-Section "Starting local dev servers"

Write-Section "Preparing Django database"
Push-Location (Join-Path $RepoRoot "backend\django_api")
try {
    python manage.py migrate
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
    python manage.py bootstrap_admin_user
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
} finally {
    Pop-Location
}

$devProcesses = @()
$browserJob = $null
$script:stopRequested = $false
$exitCode = 0

$cancelHandler = [ConsoleCancelEventHandler]{
    param($sender, $eventArgs)
    $eventArgs.Cancel = $true
    $script:stopRequested = $true
    Write-Host ""
    Write-Host "Stop requested. Shutting down all local dev servers..." -ForegroundColor Yellow
}

[System.Console]::add_CancelKeyPress($cancelHandler)

try {
    $devProcesses += Start-LoggedProcess `
        -Title "FastAPI :8001" `
        -WorkingDirectory (Join-Path $RepoRoot "backend\ai_service") `
        -FilePath "python" `
        -Arguments "-m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload"

    $devProcesses += Start-LoggedProcess `
        -Title "Django :8080" `
        -WorkingDirectory (Join-Path $RepoRoot "backend\django_api") `
        -FilePath "python" `
        -Arguments "manage.py runserver 127.0.0.1:8080"

    $devProcesses += Start-LoggedProcess `
        -Title "Vue :5173" `
        -WorkingDirectory (Join-Path $RepoRoot "frontend") `
        -FilePath $frontendFilePath `
        -Arguments $frontendArguments

    if (-not $NoBrowser) {
        $browserJob = Start-BrowserWaitJob $FrontendUrl
    }

    Write-Host ""
    Write-Host "All local dev servers are running in this terminal. Press Ctrl+C to stop them all." -ForegroundColor Green

    while (-not $script:stopRequested) {
        $exitedProcess = $devProcesses | Where-Object { $_.HasExited } | Select-Object -First 1
        if ($exitedProcess) {
            $exitCode = $exitedProcess.ExitCode
            Write-Host ""
            Write-Host "A dev server exited with code $exitCode. Shutting down the rest..." -ForegroundColor Yellow
            break
        }
        Start-Sleep -Seconds 1
    }
} finally {
    Stop-DevProcesses -Processes $devProcesses
    if ($browserJob) {
        Stop-Job $browserJob -ErrorAction SilentlyContinue
        Remove-Job $browserJob -Force -ErrorAction SilentlyContinue
    }
    [System.Console]::remove_CancelKeyPress($cancelHandler)
}

exit $exitCode
