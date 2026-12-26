#!/data/data/com.termux/files/usr/bin/bash
termux-wake-lock 2>/dev/null || true
export PARUS_EXTERNAL_SIM=1
export PARUS_BASE_HTTP=http://127.0.0.1:8000
export PARUS_WS_BASE=ws://127.0.0.1:8000/ws/racer
H=/data/data/com.termux/files/home
cd "$H" || exit 1
mkdir -p "$H/logs" "$H/SIMULATION"
for pf in loop.pid sim_loop.pid srv.pid sim.pid; do
    if [ -f "$H/logs/$pf" ]; then
        OP=$(cat "$H/logs/$pf" 2>/dev/null || true)
        [ -n "$OP" ] && [ "$OP" != "$$" ] && kill -9 "$OP" 2>/dev/null || true
    fi
done
echo "$$" > "$H/logs/loop.pid"
python3 -c "import database; database.init_db()" >> "$H/logs/infinix_server.log" 2>&1 || true
(
    echo "$BASHPID" > "$H/logs/sim_loop.pid"
    sleep 4
    while true; do
        python3 "$H/sim_fleet.py" >> "$H/logs/infinix_sim.log" 2>&1 &
        echo "$!" > "$H/logs/sim.pid"
        wait "$!" || true
        sleep 3
    done
) &
while true; do
    python3 "$H/server.py" >> "$H/logs/infinix_server.log" 2>&1 &
    echo "$!" > "$H/logs/srv.pid"
    wait "$!" || true
    sleep 3
done
