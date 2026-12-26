param(
    [ValidateSet("all", "net", "sim", "db", "ui-judge", "ui-slesarka", "ui-coach")]
    [string]$Scope = "all",
    [switch]$RestartSim,
    [switch]$SkipInfinix
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$InfinixIp = "100.77.86." + "38"
$RemoteHome = "/data/data/com.termux/files/home"
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$BackupDir = Join-Path $PSScriptRoot "backups\deploy_${Scope}_$Stamp"
New-Item -ItemType Directory -Force -Path $BackupDir, (Join-Path $PSScriptRoot "logs") | Out-Null

$Scopes = @{
    "net" = @("server.py", "v5_missing_routes.py", "start_parus_infinix.sh", "run_server.ps1")
    "sim" = @("sim_fleet.py", "SIMULATION\Sim_10.py", "SIMULATION\active_profile.json", "wind_shadow.py", "sailing_math_engine.py", "start_parus_infinix.sh")
    "db" = @("database.py", "scoring_engine.py", "v5_compliance.py", "v5_mark_layer_api.py", "v5_office_api.py", "rules_class_specs.py")
    "ui-judge" = @("index.html", "v5_workspace.js", "v5_secretary_vfps.js", "v5_measurer.js", "v5_docs_hub.js", "v5_form_editor.js", "v5_su_panel.js")
    "ui-slesarka" = @("v5_slesarka_sim.js", "v5_workspace.js", "v5_admin_tools_api.py", "project_index.py")
    "ui-coach" = @("coach_analytics.js", "v5_coach_edu.js", "v5_trener_cabinet.js", "v5_trener_docs.py")
}

if ($Scope -eq "all") {
    $skipDirs = @("venv", "backups", "__pycache__", ".git", "node_modules", "logs")
    $skipExt = @(".pyc", ".db", ".db-wal", ".db-shm", ".log", ".bak", ".zip", ".gz", ".tmp")
    $Files = Get-ChildItem -Recurse -File | Where-Object {
        $rel = $_.FullName.Substring($PSScriptRoot.Length + 1)
        $parts = $rel -split "[\\/]"
        ((-not ($parts | Where-Object { $skipDirs -contains $_ })) -and ($skipExt -notcontains $_.Extension))
    } | ForEach-Object { $_.FullName.Substring($PSScriptRoot.Length + 1) }
} else {
    $Files = $Scopes[$Scope] | Where-Object { Test-Path $_ }
}

$PyToCheck = @()
foreach ($rel in $Files) {
    $dst = Join-Path $BackupDir $rel
    New-Item -ItemType Directory -Force -Path (Split-Path $dst -Parent) | Out-Null
    Copy-Item $rel $dst -Force
    if ($rel.EndsWith(".py")) {
        $full = (Resolve-Path $rel).Path
        $raw = [IO.File]::ReadAllText($full, [Text.Encoding]::UTF8)
        if ($raw.Contains([char]0xFEFF)) {
            [IO.File]::WriteAllText($full, $raw.Replace([string][char]0xFEFF, ""), (New-Object Text.UTF8Encoding($false)))
        }
        $PyToCheck += $rel
    }
    if ($rel.EndsWith(".sh")) {
        $full = (Resolve-Path $rel).Path
        $bytes = [IO.File]::ReadAllBytes($full)
        [IO.File]::WriteAllText($full, ([Text.Encoding]::UTF8.GetString($bytes) -replace "`r`n", "`n"), (New-Object Text.UTF8Encoding($false)))
    }
}
if ($PyToCheck.Count -gt 0) {
    & .\venv\scripts\python.exe -m py_compile @PyToCheck
}
Write-Host "[1/4] Backup + py_compile OK ($($Files.Count) files, $($PyToCheck.Count) .py)"
if ($SkipInfinix) { exit 0 }

$sshOk = (Test-NetConnection -ComputerName $InfinixIp -Port 8022 -WarningAction SilentlyContinue).TcpTestSucceeded
if (-not $sshOk) {
    $dev = "${InfinixIp}:5555"
    adb connect $dev | Out-Null
    adb -s $dev shell input keyevent KEYCODE_WAKEUP | Out-Null
    adb -s $dev shell am start -n com.termux/.app.TermuxActivity | Out-Null
    Start-Sleep -Seconds 3
    adb -s $dev shell input text "sshd" | Out-Null
    adb -s $dev shell input keyevent 66 | Out-Null
    for ($i = 0; $i -lt 16; $i++) {
        Start-Sleep -Milliseconds 500
        if ((Test-NetConnection -ComputerName $InfinixIp -Port 8022 -WarningAction SilentlyContinue).TcpTestSucceeded) {
            $sshOk = $true
            break
        }
    }
}
if (-not $sshOk) { throw "SSH 8022 ?? Infinix ??????????" }

$TmpTar = Join-Path $PSScriptRoot "logs\deploy_${Scope}.tar.gz"
$env:PARUS_DEPLOY_LIST = ($Files -join "`n")
$env:PARUS_DEPLOY_TAR = $TmpTar
& .\venv\scripts\python.exe -c "import os,tarfile; tf=tarfile.open(os.environ['PARUS_DEPLOY_TAR'],'w:gz'); [tf.add(x,arcname=x.replace('\\','/')) for x in os.environ['PARUS_DEPLOY_LIST'].splitlines() if x and os.path.isfile(x)]; tf.close()"
scp -P 8022 $TmpTar "${InfinixIp}:${RemoteHome}/deploy_pkg.tar.gz"
Remove-Item $TmpTar -Force -ErrorAction SilentlyContinue
Write-Host "[2/4] Uploaded scope '$Scope'"

$NeedServer = if ($Scope -in @("all", "net", "db", "ui-slesarka", "ui-coach")) { "1" } else { "0" }
$NeedSim = if ($RestartSim.IsPresent -or ($Scope -in @("all", "sim"))) { "1" } else { "0" }
$NeedDb = if ($Scope -in @("all", "db")) { "1" } else { "0" }

$lines = @(
    "set -e",
    "H=$RemoteHome",
    "tar -xzf `$H/deploy_pkg.tar.gz -C `$H",
    "rm -f `$H/deploy_pkg.tar.gz",
    "if [ -f `$H/start_parus_infinix.sh ]; then chmod +x `$H/start_parus_infinix.sh && cp -f `$H/start_parus_infinix.sh `$H/run_forever.sh; fi",
    "if [ '$NeedDb' = '1' ]; then cd `$H && python3 -c 'import database; database.init_db()'; fi",
    "if [ '$NeedSim' = '1' ]; then pkill -9 -f 'sim_fleet.py' 2>/dev/null || true; fi",
    "if [ '$NeedServer' = '1' ]; then",
    "  for pf in loop.pid sim_loop.pid; do [ -f `$H/logs/`$pf ] && kill -9 `$(cat `$H/logs/`$pf) 2>/dev/null || true; done",
    "  for pf in loop.pid sim_loop.pid; do [ -f `$H/logs/`$pf ] && kill -9 `$(cat `$H/logs/`$pf) 2>/dev/null || true; done",
    "  for p in `$(pgrep -x python3 2>/dev/null || true); do kill -9 `$p 2>/dev/null || true; done",
    "  sleep 1",
    "  nohup `$H/run_forever.sh >/dev/null 2>&1 </dev/null &",
    "fi",
    "sleep 7",
    "pgrep -af python3 || true"
)
$remoteSh = ($lines -join "`n") + "`n"
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($remoteSh))
ssh -p 8022 $InfinixIp "echo $b64 | base64 -d | bash"
Write-Host "[3/4] Remote restart done"

& .\venv\scripts\python.exe .\smoke_check.py
