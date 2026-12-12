$ErrorActionPreference = 'Stop'
$backendRoot = $PSScriptRoot
$backendUrl = 'http://127.0.0.1:8000'
$normalizedRoot = [IO.Path]::GetFullPath($backendRoot).Replace('\', '/').TrimEnd('/').ToLowerInvariant()
$hasher = [Security.Cryptography.SHA256]::Create()
try {
    $projectHash = [BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($normalizedRoot))).Replace('-', '').ToLowerInvariant()
} finally { $hasher.Dispose() }

$serverInfo = $null
try {
    $serverInfo = Invoke-RestMethod "$backendUrl/__pcmaker/server-info" -TimeoutSec 2 -ErrorAction Stop
} catch { }
if ($serverInfo.app -eq 'PCMaker' -and $serverInfo.project -eq $projectHash -and $serverInfo.mode -eq 'backend') {
    Write-Host 'PCMaker backend da dang chay. Mo http://127.0.0.1:8000/docs trong trinh duyet.'
    return
}

$portBusy = $false
$portProbe = New-Object Net.Sockets.TcpClient
try {
    $connectedInTime = $portProbe.ConnectAsync('127.0.0.1', 8000).Wait(1000)
    $portBusy = $connectedInTime -and $portProbe.Connected
} catch { } finally { $portProbe.Dispose() }
if ($portBusy) {
    throw 'Cong 8000 dang duoc ung dung khac hoac backend PCMaker ban cu/thu muc khac su dung. Dong terminal chay backend do (Ctrl+C), roi chay lai. Script khong tu tat tien trinh dang chay.'
}

$pythonRuntime = Join-Path $backendRoot 'venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonRuntime)) {
    throw 'Chua tim thay Python cua backend trong venv\Scripts\python.exe. Kiem tra moi truong backend truoc khi chay.'
}
Push-Location $backendRoot
try {
    & $pythonRuntime -m uvicorn main:app --app-dir $backendRoot --host 127.0.0.1 --port 8000
    if ($LASTEXITCODE -ne 0) {
        throw "Khong khoi dong duoc backend (ma loi $LASTEXITCODE). Xem dong loi ngay phia tren de biet nguyen nhan."
    }
} finally { Pop-Location }
