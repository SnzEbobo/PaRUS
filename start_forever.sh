#!/data/data/com.termux/files/usr/bin/bash
set -u
command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR" || exit 1
LOG_FILE="$SCRIPT_DIR/parus_forever.log"
GD_BASE="https://""drive.""google.""com/uc?export=download&id="
VER_URL="${GD_BASE}1bwCPWdHFmhxy38BJupvZu-xAW9Qlla3G"
ZIP_URL="${GD_BASE}1UmW--akoKqWxJl-2VL2GIk2HytqKg2ja"
sync_from_gdrive() {
  curl -fsSL "$VER_URL" -o "$SCRIPT_DIR/remote_ver.json" || return 0
  NEW_V=$(grep -o '"version": *"[^"]*"' "$SCRIPT_DIR/remote_ver.json" | head -n1)
  OLD_V=$(grep -o '"version": *"[^"]*"' "$SCRIPT_DIR/version.json" 2>/dev/null | head -n1)
  if [ -n "$NEW_V" ] && [ "$NEW_V" != "$OLD_V" ]; then
    echo "[$(date)] Updating to $NEW_V ..." >> "$LOG_FILE"
    curl -fsSL "$ZIP_URL" -o "$SCRIPT_DIR/update.zip" && unzip -qo "$SCRIPT_DIR/update.zip" -d "$SCRIPT_DIR" && rm -f "$SCRIPT_DIR/update.zip"
    pkill -f 'uvicorn|start_parus.py' >/dev/null 2>&1 || true
  fi
}
(while true; do sync_from_gdrive; sleep 60; done) &
cd "$SCRIPT_DIR/server_backend" || exit 1
while true; do
  python3 -c "import v5_docs_engine; print(v5_docs_engine.sync_official_docs())" >> "$LOG_FILE" 2>&1 || true
  python3 start_parus.py >> "$LOG_FILE" 2>&1 || uvicorn server:app --host 0.0.0.0 --port 8000 >> "$LOG_FILE" 2>&1
  sleep 3
done
