const map = L.map("map").setView([56.0850, 60.7500], 15);
const sat = L.tileLayer("https://server." + "https://arcgisonline.com{z}/{y}/{x}").addTo(map);
const osm = L.tileLayer("https://{s}.tile." + "openstreetmap.org/{z}/{x}/{y}.png");
let isSat = true;
function toggleLayer() { isSat ? (map.removeLayer(sat), osm.addTo(map)) : (map.removeLayer(osm), sat.addTo(map)); isSat = !isSat; }

const ws = new WebSocket("ws://" + location.host + "/ws/coach/coach_pc");
let mode = "live", replayData = {}, replayStep = 0, maxSteps = 0, playTimer = null, currentBoats = {};
let marks = { rc_boat: [56.0820, 60.7515], pin_end: [56.0820, 60.7485], mark_1: [56.0880, 60.7500], mark_2: [56.0825, 60.7500] };
let penalties = {}; // Штрафы ВФПС: OCS, DSQ, DNF
const markLayers = L.layerGroup().addTo(map), laylinesLayer = L.layerGroup().addTo(map);
const boatMarkers = {}, boatTracks = {}, colors = ["#38bdf8", "#f43f5e", "#a855f7", "#22c55e", "#eab308"];

function switchRoleView() {
    const r = document.getElementById("viewRole").value;
    document.querySelectorAll(".role-panel").forEach(el => el.style.display = "none");
    document.getElementById("panel-" + r).style.display = "block";
    renderBoats(currentBoats);
}

map.on("click", (e) => {
    const t = document.getElementById("placeTool");
    if (t && t.value !== "none") { marks[t.value] = [e.latlng.lat, e.latlng.lng]; syncCourse(); }
});

function calcBearing(p1, p2) {
    const f1 = p1[0]*Math.PI/180, f2 = p2[0]*Math.PI/180, dl = (p2[1]-p1[1])*Math.PI/180;
    return Math.round((Math.atan2(Math.sin(dl)*Math.cos(f2), Math.cos(f1)*Math.sin(f2)-Math.sin(f1)*Math.cos(f2)*Math.cos(dl))*180/Math.PI+360)%360);
}
function calcDist(p1, p2) {
    const R = 6371e3, f1 = p1[0]*Math.PI/180, f2 = p2[0]*Math.PI/180, df = (p2[0]-p1[0])*Math.PI/180, dl = (p2[1]-p1[1])*Math.PI/180;
    const a = Math.sin(df/2)**2 + Math.cos(f1)*Math.cos(f2)*Math.sin(dl/2)**2;
    return Math.round(R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1-a)));
}
function destPt(lat, lon, brng, dist) {
    const R = 6371e3, p1 = lat*Math.PI/180, l1 = lon*Math.PI/180, t = brng*Math.PI/180;
    const p2 = Math.asin(Math.sin(p1)*Math.cos(dist/R) + Math.cos(p1)*Math.sin(dist/R)*Math.cos(t));
    const l2 = l1 + Math.atan2(Math.sin(t)*Math.sin(dist/R)*Math.cos(p1), Math.cos(dist/R)-Math.sin(p1)*Math.sin(p2));
    return [p2*180/Math.PI, l2*180/Math.PI];
}

function syncCourse() {
    const wm = document.getElementById("windMode").value;
    let wd = parseInt(document.getElementById("windDir").value) || 180;
    if (wm === "auto" && marks.mark_1 && marks.mark_2) { wd = calcBearing(marks.mark_1, marks.mark_2); document.getElementById("windDir").value = wd; }
    document.getElementById("wind-status").innerText = "Ветер: " + wd + "° (" + (wm === "auto" ? "Авто: Знак 1 -> 2" : "Вручную") + ")";
    markLayers.clearLayers(); laylinesLayer.clearLayers();
    const names = { rc_boat: "Судно ГК", pin_end: "Старт. буй", mark_1: "Знак 1", mark_2: "Знак 2" };
    const cols = { rc_boat: "#fff", pin_end: "#f97316", mark_1: "#facc15", mark_2: "#38bdf8" };
    for (const [k, c] of Object.entries(marks)) {
        if (c) L.circleMarker(c, { radius: 8, color: "#000", fillColor: cols[k], fillOpacity: 1 }).addTo(markLayers).bindTooltip(names[k], { permanent: true });
    }
    if (marks.rc_boat && marks.pin_end) L.polyline([marks.rc_boat, marks.pin_end], { color: "#fff", weight: 3, dashArray: "4,6" }).addTo(markLayers);
    if (marks.mark_1) {
        // Зона 3 длин корпусов для Оптимиста (6.9 м) по Правилу 18 ППГ
        L.circle(marks.mark_1, { radius: 7, color: "#facc15", fillOpacity: 0.15, weight: 1 }).addTo(markLayers);
        L.polyline([marks.mark_1, destPt(marks.mark_1[0], marks.mark_1[1], (wd-45+360)%360, 700)], { color: "#ef4444", weight: 2, dashArray: "6,6" }).addTo(laylinesLayer);
        L.polyline([marks.mark_1, destPt(marks.mark_1[0], marks.mark_1[1], (wd+45)%360, 700)], { color: "#22c55e", weight: 2, dashArray: "6,6" }).addTo(laylinesLayer);
    }
    if (ws.readyState === 1) ws.send(JSON.stringify({ type: "update_course", marks: marks, wind_mode: wm, wind_dir: wd }));
}
syncCourse();

// Геометрический анализ ППГ 2025-2028 (аналог racingrules.ai)
function analyzeRRS() {
    const ids = Object.keys(currentBoats);
    const wd = parseInt(document.getElementById("windDir").value) || 180;
    if (ids.length < 1) return alert("Нет лодок на воде для анализа!");
    let lines = [];
    ids.forEach(id => {
        const b = currentBoats[id];
        const relWind = (b.cog - wd + 360) % 360;
        const tack = (relWind > 180) ? "Правый галс (Правило 10: дорога)" : "Левый галс (Правило 10: уступает)";
        const dm1 = marks.mark_1 ? calcDist([b.lat, b.lon], marks.mark_1) : 999;
        const zone = dm1 <= 7 ? " [В ЗОНЕ ЗНАКА 3 корп. - Правило 18!]" : "";
        lines.push(`<b>${id}</b>: ${tack}${zone}`);
    });
    if (ids.length >= 2) {
        const d12 = calcDist([currentBoats[ids[0]].lat, currentBoats[ids[0]].lon], [currentBoats[ids[1]].lat, currentBoats[ids[1]].lon]);
        lines.push(`<br>Дистанция между ${ids[0]} и ${ids[1]}: <b>${d12} м</b>`);
    }
    document.getElementById("rrs-report").innerHTML = lines.join("<br>");
}

// Экспорт официального протокола ВФПС (CSV для Excel / Sailwave)
function exportVFPS() {
    const ids = Object.keys(currentBoats);
    if (!ids.length) return alert("Нет данных для протокола!");
    const sorted = ids.sort((a, b) => calcDist([currentBoats[a].lat, currentBoats[a].lon], marks.mark_1) - calcDist([currentBoats[b].lat, currentBoats[b].lon], marks.mark_1));
    let csv = "\uFEFFМесто;Парус;Класс;Дистанция_до_Знака1_м;Статус_ВФПС;Очки\n";
    sorted.forEach((id, i) => {
        const st = penalties[id] || "OK";
        const pts = st === "OK" ? (i + 1) : (ids.length + 1);
        const dist = calcDist([currentBoats[id].lat, currentBoats[id].lon], marks.mark_1);
        csv += `${i + 1};${id};Оптимист;${dist};${st};${pts}\n`;
    });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8;" }));
    a.download = "Protocol_VFPS_PaRUS.csv";
    a.click();
}

function setPenalty(id, code) { penalties[id] = code; renderBoats(currentBoats); }
function requestTrack(id) { ws.send(JSON.stringify({ type: "request_full_track", target_id: id })); alert("Запрос отправлен: " + id); }

function renderBoats(boatsObj) {
    currentBoats = boatsObj;
    const role = document.getElementById("viewRole").value;
    const list = document.getElementById("boats-list"), ids = Object.keys(boatsObj);
    document.getElementById("boat-count").innerText = ids.length;
    list.innerHTML = ids.length ? "" : "Ожидание...";

    const rSel = document.getElementById("racerSelect");
    if (rSel && rSel.options.length !== ids.length) {
        rSel.innerHTML = ids.map(id => `<option value="${id}">${id}</option>`).join("");
    }
    if (role === "racer" && rSel && boatsObj[rSel.value]) {
        const rb = boatsObj[rSel.value];
        const dm1 = marks.mark_1 ? calcDist([rb.lat, rb.lon], marks.mark_1) : 0;
        document.getElementById("racer-hud").innerHTML = `SOG: ${rb.sog} узл. | COG: ${rb.cog}°<br>До знака: ${dm1} м | Крен: ${rb.heel}°`;
    }

    ids.forEach((id, idx) => {
        const b = boatsObj[id], pos = [b.lat, b.lon], col = colors[idx % colors.length], dm1 = marks.mark_1 ? calcDist(pos, marks.mark_1) : "-";
        if (!boatMarkers[id]) {
            boatMarkers[id] = L.circleMarker(pos, { radius: 7, color: "#fff", fillColor: col, fillOpacity: 1 }).addTo(map).bindTooltip(id, { permanent: true });
            boatTracks[id] = L.polyline([pos], { color: col, weight: 3 }).addTo(map);
        } else { boatMarkers[id].setLatLng(pos); if (mode === "live") boatTracks[id].addLatLng(pos); }

        let extraBtn = "";
        if (role === "judge") {
            extraBtn = `<div style="margin-top:6px;">Штраф ВФПС: <b>${penalties[id] || "НЕТ"}</b> | <a href="#" style="color:#f87171" onclick="setPenalty('${id}','OCS')">OCS</a> · <a href="#" style="color:#f87171" onclick="setPenalty('${id}','DSQ')">DSQ</a> · <a href="#" style="color:#4ade80" onclick="setPenalty('${id}','OK')">Сброс</a></div>`;
        } else if (mode === "live") {
            extraBtn = `<button class="btn-red" onclick="requestTrack('${id}')">Скачать трек</button>`;
        }
        list.innerHTML += `<div class="boat-card" style="border-left-color:${col}"><b>${id}</b><br>SOG: ${b.sog} узл. | COG: ${b.cog}°<br>До Знака 1: <b>${dm1} м</b> | Крен: ${b.heel}°${extraBtn}</div>`;
    });
}
ws.onmessage = (e) => { if (mode === "live") { const m = JSON.parse(e.data); if (m.type === "state_update") renderBoats(m.data.boats); } };

async function loadReplayTracks() {
    const res = await fetch("/api/tracks"); replayData = await res.json();
    const ids = Object.keys(replayData); if (!ids.length) return alert("Нет треков!");
    mode = "replay"; clearMapBoats(); maxSteps = Math.max(...ids.map(i => replayData[i].length));
    document.getElementById("timeline").max = maxSteps - 1; replayStep = 0;
    ids.forEach((id, idx) => { boatTracks[id] = L.polyline(replayData[id].map(p => [p.lat, p.lon]), { color: colors[idx % colors.length], weight: 3, opacity: 0.6 }).addTo(map); });
    seekReplay(0);
}
function seekReplay(s) {
    replayStep = parseInt(s); document.getElementById("timeline").value = replayStep;
    document.getElementById("time-label").innerText = `Кадр ${replayStep + 1}/${maxSteps}`;
    const snap = {}; for (const [id, tr] of Object.entries(replayData)) { if (tr[replayStep]) snap[id] = tr[replayStep]; }
    renderBoats(snap);
}
function togglePlay() {
    if (playTimer) { clearInterval(playTimer); playTimer = null; document.getElementById("playBtn").innerText = "Старт Replay"; }
    else { document.getElementById("playBtn").innerText = "Пауза"; playTimer = setInterval(() => { replayStep < maxSteps - 1 ? seekReplay(replayStep + 1) : togglePlay(); }, 300); }
}
function clearMapBoats() { Object.values(boatMarkers).forEach(m => map.removeLayer(m)); Object.values(boatTracks).forEach(t => map.removeLayer(t)); for (let k in boatMarkers) delete boatMarkers[k]; for (let k in boatTracks) delete boatTracks[k]; }
function switchToLive() { if (playTimer) togglePlay(); mode = "live"; clearMapBoats(); document.getElementById("boats-list").innerHTML = "Ожидание..."; }