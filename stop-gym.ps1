$ErrorActionPreference = 'SilentlyContinue'

function Stop-Tree([int]$ProcessId) {
    if (-not $ProcessId) { return }
    & taskkill.exe /PID $ProcessId /T /F 2>$null | Out-Null
}

$pids = @(Get-NetTCPConnection -LocalPort 8000,3000 -State Listen |
    Select-Object -ExpandProperty OwningProcess -Unique)

foreach ($p in $pids) {
    Write-Host ("  PID {0} -> server to'xtatilmoqda" -f $p)
    Stop-Tree $p
}

# Close console windows opened by the launcher .bat files.
$batchPids = @(Get-CimInstance Win32_Process |
    Where-Object {
        $_.Name -eq 'cmd.exe' -and
        $_.CommandLine -match 'start-(backend|frontend|frontend-fast)\.bat'
    } |
    Select-Object -ExpandProperty ProcessId -Unique)

foreach ($p in $batchPids) {
    if ($pids -notcontains $p) { Stop-Tree $p }
}

if (-not $pids -and -not $batchPids) {
    Write-Host '  Serverlar allaqachon ishlamayapti.'
}

Start-Sleep -Milliseconds 800
$left = @(Get-NetTCPConnection -LocalPort 8000,3000 -State Listen)
if ($left.Count -eq 0) {
    Write-Host "  Portlar bo'sh."
} else {
    Write-Host "  OGOHLANTIRISH: ba'zi portlar hali band:"
    $left | ForEach-Object { Write-Host ("  port {0} PID {1}" -f $_.LocalPort, $_.OwningProcess) }
}
