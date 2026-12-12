param([ValidateSet('dev', 'preview')][string]$Mode = 'dev')
$ErrorActionPreference = 'Stop'
$frontendRoot = Split-Path $PSScriptRoot -Parent
$launcher = Join-Path $frontendRoot 'run_frontend.ps1'
$launchArgs = if ($Mode -eq 'preview') { @{ Preview = $true } } else { @{} }
$port = if ($Mode -eq 'preview') { 4173 } else { 5173 }
$expectedMessage = "PCMaker da dang chay. Mo http://127.0.0.1:$port trong trinh duyet."

# Regression: running the launcher twice with its server already listening must succeed.
# Start the corresponding dev/preview server in another terminal before this test.
for ($attempt = 1; $attempt -le 2; $attempt++) {
    $output = (& $launcher @launchArgs 6>&1 | Out-String).Trim()
    if (-not $output.Contains($expectedMessage)) {
        throw "Launcher did not reuse the existing $Mode server: $output"
    }
}
Write-Output "PASS: $Mode launcher reuses the existing PCMaker server without a port conflict."
