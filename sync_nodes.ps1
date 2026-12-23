param([switch]$FromPhone)
$ErrorActionPreference = "Stop"
$root = "C:\PaRUS_Clean"
$dev = (adb devices | Select-String "\tdevice$" | Select-Object -First 1).Line.Split("`t")[0]
if ($FromPhone) {
    adb -s $dev shell "input text 'cp%s~/PaRUS_Clean/server_backend/*.db%s/sdcard/Download/'"
    adb -s $dev shell "input keyevent 66"
    Start-Sleep -Seconds 2
    Get-ChildItem "$root\server_backend\*.db" | ForEach-Object {
        adb -s $dev pull "/sdcard/Download/$($_.Name)" $_.FullName 2>$null | Out-Null
    }
}
$stage = "$env:TEMP\parus_sync"
Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force "$stage\server_backend", "$stage\rules_base" | Out-Null
Copy-Item "$root\server_backend\*.py", "$root\server_backend\*.js", "$root\server_backend\*.html", "$root\server_backend\*.css" "$stage\server_backend"
Copy-Item "$root\server_backend\*.db" "$stage\server_backend" -ErrorAction SilentlyContinue
Copy-Item "$root\server_backend\SIMULATION" "$stage\server_backend\SIMULATION" -Recurse
Copy-Item "$root\rules_base\*.json" "$stage\rules_base"
tar -czf "$env:TEMP\parus_meizu.tgz" -C $stage server_backend rules_base
adb -s $dev push "$env:TEMP\parus_meizu.tgz" /sdcard/Download/parus_meizu.tgz | Out-Null
$sh = "#!/data/data/com.termux/files/usr/bin/bash`npkill -f server.py 2>/dev/null || true`ntar -xzf /sdcard/Download/parus_meizu.tgz -C ~/PaRUS_Clean`ncd ~/PaRUS_Clean/server_backend`nnohup python server.py > /sdcard/Download/parus_server.log 2>&1 &`n"
[IO.File]::WriteAllText("$env:TEMP\start_parus_meizu.sh", $sh)
adb -s $dev push "$env:TEMP\start_parus_meizu.sh" /sdcard/Download/start_parus_meizu.sh | Out-Null
adb -s $dev shell "input text 'bash%s/sdcard/Download/start_parus_meizu.sh'"
adb -s $dev shell "input keyevent 66"
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match "server\.py|sim_fleet\.py" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Process python -ArgumentList "server.py" -WorkingDirectory "$root\server_backend"
adb -s $dev forward tcp:8001 tcp:8000 | Out-Null
Write-Host "SYNC OK: PC (:8000) == Meizu (:8001)" -ForegroundColor Green
