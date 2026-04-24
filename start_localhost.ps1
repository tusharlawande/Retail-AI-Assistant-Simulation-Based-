$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

$url = "http://127.0.0.1:8000/"
$existing = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty OwningProcess -Unique

if (-not $existing) {
    Write-Host "Starting Retail AI Assistant on $url"
    $stdoutLog = Join-Path $projectRoot "server.out.log"
    $stderrLog = Join-Path $projectRoot "server.err.log"
    Remove-Item -LiteralPath $stdoutLog, $stderrLog -ErrorAction SilentlyContinue

    $process = Start-Process python `
        -ArgumentList "server.py" `
        -WorkingDirectory $projectRoot `
        -RedirectStandardOutput $stdoutLog `
        -RedirectStandardError $stderrLog `
        -PassThru

    $ready = $false
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 500
        try {
            $response = Invoke-WebRequest -Uri $url -UseBasicParsing
            if ($response.StatusCode -eq 200) {
                $ready = $true
                break
            }
        } catch {
        }
    }

    if (-not $ready) {
        $errorText = ""
        if (Test-Path $stderrLog) {
            $errorText = Get-Content $stderrLog | Out-String
        }
        throw "The server process started but localhost did not respond on port 8000.`n$errorText"
    }

    Write-Host "Server started with PID $($process.Id)"
} else {
    Write-Host "Retail AI Assistant is already running on port 8000."
}

try {
    Start-Process $url
    Write-Host "Opened $url"
} catch {
    Write-Host "Server is running at $url"
}
