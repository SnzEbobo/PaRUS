window._boatMetricMap = {};
window.calcBoatMetric = function (b, idx, list) {
    const mAll = (window.lastState && window.lastState.race && window.lastState.race.marks) || {};
    const distM = (a, c) => (!a || !c || !a.lat || !c.lat) ? 0 : Math.hypot((a.lat - c.lat) * 111132, (a.lon - c.lon) * 111320 * Math.cos(a.lat * Math.PI / 180));
    const midPt = (p, q) => (p && q) ? { lat: (Number(p.lat) + Number(q.lat)) / 2, lon: (Number(p.lon) + Number(q.lon)) / 2 } : null;
    const t = b.telemetry || {}, stg = String(t.stage || "LEG1_BEAT");
    const targ = stg === "PRESTART" ? midPt(mAll.start_pin, mAll.rc_boat) : (stg.startsWith("LEG2") ? mAll.mark_2 : (stg === "LEG3_FINISH" ? midPt(mAll.finish_pin, mAll.finish_rc) : mAll.mark_1));
    const tLbl = stg === "PRESTART" ? "старт" : (stg === "LEG3_FINISH" ? "финиш" : (stg.startsWith("LEG2") ? "Зн.2" : "Зн.1"));
    const kmh = `${(Number(t.sog || 0) * 1.852).toFixed(1)} км/ч`;
    const twa = Math.abs(Number(t.twa ?? t.twa_deg ?? 45));
    const opt = twa < 95 ? 45.0 : 155.0;
    const twaCol = Math.abs(twa - opt) <= 4.5 ? "#4ade80" : "#f87171";
    let gapTxt = `${Math.round(distM(t, targ))} м ${tLbl}`;
    if (idx > 0 && list && list[idx - 1]) {
        const ahead = list[idx - 1].telemetry || {};
        gapTxt = `${Math.round(distM(t, ahead))} м`;
    }
    const html = `${kmh} · <span style="color:${twaCol};">${Math.round(twa)}°</span> · ${gapTxt}`;
    window._boatMetricMap[b.client_id] = html;
    return html;
};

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
    const pts = new Array();
    const m = (window.lastState && window.lastState.race && window.lastState.race.marks) || {};
    Object.values(m).forEach(pt => { if (pt && pt.lat && pt.lon) pts.push(new Array(Number(pt.lat), Number(pt.lon))); });
    Object.values((window.lastState && window.lastState.boats) || {}).forEach(b => {
        const t = b.telemetry || {};
        if (t.lat && t.lon) pts.push(new Array(Number(t.lat), Number(t.lon)));
    });
    if (pts.length >= 2) {
        window.map.fitBounds(L.latLngBounds(pts), { paddingTopLeft: new Array(310, 72), paddingBottomRight: new Array(110, 90), maxZoom: 20, animate: true });
    } else {
        window.map.setView(new Array(56.0890, 60.7302), 18);
    }
    if (window.syncBoatZoomScale) setTimeout(window.syncBoatZoomScale, 220);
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
            if (sortMode === "HEEL") return Math.abs(Number(tb.heel || 0)) - Math.abs(Number(ta.heel || 0));
            return Number(ta.dist_m1_m || 9999) - Number(tb.dist_m1_m || 9999);
        });
        const isCol = Boolean(window.classCollapsed[cls]);
        const mAll = (window.lastState && window.lastState.race && window.lastState.race.marks) || {};
        const distM = (a, b) => (!a || !b || !a.lat || !b.lat) ? 0 : Math.hypot((a.lat - b.lat) * 111132, (a.lon - b.lon) * 111320 * Math.cos(a.lat * Math.PI / 180));
        const midPt = (p, q) => (p && q) ? { lat: (Number(p.lat) + Number(q.lat)) / 2, lon: (Number(p.lon) + Number(q.lon)) / 2 } : null;
        const rows = list.map((b, idx) => {
            const t = b.telemetry || {}, stg = String(t.stage || "LEG1_BEAT");
            const targ = stg === "PRESTART" ? midPt(mAll.start_pin, mAll.rc_boat) : (stg.startsWith("LEG2") ? mAll.mark_2 : (stg === "LEG3_FINISH" ? midPt(mAll.finish_pin, mAll.finish_rc) : mAll.mark_1));
            const lbl = stg === "PRESTART" ? "до старта" : (stg === "LEG3_FINISH" ? "до финиша" : (stg.startsWith("LEG2") ? "до Зн.2" : "до Зн.1"));
            let metric = `${Math.round(distM(t, targ))} м ${lbl}`;
            if (idx > 0) {
                const ref = sortMode === "LEAD" ? (list[0].telemetry || {}) : (list[idx - 1].telemetry || {});
                metric = `+${Math.round(distM(t, ref))} м ${sortMode === "LEAD" ? "от 1-й" : "до #" + idx}`;
            }
            if (sortMode === "SOG") metric = `${(Number(t.sog || 0) * 1.852).toFixed(1)} км/ч`;
            return `<div class="lb-row ${b.auto_ocs_flag ? "ocs" : ""}"><span><b style="color:${window.COLORS[cls] || "#fff"}">#${idx + 1}</b> ${b.sail_number}</span><span class="lb-meta">${window.calcBoatMetric(b, idx, list, sortMode)}</span></div>`;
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
    window._placedLabelBoxes = [];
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
        if (document.getElementById("chk-zones").checked && k.startsWith("mark_")) {
            const busy = Object.values(window.lastState.boats || {}).some(bt => bt.telemetry && bt.telemetry.lat && Math.hypot((bt.telemetry.lat - pt.lat) * 111132, (bt.telemetry.lon - pt.lon) * 111320 * Math.cos(pt.lat * Math.PI / 180)) <= 6.93);
            L.circle([pt.lat, pt.lon], { radius: 6.93, color: busy ? "#4ade80" : "#fde047", weight: busy ? 2.4 : 1.5, fillColor: busy ? "#22c55e" : "#fde047", fillOpacity: busy ? 0.22 : 0.08 }).addTo(window.drawLayer);
        }
    });

    const showTrails = document.getElementById("chk-trails").checked;
    const showLabels = document.getElementById("chk-labels").checked;
    Object.values(window.lastState.boats || {}).forEach(b => {
        if (window.classFilter[b.boat_class || "Оптимист"] === false) return;
        const t = b.telemetry || {};
        if (!t.lat || !t.lon) return;
        const col = b.auto_ocs_flag ? "#ef4444" : (window.COLORS[b.boat_class] || "#38bdf8");
        const trail = (window.lastState.trails || {})[b.client_id];
        
        const cog = Number(t.cog || 0), sog = Number(t.sog || 0);
        const app = window.calcApparentWind(wSpd, wDir, sog, cog);
        const sailAng = Math.max(-65, Math.min(65, app.awaDeg * 0.65));
        const bIdx = (window._placedLabelBoxes || []).length;
        window._placedLabelBoxes = window._placedLabelBoxes || [];
        const ptPx = window.map.latLngToContainerPoint([t.lat, t.lon]);
        let dy = -6;
        for (const bx of window._placedLabelBoxes) {
            if (Math.abs(bx.x - ptPx.x) < 118 && Math.abs((bx.y) - (ptPx.y + dy)) < 15) dy += 15;
        }
        window._placedLabelBoxes.push({ x: ptPx.x, y: ptPx.y + dy });
        const metricHtml = window._boatMetricMap[b.client_id] || `${(sog * 1.852).toFixed(1)} км/ч`;
        const lbl = showLabels ? `<div style="position:absolute;left:18px;top:${dy}px;background:rgba(9,13,22,0.86);border:1px solid ${col};color:#f8fafc;font-size:8.5px;font-weight:800;padding:0 4px;border-radius:3px;white-space:nowrap;pointer-events:none;line-height:1.25;">${metricHtml}</div>` : "";
        const boatHtml = `<div style="position:relative;width:24px;height:24px;"><svg width="24" height="24" viewBox="-15 -15 30 30"><g transform="rotate(${cog})"><polygon points="-3,10 3,10 11,44 -11,44" fill="rgba(226,232,240,0.13)"/><path d="M 0,-13 C 6,-6 6,5 4,12 L -4,12 C -6,5 -6,-6 0,-13 Z" fill="${col}" stroke="#fff" stroke-width="1.2"/><path d="M 0,-9 Q ${sailAng > 0 ? 11 : -11},2 ${sailAng > 0 ? 7 : -7},12 L 0,4 Z" fill="${sailAng > 0 ? "#22c55e" : "#ef4444"}" fill-opacity="0.88" stroke="#fff" stroke-width="1.3"/></g></svg>${lbl}</div>`;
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

window._legacyOpenSlesarka_app = function () {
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
    const wIn = document.getElementById("w-spd"), dIn = document.getElementById("w-dir");
    if (wIn && document.activeElement !== wIn) wIn.value = Number(s);
    if (dIn && document.activeElement !== dIn) dIn.value = Math.round(d);
    const oldBar = document.getElementById("v5-broadcast-bar");
    if (oldBar) oldBar.remove();
}, 400);
window.connectWS();
window.syncBoatZoomScale = function () {
    const z = window.map ? window.map.getZoom() : 16;
    const sc = z <= 15 ? 0.78 : (z === 16 ? 0.95 : (z === 17 ? 1.15 : (z === 18 ? 1.38 : 1.62)));
    const el = document.getElementById("map");
    if (el) el.style.setProperty("--boat-zoom-scale", String(sc));
};
window.map.on("zoomend", window.syncBoatZoomScale);
setTimeout(window.syncBoatZoomScale, 300);
window.followLeaderOn = false;
window.toggleFollowLeader = function () {
    window.followLeaderOn = !window.followLeaderOn;
    const b = document.getElementById('btn-follow-leader');
    if (b) b.className = window.followLeaderOn ? 'btn btn-green btn-sm' : 'btn btn-dark btn-sm';
};
setInterval(function () {
    if (!window.followLeaderOn || window.isDraggingMark || !window.lastState) return;
    const boats = Object.values(window.lastState.boats || {}).filter(x => x.telemetry && x.telemetry.lat);
    if (!boats.length) return;
    boats.sort((a, b) => Number(a.telemetry.dist_m1_m || 9999) - Number(b.telemetry.dist_m1_m || 9999));
    window.map.panTo(new Array(Number(boats[0].telemetry.lat), Number(boats[0].telemetry.lon)), { animate: true, duration: 0.45 });
}, 700);

window.trimTrailByLoa = function(pts, loaM) {
  const maxM = (Number(loaM) || 2.31) * 1.5;
  if (!Array.isArray(pts) || pts.length < 2) return pts || [];
  const out = [pts[pts.length - 1]];
  let acc = 0;
  for (let i = pts.length - 2; i >= 0; i--) {
    const a = pts[i + 1], b = pts[i];
    const dl = (b[0] - a[0]) * 111132;
    const dn = (b[1] - a[1]) * 111320 * Math.cos((a[0] + b[0]) * Math.PI / 360);
    const d = Math.hypot(dl, dn);
    if (acc + d >= maxM) {
      const f = Math.max(0, (maxM - acc) / Math.max(1e-6, d));
      out.push([a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f]);
      break;
    }
    acc += d;
    out.push(b);
  }
  return out.reverse();
};
