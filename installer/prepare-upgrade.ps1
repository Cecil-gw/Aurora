param([Parameter(Mandatory=$true)][string]$InstallRoot)
$ErrorActionPreference = 'Stop'
try {
    $rootPath = [IO.Path]::GetFullPath($InstallRoot).TrimEnd('\')
    if (-not [IO.Directory]::Exists($rootPath)) { exit 0 }
    $prefix = $rootPath + '\'
    $names = @('Aurora.exe','SmartCast.exe','scrcpy.exe','adb.exe')
    function Get-AuroraProcesses {
        @(Get-CimInstance Win32_Process -Filter "Name='Aurora.exe' OR Name='SmartCast.exe' OR Name='scrcpy.exe' OR Name='adb.exe'" |
            Where-Object {
                $_.ExecutablePath -and
                $names -contains $_.Name -and
                [IO.Path]::GetFullPath($_.ExecutablePath).StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)
            })
    }
    # Give the UI time to save settings and disconnect before stopping tools.
    foreach ($item in (Get-AuroraProcesses | Where-Object {$_.Name -in @('Aurora.exe','SmartCast.exe')})) {
        $process = Get-Process -Id $item.ProcessId -ErrorAction SilentlyContinue
        if ($process) { [void]$process.CloseMainWindow() }
    }
    $deadline = [DateTime]::UtcNow.AddSeconds(5)
    while ((Get-AuroraProcesses | Where-Object {$_.Name -in @('Aurora.exe','SmartCast.exe')}) -and [DateTime]::UtcNow -lt $deadline) {
        Start-Sleep -Milliseconds 200
    }
    foreach ($item in (Get-AuroraProcesses)) {
        # Re-read PID and path to avoid terminating a reused PID from another app.
        $current = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $item.ProcessId)
        if ($current -and $current.ExecutablePath -eq $item.ExecutablePath) {
            Stop-Process -Id $item.ProcessId -Force -ErrorAction SilentlyContinue
        }
    }
    $deadline = [DateTime]::UtcNow.AddSeconds(5)
    do {
        $busy = @(Get-AuroraProcesses)
        if ($busy.Count -eq 0) { break }
        Start-Sleep -Milliseconds 200
    } while ([DateTime]::UtcNow -lt $deadline)
    if ($busy.Count -ne 0) { throw 'Aurora processes are still running.' }
    # Check files before the installer changes anything. Do not skip locked DLLs.
    $files = @(Get-ChildItem -LiteralPath $rootPath -Recurse -File -ErrorAction Stop |
        Where-Object {$_.Extension -in @('.dll','.pyd','.exe') -and $_.Name -notlike 'unins*'})
    foreach ($file in $files) {
        $handle = $null
        try {
            $handle = [IO.File]::Open($file.FullName,[IO.FileMode]::Open,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
        } finally {
            if ($handle) { $handle.Dispose() }
        }
    }
    exit 0
} catch {
    Write-Output ('Upgrade preparation failed: ' + $_.Exception.Message)
    exit 1
}
