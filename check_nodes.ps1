$inf = "10978403C5101249"; $mz = "411H2FF72237M"
$devs = @(adb devices | Select-String "\tdevice$" | ForEach-Object { $_.Line.Split("`t")[0] })
if ($devs -contains $inf) { adb -s $inf forward tcp:8002 tcp:8000 | Out-Null }
$pub = if ($devs -contains $inf) { ("$(adb -s $inf shell "grep -Eo 'https://[a-zA-Z0-9.-]+\.lhr\.life' /sdcard/Download/infinix_tunnel.log 2>/dev/null | tail -n 1")").Trim() } else { "" }
if ($pub) {
    $dom = $pub -replace "^https://", ""
    $nf = "C:\PaRUS_Clean\mobile_flutter\lib\services\node_failover.dart"
    [IO.File]::WriteAllText($nf, ([IO.File]::ReadAllText($nf) -replace 'primaryHost = "[^"]+"', "primaryHost = `"$dom`""), [Text.UTF8Encoding]::new($false))
}
$b = "http://" + "127.0.0.1" + ":"
foreach ($row in @(@("PC", ($b + "8000/api/race/state")), @("INFINIX", ($b + "8002/api/race/state")), @("HTTPS", $(if ($pub) { "$pub/api/race/state" } else { "" })))) {
    if (-not $row[1]) { Write-Host "$($row[0]): NO_URL" -ForegroundColor Yellow; continue }
    try { $r = Invoke-RestMethod $row[1] -TimeoutSec 6; Write-Host "OK   $($row[0]) -> regatta=$($r.race.active_regatta_id) wind=$($r.race.wind_speed_kts) ($($row[1]))" -ForegroundColor Green }
    catch { Write-Host "ERR  $($row[0]) -> $($_.Exception.Message)" -ForegroundColor Yellow }
}
if ($devs -contains $mz) {
    $s = ("$(adb -s $mz shell "pgrep -f '[p]ython server.py' | wc -l")").Trim()
    $g = ("$(adb -s $mz shell "pgrep -f 'gd_daemon' | wc -l")").Trim()
    Write-Host "MEIZU standby -> server.py=$s (должно быть 0), gd_daemon=$g" -ForegroundColor Cyan
} else { Write-Host "MEIZU: не подключён по USB" -ForegroundColor DarkGray }
