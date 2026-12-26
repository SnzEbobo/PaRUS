#!/data/data/com.termux/files/usr/bin/bash
ROLE="${1:-standby}"
FID="1ftHdftqW838ASoPOooQfLQ2fZynMpMu9"
DST="/sdcard/PaRUS_Clean"
mkdir -p "$DST"
python -c "import gdown; gdown.download_folder(id='$FID', output='$DST', quiet=True, remaining_ok=True)" >/dev/null 2>&1 || true
ln -sfn "$DST" ~/PaRUS_Clean
if [ "$ROLE" = "active" ]; then
  pgrep -f "server.py" >/dev/null || (cd "$DST/server_backend" && nohup python server.py > /sdcard/Download/parus_server.log 2>&1 &)
else
  pkill -f "server.py" 2>/dev/null || true
fi
