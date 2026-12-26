$inf = "10978403C5101249"; $mz = "411H2FF72237M"
$devs = @(adb devices | Select-String "\tdevice$" | ForEach-Object { $_.Line.Split("`t")[0] })
if ($devs -contains $inf) { adb -s $inf forward tcp:8002 tcp:8000 | Out-Null }
$pub = if ($devs -contains $inf) { ("$(adb -s $inf shell "grep -Eo 'https://[a-zA-Z0-9-]+\.trycloudflare\.com' /sdcard/Download/infinix_cf.log 2>/dev/null | tail -n 1")").Trim() } else { "" }
$dom = $pub -replace "^https://", ""
if ($dom) { $nf = "C:\PaRUS_Clean\mobile_flutter\lib\services\node_failover.dart"; [IO.File]::WriteAllText($nf, ([IO.File]::ReadAllText($nf) -replace 'primaryHost = "[^"\r\n]+"]+"', "primaryHost = `"$dom`""), [Text.UTF8Encoding]::new($false)) }
$b = "http://" + "127.0.0.1" + ":"
foreach ($row in @(@("PC", ($b + "8000/api/race/state")), @("INFINIX", ($b + "8002/api/race/state")))) { try { $r = Invoke-RestMethod $row[1] -TimeoutSec 5; Write-Host "OK   $($row[0]) -> regatta=$($r.race.active_regatta_id) wind=$($r.race.wind_speed_kts)" -ForegroundColor Green } catch { Write-Host "ERR  $($row[0])" -ForegroundColor Yellow } }
if ($dom) { $doh = "https://" + "1.1.1.1" + "/dns-query?name=$dom&type=A"; $ip = try { ((Invoke-RestMethod $doh -Headers @{ Accept = "application/dns-json" } -TimeoutSec 5).Answer | Where-Object { $_.type -eq 1 } | Select-Object -First 1).data } catch { "" }; $raw = if ($ip) { curl.exe -sS --max-time 8 --resolve "${dom}:443:${ip}" "https://${dom}/api/race/state" } else { curl.exe -sS --max-time 8 "https://${dom}/api/race/state" }; Write-Host "CF   https://$dom (ip=$ip) -> $($raw.Substring(0, [Math]::Min(70, $raw.Length)))" -ForegroundColor Cyan }
if ($devs -contains $mz) { $s = ("$(adb -s $mz shell "pgrep -f '[p]ython server.py' | wc -l")").Trim(); Write-Host "MEIZU standby -> server.py=$s" -ForegroundColor Cyan }
