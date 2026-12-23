$ErrorActionPreference = "Stop"
$dev = (adb devices | Select-String "\tdevice$" | Select-Object -First 1).Line.Split("`t")[0]
adb -s $dev shell "input text 'bash%s/sdcard/Download/tunnel_meizu.sh'"
adb -s $dev shell "input keyevent 66"
for ($i = 1; $i -le 12; $i++) {
    Start-Sleep -Seconds 3
    $raw = adb -s $dev shell "grep -Eo 'https://[a-zA-Z0-9.-]+\.lhr\.life' /sdcard/Download/meizu_tunnel.log 2>/dev/null | tail -n 1"
    $pub = ("$raw").Trim()
    if (-not $pub) { continue }
    try {
        $r = Invoke-RestMethod "$pub/api/race/state" -TimeoutSec 5
        $dom = $pub -replace "^https://", ""
        $nf = "C:\PaRUS_Clean\mobile_flutter\lib\services\node_failover.dart"
        $t = [IO.File]::ReadAllText($nf) -replace 'primaryHost = "[^"]+"', "primaryHost = `"$dom`""
        [IO.File]::WriteAllText($nf, $t, [Text.UTF8Encoding]::new($false))
        Write-Host "TUNNEL LIVE -> $pub (regatta=$($r.race.active_regatta_id) wind=$($r.race.wind_speed_kts))" -ForegroundColor Green
        break
    } catch {}
}
