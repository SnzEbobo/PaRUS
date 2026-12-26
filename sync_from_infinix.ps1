$ErrorActionPreference = "Stop"

$infinixIp = "100.77.86.38"
$meizuIp   = "100.126.31.46"
$sshPort   = 8022
$pcRoot    = "C:\PaRUS_Clean\server_backend"
$tmpTar    = "C:\PaRUS_Clean\infinix_master.tar.gz"

$files = @(
    "server.py",
    "index.html",
    "coach_cabinet_ui.js",
    "v5_slesarka_sim.js",
    "v5_missing_routes.py",
    "coach_learning_engine.py",
    "sim_fleet.py",
    "SIMULATION/Sim_10.py",
    "SIMULATION/active_profile.json"
)

$myDrive = Get-ChildItem "G:\" -Directory |
    Where-Object { Test-Path (Join-Path $_.FullName "PaRUS_Clean") } |
    Select-Object -First 1
if (-not $myDrive) {
    throw "е найдена папка PaRUS_Clean на диске G:\"
}
$parusDrive = Join-Path $myDrive.FullName "PaRUS_Clean"
$driveRoot = if (Test-Path (Join-Path $parusDrive "server_backend")) {
    Join-Path $parusDrive "server_backend"
} else {
    $parusDrive
}

Write-Host "ду выхода Infinix ($infinixIp`:$sshPort) в сеть..."
while ($true) {
    $ok = (Test-NetConnection $infinixIp -Port $sshPort -WarningAction SilentlyContinue).TcpTestSucceeded
    if ($ok) { break }
    Write-Host ("[{0}] Infinix пока недоступен, повтор через 15 сек..." -f (Get-Date -Format "HH:mm:ss"))
    Start-Sleep -Seconds 15
}

Write-Host "Infinix в сети! абираю эталонные файлы..."
$fileList = $files -join " "
ssh -p $sshPort -o ConnectTimeout=10 $infinixIp "cd ~ && tar -czf ~/infinix_master.tar.gz --ignore-failed-read $fileList"
scp -P $sshPort -o ConnectTimeout=10 "${infinixIp}:~/infinix_master.tar.gz" $tmpTar

$backupDir = "C:\PaRUS_Clean\backup_pc_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
Copy-Item "$pcRoot\*" $backupDir -Recurse -Force
Write-Host "экап  сохранен: $backupDir"

tar -xzf $tmpTar -C $pcRoot
Write-Host " обновлен: $pcRoot"

foreach ($rel in $files) {
    $pPath = Join-Path $pcRoot ($rel -replace "/", "\")
    $dPath = Join-Path $driveRoot ($rel -replace "/", "\")
    if (Test-Path $pPath) {
        New-Item -ItemType Directory -Path (Split-Path $dPath -Parent) -Force | Out-Null
        Copy-Item $pPath $dPath -Force
    }
}
Write-Host "Google иск обновлен: $driveRoot"

$meizuOk = (Test-NetConnection $meizuIp -Port $sshPort -WarningAction SilentlyContinue).TcpTestSucceeded
if ($meizuOk) {
    scp -P $sshPort -o ConnectTimeout=10 $tmpTar "${meizuIp}:~/deploy_pkg.tar.gz"
    ssh -p $sshPort -o ConnectTimeout=10 $meizuIp "cd ~ && tar -xzf ~/deploy_pkg.tar.gz && rm -f ~/deploy_pkg.tar.gz && pkill -f 'server.py' || true; mkdir -p ~/logs; nohup python3 ~/server.py > ~/logs/meizu_server.log 2>&1 &"
    Write-Host "Meizu ($meizuIp) обновлен и перезапущен."
} else {
    Write-Host "нимание: Meizu ($meizuIp`:$sshPort) сейчас не в сети  архив сохранен в $tmpTar"
}
