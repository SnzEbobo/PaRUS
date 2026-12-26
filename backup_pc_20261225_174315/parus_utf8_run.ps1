param([Parameter(Mandatory=$true)][string]$Code)
$tmp = Join-Path $env:TEMP ("parus_py_" + [guid]::NewGuid().ToString("N") + ".py")
[System.IO.File]::WriteAllText($tmp, $Code, [System.Text.UTF8Encoding]::new($false))
try {
    & "C:\PaRUS_Clean\server_backend\venv\scripts\python.exe" $tmp
} finally {
    Remove-Item $tmp -ErrorAction SilentlyContinue
}