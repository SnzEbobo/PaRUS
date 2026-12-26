$ErrorActionPreference = 'SilentlyContinue'
$gd = 'https://' + 'drive.' + 'google.' + 'com/uc?export=download&id='
$verUrl = $gd + '1bwCPWdHFmhxy38BJupvZu-xAW9Qlla3G'
$zipUrl = $gd + '1UmW--akoKqWxJl-2VL2GIk2HytqKg2ja'
Set-Location C:\PaRUS
while ($true) {
  Invoke-WebRequest -Uri $verUrl -OutFile C:\PaRUS\remote_ver.json -UseBasicParsing
  $nv = Get-Content C:\PaRUS\remote_ver.json -Raw
  $ov = Get-Content C:\PaRUS\version.json -Raw
  if ($nv -and ($nv -ne $ov)) {
    Write-Host '[AUTO-UPDATE] Downloading new PaRUS release from Google Drive...'
    Invoke-WebRequest -Uri $zipUrl -OutFile C:\PaRUS\update.zip -UseBasicParsing
    Expand-Archive -Path C:\PaRUS\update.zip -DestinationPath C:\PaRUS -Force
    Remove-Item C:\PaRUS\update.zip -Force
    Get-Process python | Where-Object {$_.Path -like '*PaRUS*'} | Stop-Process -Force
  }
  $srv = Get-Process python | Where-Object {$_.Path -like '*PaRUS*'}
  if (-not $srv) {
    Start-Process -FilePath 'C:\PaRUS\server_backend\venv\Scripts\python.exe' -ArgumentList 'C:\PaRUS\server_backend\start_parus.py' -WorkingDirectory 'C:\PaRUS\server_backend'
  }
  Start-Sleep -Seconds 60
}
