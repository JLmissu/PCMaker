$ErrorActionPreference = 'Stop'
$backendRoot = Split-Path $PSScriptRoot -Parent
$launcher = Join-Path $backendRoot 'run_backend.ps1'
$expectedMessage = 'PCMaker backend da dang chay. Mo http://127.0.0.1:8000/docs trong trinh duyet.'

# Run with the real PCMaker API already listening on 8000.
$health = Invoke-RestMethod 'http://127.0.0.1:8000/' -TimeoutSec 5
if ($health.system -ne 'WebPCMaker Enterprise E-Commerce Engine' -or -not $health.database_connected) {
    throw 'Start the real PCMaker backend before running this regression test.'
}
for ($attempt = 1; $attempt -le 2; $attempt++) {
    $output = (& $launcher 2>&1 6>&1 | Out-String).Trim()
    if (-not $output.Contains($expectedMessage) -or $output.Contains('10048')) {
        throw "Launcher did not reuse the existing backend: $output"
    }
}
Write-Output 'PASS: backend launcher reuses the existing PCMaker API twice without a port conflict.'

# A launcher from a different checkout must not reuse or terminate this API.
$otherRoot = Join-Path ([IO.Path]::GetTempPath()) ('pcmaker-launcher-' + [guid]::NewGuid().ToString('N'))
$otherLauncher = Join-Path $otherRoot 'run_backend.ps1'
try {
    New-Item -ItemType Directory -Path $otherRoot | Out-Null
    Copy-Item -LiteralPath $launcher -Destination $otherLauncher
    $blocked = $false
    try {
        & $otherLauncher 2>&1 6>&1 | Out-Null
    } catch {
        $blocked = $_.Exception.Message.Contains('Cong 8000') -and $_.Exception.Message.Contains('thu muc khac')
    }
    if (-not $blocked) { throw 'Launcher incorrectly reused the backend from another checkout.' }
    $healthAfter = Invoke-RestMethod 'http://127.0.0.1:8000/' -TimeoutSec 5
    if (-not $healthAfter.database_connected) { throw 'Existing backend stopped responding after the collision check.' }
    Write-Output 'PASS: another checkout is rejected and the running backend stays available.'
} finally {
    if (Test-Path -LiteralPath $otherLauncher) { Remove-Item -LiteralPath $otherLauncher }
    if (Test-Path -LiteralPath $otherRoot) { Remove-Item -LiteralPath $otherRoot }
}
