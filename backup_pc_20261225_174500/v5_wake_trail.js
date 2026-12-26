(function () {
    const wakes = {}, pts = {}, lastStage = {};
    let lastRace = null;
    const legKey = stg => !stg ? "LEG1" : (stg.startsWith("PRESTART") ? "PRE" : (stg.startsWith("LEG1") ? "LEG1" : (stg.startsWith("LEG2") ? "LEG2" : (stg === "LEG3_FINISH" ? "LEG3" : "FIN"))));
    const modeCol = { BACKING: "#f97316", IRONS: "#ef4444", EASED: "#fde047", TRIMMED: "#7dd3fc" };
    
    function updateRrsBanner(st) {
        let el = document.getElementById("rrs-live-banner");
        if (!el) {
            el = document.createElement("div");
            el.id = "rrs-live-banner";
            el.style.cssText = "position:fixed;top:56px;left:50%;transform:translateX(-50%);z-index:1100;background:rgba(9,13,22,0.86);border:1px solid #38bdf8;color:#fde047;padding:3px 12px;border-radius:999px;font-size:11px;font-weight:800;pointer-events:none;";
            document.body.appendChild(el);
        }
        const boats = Object.values((st && st.boats) || {}).filter(b => b.telemetry && b.telemetry.lat);
        const marks = Object.values((st && st.race && st.race.marks) || {}).filter(m => m && m.lat);
        const dm = (a, b) => Math.hypot((a.lat - b.lat) * 111132, (a.lon - b.lon) * 111320 * Math.cos(a.lat * Math.PI / 180));
        let txt = "";
        for (let i = 0; i < boats.length && !txt; i++) {
            for (let j = i + 1; j < boats.length; j++) {
                const a = boats[i], b = boats[j];
                if (dm(a.telemetry, b.telemetry) > 14) continue;
                const inZone = marks.some(mk => dm(a.telemetry, mk) <= 6.93 && dm(b.telemetry, mk) <= 6.93);
                if (inZone) { txt = `Пр. 18.2 · Зона 3×LOA: ${a.sail_number} ↔ ${b.sail_number}`; break; }
                const diffTack = (Number(a.telemetry.twa || 0) >= 0) !== (Number(b.telemetry.twa || 0) >= 0);
                txt = diffTack ? `Пр. 10 · Разные галсы: ${a.sail_number} ↔ ${b.sail_number}` : `Пр. 11 · Один галс (связанность): ${a.sail_number} ↔ ${b.sail_number}`;
                break;
            }
        }
        el.textContent = txt;
        el.style.display = txt ? "block" : "none";
    }

    setInterval(async () => {
        try {
            const st = window.lastState || await (await fetch("/api/race/state", { cache: "no-store" })).json();
            updateRrsBanner(st);
            if (!window.map || !window.L) return;
            const curRace = st.race?.race_number ?? null;
            if (lastRace !== null && curRace !== lastRace) {
                Object.keys(pts).forEach(k => { pts[k] = []; if (wakes[k]) wakes[k].setLatLngs([]); });
            }
            lastRace = curRace;
            Object.values(st.boats || {}).forEach(raw => {
                const t = raw.telemetry || raw, id = raw.sail_number || raw.client_id;
                const lat = Number(t.lat), lon = Number(t.lon), lk = legKey(t.stage);
                if (!id || !lat || !lon) return;
                if (!pts[id] || (lastStage[id] && lastStage[id] !== lk)) pts[id] = [[lat, lon]];
                lastStage[id] = lk;
                const arr = pts[id], prev = arr[arr.length - 1];
                if (!prev || Math.hypot(lat - prev[0], lon - prev[1]) > 0.000008) arr.push([lat, lon]);
                if (arr.length > 140) arr.shift();
                const col = modeCol[t.sail_mode] || "#7dd3fc";
                if (!wakes[id]) wakes[id] = L.polyline(arr, { color: col, weight: 1.3, opacity: 0.85 }).addTo(window.map);
                else { wakes[id].setLatLngs(arr); wakes[id].setStyle({ color: col }); }
            });
        } catch (e) {}
    }, 450);
})();
