Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force -Path .\logs | Out-Null

function Ensure-Simulation {
    $alive = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -match "sim_fleet\.py" }
    if (-not $alive) {
        $simTs = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
        Write-Host "[$simTs] Starting sim_fleet.py..."
        Start-Process -WindowStyle Minimized -FilePath ".\venv\scripts\python.exe" `
            -ArgumentList @(".\sim_fleet.py") `
            -WorkingDirectory $PSScriptRoot `
            -RedirectStandardOutput ".\logs\sim_live.log" `
            -RedirectStandardError ".\logs\sim_live_err.log"
    }
}

while ($true) {
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Write-Host "[$ts] Starting PaRUS server.py..."
    Start-Job -ScriptBlock {
        param($root)
        Set-Location $root
        for ($i = 0; $i -lt 30; $i++) {
            Start-Sleep -Milliseconds 500
            if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) {
                $alive = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
                    Where-Object { $_.CommandLine -match "sim_fleet\.py" }
                if (-not $alive) {
                    Start-Process -WindowStyle Minimized -FilePath ".\venv\scripts\python.exe" `
                        -ArgumentList @(".\sim_fleet.py") `
                        -WorkingDirectory $root `
                        -RedirectStandardOutput ".\logs\sim_live.log" `
                        -RedirectStandardError ".\logs\sim_live_err.log"
                }
                break
            }
        }
    } -ArgumentList $PSScriptRoot | Out-Null

    .\venv\scripts\python.exe server.py 2>&1 | Tee-Object -FilePath ".\server_runtime.log" -Append
    $code = $LASTEXITCODE
    Write-Host "[$ts] server.py exited with code $code. Restart in 3s..."
    Start-Sleep -Seconds 3
}
