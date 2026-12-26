param(
    [switch]$SkipUpdate,
    [string]$ConfigPath = (Join-Path $PSScriptRoot "devices.json")
)

$ErrorActionPreference = "Continue"

function Load-DevicesConfig {
    param([string]$Path)

    if (-not (Test-Path $Path)) {
        Write-Host "[error] Не найден файл конфигурации: $Path" -ForegroundColor Red
        return @()
    }

    try {
        $raw = [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8)
        $json = $raw | ConvertFrom-Json
        $list = @()
        foreach ($item in $json.devices) {
            $port = if ($item.port) { [int]$item.port } else { 5555 }
            $extra = if ($item.extra) { @($item.extra) } else { @() }
            $list += @{
                Name   = [string]$item.name
                Ip     = [string]$item.ip
                Port   = $port
                IpPort = "$($item.ip):$port"
                UsbId  = [string]$item.usbId
                Extra  = $extra
            }
        }
        return $list
    } catch {
        Write-Host "[error] Ошибка чтения ${Path}: $($_.Exception.Message)" -ForegroundColor Red
        return @()
    }
}

if (-not $SkipUpdate -and (Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Host "[update] Проверка обновлений scrcpy, Platform-Tools и Tailscale..." -ForegroundColor Cyan
    foreach ($pkg in "Genymobile.scrcpy", "Google.PlatformTools", "Tailscale.Tailscale") {
        winget upgrade --id $pkg --exact --silent --accept-package-agreements --accept-source-agreements | Out-Null
    }
}

$scrcpyCmd = Get-Command scrcpy -ErrorAction SilentlyContinue
if ($scrcpyCmd) {
    $scrcpyExe = $scrcpyCmd.Source
} else {
    $scrcpyExe = Get-ChildItem -Path "$env:LOCALAPPDATA\Microsoft\WinGet\Packages", "$env:USERPROFILE\Desktop" `
        -Filter "scrcpy.exe" -Recurse -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty FullName
}

if (-not $scrcpyExe) {
    Write-Host "[error] scrcpy.exe не найден." -ForegroundColor Red
    Pause
    exit 1
}

function Enable-PersistentRootAdb {
    param(
        [string]$serial,
        [int]$port
    )
    $cmd = "su -c 'setprop persist.adb.tcp.port $port; setprop service.adb.tcp.port $port; stop adbd; start adbd'"
    adb -s $serial shell $cmd 2>$null | Out-Null
}

function Find-WirelessDebugEndpoint {
    param($dev)

    $mdns = adb mdns services 2>$null
    foreach ($line in $mdns) {
        if ($line -match "_adb-tls-connect\._tcp" -and $line -match "(\d{1,3}(?:\.\d{1,3}){3}:\d+)") {
            $ep = $Matches[1]
            if ($ep -like "$($dev.Ip):*" -or ($dev.UsbId -and $line -match [regex]::Escape($dev.UsbId))) {
                return $ep
            }
        }
    }

    if ($PSVersionTable.PSVersion.Major -ge 7) {
        $openPorts = 30000..49151 | ForEach-Object -Parallel {
            $ip = $using:dev.Ip
            $port = $_
            $client = [System.Net.Sockets.TcpClient]::new()
            try {
                $task = $client.ConnectAsync($ip, $port)
                if ($task.Wait(40) -and $client.Connected) {
                    $port
                }
            } catch {
            } finally {
                $client.Dispose()
            }
        } -ThrottleLimit 64

        foreach ($p in $openPorts) {
            $candidate = "$($dev.Ip):$p"
            $res = (adb connect $candidate 2>&1) -join " "
            if ($res -match "connected to|already connected") {
                return $candidate
            }
        }
    }
    return $null
}

function Configure-TailscaleBackground {
    param([string]$serial)
    adb -s $serial shell dumpsys deviceidle whitelist +com.tailscale.ipn 2>$null | Out-Null
    adb -s $serial shell cmd appops set com.tailscale.ipn RUN_IN_BACKGROUND allow 2>$null | Out-Null
    adb -s $serial shell cmd appops set com.tailscale.ipn RUN_ANY_IN_BACKGROUND allow 2>$null | Out-Null
    adb -s $serial shell settings put secure always_on_vpn_app com.tailscale.ipn 2>$null | Out-Null
}

function Restore-DeviceConnection {
    param($dev)

    $out = (adb connect $dev.IpPort 2>&1) -join " "
    if ($out -match "connected to|already connected") {
        Enable-PersistentRootAdb -serial $dev.IpPort -port $dev.Port
        Configure-TailscaleBackground -serial $dev.IpPort
        return $true
    }

    $tlsEndpoint = Find-WirelessDebugEndpoint -dev $dev
    if ($tlsEndpoint) {
        Write-Host "[wifi-debug] $($dev.Name): найден порт $tlsEndpoint, переключаю на $($dev.Port)..." -ForegroundColor Yellow
        adb connect $tlsEndpoint 2>$null | Out-Null
        Enable-PersistentRootAdb -serial $tlsEndpoint -port $dev.Port
        adb -s $tlsEndpoint tcpip $dev.Port 2>$null | Out-Null
        Start-Sleep -Seconds 2
        $retry = (adb connect $dev.IpPort 2>&1) -join " "
        if ($retry -match "connected to|already connected") {
            Configure-TailscaleBackground -serial $dev.IpPort
            return $true
        }
    }

    if ($dev.UsbId) {
        $adbList = (adb devices) -join "`n"
        if ($adbList -match [regex]::Escape($dev.UsbId) + "\s+device") {
            Write-Host "[usb] $($dev.Name): открываю tcpip $($dev.Port) по кабелю..." -ForegroundColor Yellow
            Enable-PersistentRootAdb -serial $dev.UsbId -port $dev.Port
            adb -s $dev.UsbId tcpip $dev.Port 2>$null | Out-Null
            Start-Sleep -Seconds 2
            $retryUsb = (adb connect $dev.IpPort 2>&1) -join " "
            if ($retryUsb -match "connected to|already connected") {
                Configure-TailscaleBackground -serial $dev.IpPort
                return $true
            }
        }
    }

    return $false
}

$procs = @{}
Write-Host "[start] Мониторинг запущен. Конфиг: $ConfigPath" -ForegroundColor Green

while ($true) {
    $tsService = Get-Service -Name "Tailscale" -ErrorAction SilentlyContinue
    if ($tsService -and $tsService.Status -ne "Running") {
        Write-Host "[tailscale] Служба остановлена, запускаю..." -ForegroundColor Yellow
        Start-Service -Name "Tailscale" -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 3
    }

    $devices = Load-DevicesConfig -Path $ConfigPath
    foreach ($dev in $devices) {
        $name = $dev.Name
        $alive = $procs.ContainsKey($name) -and -not $procs[$name].HasExited
        if (-not $alive) {
            if (Restore-DeviceConnection -dev $dev) {
                $argsList = @(
                    "-s", $dev.IpPort,
                    "--window-title", $name,
                    "--max-size=1024",
                    "--video-bit-rate=2M",
                    "--no-audio"
                ) + $dev.Extra

                Write-Host "[scrcpy] Запуск окна для $name ($($dev.IpPort))..." -ForegroundColor Cyan
                $procs[$name] = Start-Process -FilePath $scrcpyExe -ArgumentList $argsList -PassThru
            } else {
                Write-Host "[wait] $name ($($dev.IpPort)) пока недоступен, повтор через 5 сек..." -ForegroundColor DarkYellow
            }
        }
    }

    Start-Sleep -Seconds 5
}