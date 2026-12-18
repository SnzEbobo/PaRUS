window.activeRegattaId = 1;
window.WS_PROTO = location.protocol === "https:" ? "wss:" : "ws:";
window.CID = "DIRECTOR_" + Math.floor(1000 + Math.random() * 9000);
window.ws = null;
window.lastState = null;
window.autoCentered = false;
window.isDraggingMark = false;
window.classFilter = {};
window.classCollapsed = {};

window.COLORS = {
    "Оптимист": "#38bdf8", "Кадет": "#84cc16", "Луч": "#22c55e",
    "420": "#3b82f6", "49er": "#f97316", "Микро": "#a855f7"
};

window.map = L.map('map', { preferCanvas: true, maxZoom: 22, zoomControl: true }).setView([56.0902, 60.7302], 16);
window.satUrl = ["https://arcgisonline.com", "ArcGIS", "rest", "services", "World_Imagery", "MapServer", "tile", "{z}", "{y}", "{x}"].join("/");
window.tileSat = L.tileLayer(window.satUrl, { maxNativeZoom: 19, maxZoom: 22, opacity: 0.55 }).addTo(window.map);
window.drawLayer = L.layerGroup().addTo(window.map);

window.updateSatLayer = function () {
    const on = document.getElementById("chk-sat").checked;
    const op = Number(document.getElementById("sat-opacity").value || 55) / 100;
    if (on) {
        if (!window.map.hasLayer(window.tileSat)) window.tileSat.addTo(window.map);
        window.tileSat.setOpacity(op);
    } else if (window.map.hasLayer(window.tileSat)) {
        window.map.removeLayer(window.tileSat);
    }
};

window.toggleAcc = function (id) { const el = document.getElementById(id); if (el) el.classList.toggle("collapsed"); };
window.toggleLayersDrawer = function () { document.getElementById("layers-drawer").classList.toggle("hidden"); };
window.centerCourse = function () {
    const m = (window.lastState && window.lastState.race && window.lastState.race.marks) || {};
    if (m.mark_1 && m.rc_boat) window.map.setView([(Number(m.mark_1.lat) + Number(m.rc_boat.lat)) / 2, (Number(m.mark_1.lon) + Number(m.rc_boat.lon)) / 2], 16);
    else window.map.setView([56.0902, 60.7302], 16);
};

window.apiJson = async function (url, opts) {
    const o = opts || {};
    const res = await fetch(url, { method: o.method || "GET", headers: { "Content-Type": "application/json" }, body: o.body });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
};
window.cmd = function (action, value = null) { return window.apiJson("/api/race/command", { method: "POST", body: JSON.stringify({ action, value }) }); };
window.startTimer = function (sec) { window.cmd("START_TIMER", { seconds: sec, prep_flag: document.getElementById("prep-flag").value }); };
window.sendWind = function () {
    window.cmd("SET_WIND", { mode: "MANUAL", dir: Number(document.getElementById("w-dir").value || 0), speed: Number(document.getElementById("w-spd").value || 12) });
};
window.toggleRegatta = async function () {
    const run = window.lastState && window.lastState.race && window.lastState.race.is_running;
    if (run) await window.apiJson("/api/regatta/stop", { method: "POST" });
    else await window.apiJson("/api/regatta/start", { method: "POST", body: JSON.stringify({ regatta_id: (window.lastState && window.lastState.race && window.lastState.race.active_regatta_id) || 1 }) });
};

window.calcApparentWind = function (tws, twdDeg, sogKts, cogDeg) {
    const twaRad = (((cogDeg - twdDeg + 540) % 360) - 180) * Math.PI / 180;
    const aws = Math.sqrt(Math.max(0.1, tws * tws + sogKts * sogKts + 2 * tws * sogKts * Math.cos(twaRad)));
    const cosAwa = Math.max(-1, Math.min(1, (tws * Math.cos(twaRad) + sogKts) / aws));
    return { aws, awaDeg: (Math.acos(cosAwa) * 180 / Math.PI) * (twaRad >= 0 ? 1 : -1) };
};

const wCanvas = document.getElementById("wind-canvas");
const wCtx = wCanvas.getContext("2d");
const particles = Array.from({ length: 130 }, () => ({ x: Math.random() * 1600, y: Math.random() * 900, age: Math.random() * 60 }));
function animateWind() {
    if (wCanvas.width !== wCanvas.offsetWidth || wCanvas.height !== wCanvas.offsetHeight) { wCanvas.width = wCanvas.offsetWidth; wCanvas.height = wCanvas.offsetHeight; }
    wCtx.clearRect(0, 0, wCanvas.width, wCanvas.height);
    const chk = document.getElementById("chk-windflow");
    if (chk && chk.checked && window.lastState && window.lastState.race) {
        const twd = Number(window.lastState.race.wind_dir_deg || 0);
        const tws = Number(window.lastState.race.wind_speed_kts || 10);
        const flowRad = ((twd + 180) % 360) * Math.PI / 180;
        const tNow = Date.now() * 0.001;
        particles.forEach(p => {
            const gust = Math.sin(p.x * 0.004 + tNow) * Math.cos(p.y * 0.004 - tNow * 0.7);
            const ang = flowRad + gust * 0.14;
            const spd = (1.2 + tws * 0.15) * (1 + gust * 0.25);
            const nx = p.x + Math.sin(ang) * spd * 3;
            const ny = p.y - Math.cos(ang) * spd * 3;
            wCtx.beginPath(); wCtx.moveTo(p.x, p.y); wCtx.lineTo(nx, ny);
            wCtx.strokeStyle = gust > 0.35 ? "rgba(56, 189, 248, 0.45)" : "rgba(148, 163, 184, 0.22)";
            wCtx.lineWidth = gust > 0.35 ? 1.8 : 1.1; wCtx.stroke();
            p.x = nx; p.y = ny; p.age++;
            if (p.age > 65 || p.x < 0 || p.x > wCanvas.width || p.y < 0 || p.y > wCanvas.height) { p.x = Math.random() * wCanvas.width; p.y = Math.random() * wCanvas.height; p.age = 0; }
        });
    }
    requestAnimationFrame(animateWind);
}
requestAnimationFrame(animateWind);
window.connectWS = function () {
    window.ws = new WebSocket(window.WS_PROTO + "//" + location.host + "/ws/judge/" + window.CID);
    window.ws.onopen = () => document.getElementById("ws-dot").classList.add("on");
    window.ws.onclose = () => { document.getElementById("ws-dot").classList.remove("on"); setTimeout(window.connectWS, 2000); };
    window.ws.onmessage = (e) => {
        window.lastState = JSON.parse(e.data); if (window.lastState && window.lastState.race && window.lastState.race.active_regatta_id) window.activeRegattaId = window.lastState.race.active_regatta_id;
        if (window.lastState.type === "STATE_UPDATE") {
            if (!window.autoCentered) { window.centerCourse(); window.autoCentered = true; }
            window.syncHeader();
            window.renderSidebar();
            if (!window.isDraggingMark) window.redraw();
        }
    };
};

window.syncHeader = function () {
    const r = window.lastState.race || {};
    const boats = Object.values(window.lastState.boats || {});
    document.getElementById("fleet-count").textContent = "Флот: " + boats.length;
    const btn = document.getElementById("btn-regatta");
    btn.textContent = r.is_running ? "⏹ Стоп" : "▶ Старт";
    btn.className = r.is_running ? "btn btn-red btn-sm" : "btn btn-green btn-sm";
};

setInterval(() => {
    const el = document.getElementById("race-timer");
    const ts = Number((window.lastState && window.lastState.race && window.lastState.race.start_timestamp) || 0);
    if (!ts) { el.textContent = "03:00"; return; }
    const diff = Math.round(ts - Date.now() / 1000);
    const abs = Math.abs(diff);
    el.textContent = (diff > 0 ? "-" : "+") + String(Math.floor(abs / 60)).padStart(2, "0") + ":" + String(abs % 60).padStart(2, "0");
    el.style.color = diff > 0 ? "#fde047" : "#4ade80";
}, 250);

window.renderSidebar = function () {
    const boats = Object.values((window.lastState && window.lastState.boats) || {});
    const classes = [...new Set(boats.map(b => b.boat_class || "Оптимист"))];
    const fBox = document.getElementById("class-filters");
    if (fBox.dataset.cnt !== String(classes.length)) {
        fBox.dataset.cnt = String(classes.length);
        fBox.innerHTML = "";
        classes.forEach(c => {
            if (window.classFilter[c] === undefined) window.classFilter[c] = true;
            const chip = document.createElement("div");
            chip.className = "cls-chip" + (window.classFilter[c] ? " active" : "");
            chip.innerHTML = `<span style="color:${window.COLORS[c] || "#38bdf8"}">●</span> ${c}`;
            chip.onclick = () => { window.classFilter[c] = !window.classFilter[c]; chip.classList.toggle("active", window.classFilter[c]); window.redraw(); window.renderSidebar(); };
            fBox.appendChild(chip);
        });
    }

    const lb = document.getElementById("leaderboard");
    const sortMode = document.getElementById("lb-sort").value;
    const activeClasses = classes.filter(c => window.classFilter[c] !== false);
    if (!activeClasses.length) { lb.textContent = "Ожидание яхт..."; return; }

    lb.innerHTML = activeClasses.map(cls => {
        const list = boats.filter(b => (b.boat_class || "Оптимист") === cls);
        list.sort((a, b) => {
            const ta = a.telemetry || {}, tb = b.telemetry || {};
            if (sortMode === "SOG") return Number(tb.sog || 0) - Number(ta.sog || 0);
            if (sortMode === "VPP") return Number(tb.polar_eff_pct || 0) - Number(ta.polar_eff_pct || 0);
            return Number(ta.dist_m1_m || 9999) - Number(tb.dist_m1_m || 9999);
        });
        const isCol = Boolean(window.classCollapsed[cls]);
        const rows = list.map((b, idx) => {
            const t = b.telemetry || {};
            const kmh = (Number(t.sog || 0) * 1.852).toFixed(1);
            const eff = t.polar_eff_pct ? `${t.polar_eff_pct}%` : "-";
            return `<div class="lb-row ${b.auto_ocs_flag ? "ocs" : ""}"><span><b style="color:${window.COLORS[cls] || "#fff"}">#${idx + 1}</b> ${b.sail_number}</span><span class="lb-meta">${kmh} км/ч · ${eff}</span></div>`;
        }).join("");
        return `<div class="cls-group"><div class="cls-group-hdr" onclick="window.toggleClassGroup('${cls}')"><span style="color:${window.COLORS[cls] || "#38bdf8"}">● ${cls} (${list.length})</span><span>${isCol ? "▸" : "▾"}</span></div><div class="cls-group-list ${isCol ? "collapsed" : ""}">${rows}</div></div>`;
    }).join("");
};

window.toggleClassGroup = function (cls) { window.classCollapsed[cls] = !window.classCollapsed[cls]; window.renderSidebar(); };

window.destLL = function (lat, lon, brng, dist) {
    const R = 6371000, p1 = lat * Math.PI / 180, l1 = lon * Math.PI / 180, t = brng * Math.PI / 180;
    const p2 = Math.asin(Math.sin(p1) * Math.cos(dist / R) + Math.cos(p1) * Math.sin(dist / R) * Math.cos(t));
    const l2 = l1 + Math.atan2(Math.sin(t) * Math.sin(dist / R) * Math.cos(p1), Math.cos(dist / R) - Math.sin(p1) * Math.sin(p2));
    return [p2 * 180 / Math.PI, l2 * 180 / Math.PI];
};

window.redraw = function () {
    if (!window.lastState) return;
    window.drawLayer.clearLayers();
    const r = window.lastState.race || {};
    const m = r.marks || {};
    const wDir = Number(r.wind_dir_deg || 0);
    const wSpd = Number(r.wind_speed_kts || 10);

    if (document.getElementById("chk-boundary").checked && Array.isArray(r.boundary) && r.boundary.length >= 3) {
        L.polygon(r.boundary, { color: "#00f5d4", weight: 2.5, dashArray: "8,6", fillColor: "#00f5d4", fillOpacity: 0.03 }).addTo(window.drawLayer);
    }
    if (m.rc_boat && m.start_pin) L.polyline([[m.rc_boat.lat, m.rc_boat.lon], [m.start_pin.lat, m.start_pin.lon]], { color: "#00f5d4", weight: 4 }).addTo(window.drawLayer);
    if (m.finish_rc && m.finish_pin) L.polyline([[m.finish_rc.lat, m.finish_rc.lon], [m.finish_pin.lat, m.finish_pin.lon]], { color: "#ffffff", weight: 4, dashArray: "8,8" }).addTo(window.drawLayer);

    if (document.getElementById("chk-laylines").checked && m.mark_1) {
        const p1 = [m.mark_1.lat, m.mark_1.lon];
        L.polyline([p1, window.destLL(p1[0], p1[1], (wDir + 135) % 360, 450)], { color: "#ef4444", weight: 1.8, dashArray: "6,6" }).addTo(window.drawLayer);
        L.polyline([p1, window.destLL(p1[0], p1[1], (wDir + 225) % 360, 450)], { color: "#22c55e", weight: 1.8, dashArray: "6,6" }).addTo(window.drawLayer);
    }

    Object.entries(m).forEach(([k, pt]) => {
        if (!pt || !pt.lat) return;
        const isRc = k.includes("rc");
        const col = k.includes("start") ? "#ef4444" : (k.includes("finish") ? "#3b82f6" : "#f59e0b");
        const html = isRc
            ? `<div style="background:#0f172a;border:2px solid #38bdf8;color:#38bdf8;padding:2px 6px;border-radius:4px;font-size:10px;font-weight:900;white-space:nowrap;cursor:grab;">🚤 ${pt.name || k}</div>`
            : `<div style="display:flex;flex-direction:column;align-items:center;cursor:grab;"><div style="width:14px;height:14px;border-radius:50%;background:${col};border:2px solid #fff;box-shadow:0 0 8px ${col};"></div><span style="background:rgba(0,0,0,0.85);color:#fff;font-size:9px;padding:0 4px;border-radius:3px;margin-top:2px;white-space:nowrap;">${pt.name || k}</span></div>`;
        const mk = L.marker([pt.lat, pt.lon], { draggable: true, icon: L.divIcon({ className: "", html, iconSize: new Array(60, 26), iconAnchor: new Array(30, 13) }) }).addTo(window.drawLayer);
        mk.on("dragstart", () => { window.isDraggingMark = true; });
        mk.on("dragend", async (ev) => {
            const p = ev.target.getLatLng();
            await window.cmd("UPDATE_MARK", { key: k, lat: Number(p.lat.toFixed(6)), lon: Number(p.lng.toFixed(6)) });
            setTimeout(() => { window.isDraggingMark = false; }, 600);
        });
        if (document.getElementById("chk-zones").checked && k.startsWith("mark_")) L.circle([pt.lat, pt.lon], { radius: 7, color: "#fde047", weight: 1.5, fillOpacity: 0.1 }).addTo(window.drawLayer);
    });

    const showTrails = document.getElementById("chk-trails").checked;
    const showLabels = document.getElementById("chk-labels").checked;
    Object.values(window.lastState.boats || {}).forEach(b => {
        if (window.classFilter[b.boat_class || "Оптимист"] === false) return;
        const t = b.telemetry || {};
        if (!t.lat || !t.lon) return;
        const col = b.auto_ocs_flag ? "#ef4444" : (window.COLORS[b.boat_class] || "#38bdf8");
        const trail = (window.lastState.trails || {})[b.client_id];
        if (showTrails && trail && trail.length > 1) L.polyline(trail, { color: col, weight: 2, opacity: 0.45 }).addTo(window.drawLayer);
        const cog = Number(t.cog || 0), sog = Number(t.sog || 0);
        const app = window.calcApparentWind(wSpd, wDir, sog, cog);
        const sailAng = Math.max(-65, Math.min(65, app.awaDeg * 0.65));
        const lbl = showLabels ? `<div style="position:absolute;left:22px;top:-4px;background:rgba(9,13,22,0.85);border:1px solid ${col};color:#fff;font-size:9px;font-weight:800;padding:0 4px;border-radius:3px;white-space:nowrap;">${b.sail_number}</div>` : "";
        const boatHtml = `<div style="position:relative;width:24px;height:24px;"><svg width="24" height="24" viewBox="-15 -15 30 30"><g transform="rotate(${cog})"><path d="M 0,-13 C 6,-6 6,5 4,12 L -4,12 C -6,5 -6,-6 0,-13 Z" fill="${col}" stroke="#fff" stroke-width="1.2"/><path d="M 0,-5 Q ${sailAng > 0 ? 9 : -9},3 ${sailAng > 0 ? 7 : -7},11" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/></g></svg>${lbl}</div>`;
        L.marker([t.lat, t.lon], { icon: L.divIcon({ className: "", html: boatHtml, iconSize: new Array(24, 24), iconAnchor: new Array(12, 12) }) }).addTo(window.drawLayer);
    });
};

window.closeV5Modal = function () {
    document.getElementById("v5-modal-overlay").classList.add("hidden");
};

window.openRoleZone = function (zone) {
    document.getElementById("v5-modal-overlay").classList.remove("hidden");
    if (typeof openV5OfficeModal === "function") {
        openV5OfficeModal(zone);
    }
};

window.openSlesarka = function () {
    document.getElementById("v5-modal-overlay").classList.remove("hidden");
    if (typeof openV5SlesarkaModal === "function") {
        openV5SlesarkaModal();
    }
};

window.openPins = function () {
    const pins = (window.lastState && window.lastState.race && window.lastState.race.pins) || {};
    const lines = Object.entries(pins).map(function (pair) {
        return pair[0] + ": " + pair[1];
    }).join("\n");
    document.getElementById("v5-modal-tabs").textContent = "Суточные PIN-коды";
    const bodyEl = document.getElementById("v5-modal-body");
    bodyEl.style.whiteSpace = "pre-wrap";
    bodyEl.style.fontSize = "16px";
    bodyEl.textContent = lines || "Нет активных PIN-кодов";
    document.getElementById("v5-modal-overlay").classList.remove("hidden");
};

window.toggleSim = async function () {
    const btn = document.getElementById("btn-sim");
    const res = await window.apiJson("/api/v5/sim/toggle_live", { method: "POST" });
    if (btn) {
        btn.textContent = res.running ? "⏹ Стоп Симуляции" : "⚡ Симуляция";
        btn.className = res.running ? "btn btn-red btn-sm" : "btn btn-blue btn-sm";
    }
};

setInterval(function () {
    if (!window.lastState || !window.lastState.race) return;
    const d = Number(window.lastState.race.wind_dir_deg || 0);
    const s = Number(window.lastState.race.wind_speed_kts || 12).toFixed(1);
    const arrow = document.getElementById("wind-arrow-g");
    const lbl = document.getElementById("wind-hud-val");
    if (arrow) arrow.setAttribute("transform", "rotate(" + d + ")");
    if (lbl) lbl.textContent = String(d).padStart(3, "0") + "° · " + s + " уз";
    const oldBar = document.getElementById("v5-broadcast-bar");
    if (oldBar) oldBar.remove();
}, 400);
window.connectWS();



