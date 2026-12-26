#!/data/data/com.termux/files/usr/bin/bash
[ -f ~/.parus_tg.env ] && . ~/.parus_tg.env
notify() { [ -n "$TG_TOKEN" ] && [ -n "$TG_CHAT" ] && curl -sf --max-time 5 -X POST "https://telegram.org{TG_TOKEN}/sendMessage" -d "chat_id=${TG_CHAT}" --data-urlencode "text=PaRUS Infinix: $1" >/dev/null 2>&1 || true; }
command -v termux-wake-lock >/dev/null && termux-wake-lock || true
cf_wait=0; cf_fails=0; last_url=""
while true; do
  [ -f /sdcard/Download/parus_server.log ] && [ $(wc -c < /sdcard/Download/parus_server.log) -gt 5242880 ] && : > /sdcard/Download/parus_server.log
  if ! curl -sf --max-time 3 http://127.0.0 >/dev/null 2>&1; then
    pkill -9 -f "[p]ython server.py" 2>/dev/null || true
    cd ~/.parus_fast/server_backend && nohup nice -n -5 python server.py >> /sdcard/Download/parus_server.log 2>&1 &
    notify "server.py перезапущен"
  fi
  if [ "$cf_fails" -lt 2 ] && ! pgrep -f "[c]loudflared tunnel" >/dev/null 2>&1; then
    : > /sdcard/Download/infinix_cf.log; cf_wait=0
    nohup cloudflared tunnel --no-autoupdate --protocol http2 --url http://127.0.0.1:8000 > /sdcard/Download/infinix_cf.log 2>&1 &
  elif [ "$cf_fails" -ge 2 ] && ! pgrep -f "[l]ocalhost.run" >/dev/null 2>&1; then
    nohup ssh -o StrictHostKeyChecking=no -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=3 -T -R 80:127.0.0.1:8000 nokey@localhost.run > /sdcard/Download/infinix_tunnel.log 2>&1 &
  fi
  cur_url=$(grep -Eo "https://[a-zA-Z0-9-]+\.trycloudflare\.com|https://[a-zA-Z0-9.-]+\.lhr\.life" /sdcard/Download/infinix_cf.log /sdcard/Download/infinix_tunnel.log 2>/dev/null | tail -n 1)
  if [ -n "$cur_url" ] && [ "$cur_url" != "$last_url" ]; then last_url="$cur_url"; notify "URL: $cur_url"; fi
  sleep 15
done
