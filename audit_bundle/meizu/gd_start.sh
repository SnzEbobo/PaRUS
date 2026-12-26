#!/data/data/com.termux/files/usr/bin/bash
ROLE="${1:-standby}"
cp /sdcard/Download/gd_loop.sh ~/gd_loop.sh && chmod +x ~/gd_loop.sh
if [ "$ROLE" = "active" ] && [ -f /sdcard/Download/inf_deps.sh ]; then
  bash /sdcard/Download/inf_deps.sh
fi
pkill -f "gd_daemon" 2>/dev/null || true
nohup bash -c "exec -a gd_daemon bash -c 'while true; do bash ~/gd_loop.sh $ROLE; sleep 90; done'" >/dev/null 2>&1 &
