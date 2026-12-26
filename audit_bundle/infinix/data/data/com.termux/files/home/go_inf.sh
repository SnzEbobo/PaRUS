#!/data/data/com.termux/files/usr/bin/bash
exec > /sdcard/Download/go_inf.trace 2>&1
set -x
ls -la /sdcard/PaRUS_Clean/server_backend/server.py
ln -sfn /sdcard/PaRUS_Clean ~/PaRUS_Clean
pkill -f server.py 2>/dev/null || true
cd /sdcard/PaRUS_Clean/server_backend
nohup python server.py > /sdcard/Download/parus_server.log 2>&1 &
sleep 4
cat /sdcard/Download/parus_server.log
