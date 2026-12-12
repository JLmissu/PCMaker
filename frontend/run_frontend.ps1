param([switch]$Build, [switch]$Preview)
$ErrorActionPreference = 'Stop'
$frontendRoot = $PSScriptRoot

if ($Build -and $Preview) { throw 'Chi chon -Build hoac -Preview, khong dung ca hai.' }
if (-not $Build) {
    $frontendMode = if ($Preview) { 'preview' } else { 'dev' }
    $frontendPort = if ($Preview) { 4173 } else { 5173 }
    $frontendUrl = "http://127.0.0.1:$frontendPort"
    $normalizedRoot = [IO.Path]::GetFullPath($frontendRoot).Replace('\', '/').TrimEnd('/').ToLowerInvariant()
    $hasher = [Security.Cryptography.SHA256]::Create()
    try {
        $projectHash = [BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($normalizedRoot))).Replace('-', '').ToLowerInvariant()
    } finally { $hasher.Dispose() }
    $serverInfo = $null
    try {
        $serverInfo = Invoke-RestMethod "$frontendUrl/__pcmaker/server-info" -TimeoutSec 2 -ErrorAction Stop
    } catch { }
    if ($serverInfo.app -eq 'PCMaker' -and $serverInfo.project -eq $projectHash -and $serverInfo.mode -eq $frontendMode) {
        Write-Host "PCMaker da dang chay. Mo $frontendUrl trong trinh duyet."
        return
    }
    $portBusy = $false
    $portProbe = New-Object Net.Sockets.TcpClient
    try {
        $connectedInTime = $portProbe.ConnectAsync('127.0.0.1', $frontendPort).Wait(1000)
        $portBusy = $connectedInTime -and $portProbe.Connected
    } catch { } finally { $portProbe.Dispose() }
    if ($portBusy) {
        throw "Cong $frontendPort dang duoc ung dung khac hoac ban PCMaker khac su dung. Dong terminal chay ung dung do (Ctrl+C), roi chay lai."
    }
}

$nodeCommand = Get-Command node.exe -ErrorAction SilentlyContinue
$nodeRuntime = if ($nodeCommand) { $nodeCommand.Source } else {
    Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe'
}
if (-not (Test-Path -LiteralPath $nodeRuntime)) {
    throw 'Chua tim thay Node.js. Cai Node.js phien ban 22.12 tro len hoac 24 LTS.'
}
$viteCli = Join-Path $frontendRoot 'node_modules\vite\bin\vite.js'
if (-not (Test-Path -LiteralPath $viteCli)) {
    throw 'Chua cai dependencies. Chay pnpm install trong folder frontend truoc.'
}
Push-Location $frontendRoot
try {
    if ($Build) { & $nodeRuntime $viteCli build }
    elseif ($Preview) { & $nodeRuntime $viteCli preview }
    else { & $nodeRuntime $viteCli }
    if ($LASTEXITCODE -ne 0) { throw "Khong khoi dong duoc Vite (ma loi $LASTEXITCODE). Xem dong loi ngay phia tren de biet nguyen nhan." }
} finally { Pop-Location }
