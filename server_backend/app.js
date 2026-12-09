let appState = null;
let ws = null;
let pickingMarkKey = null;
let isSatellite = false;

const map = L.map("map").setView([56.0915, 60.7302], 15);

const osmLayer = L.tileLayer("https://core-renderer-tiles.maps.yandex.net/tiles?l=map&x={x}&y={y}&z={z}&scale=1&lang=ru_RU", {
    maxZoom: 19,
    attribution: "OpenStreetMap"
}).addTo(map);

const satLayer = L.tileLayer("https://arcgisonline.com{z}/{y}/{x}", {
    maxZoom: 19,
    attribution: "Esri"
});

function toggleMapLayer() {
    if (isSatellite) {
        map.removeLayer(satLayer);
        osmLayer.addTo(map);
    } else {
        map.removeLayer(osmLayer);
        satLayer.addTo(map);
    }
    isSatellite = !isSatellite;
}

const courseLayer = L.layerGroup().addTo(map);
const boatsLayer = L.layerGroup().addTo(map);
const replayLayer = L.layerGroup().addTo(map);

const R_EARTH = 6371000;
const toRad = (d) => (d * Math.PI) / 180;
const toDeg = (r) => ((r * 180) / Math.PI + 360) % 360;

function calcDistance(lat1, lon1, lat2, lon2) {
    const dLat = toRad(lat2 - lat1);
    const dLon = toRad(lon2 - lon1);
    const a = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
    return R_EARTH * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function calcBearing(lat1, lon1, lat2, lon2) {
    const y = Math.sin(toRad(lon2 - lon1)) * Math.cos(toRad(lat2));
    const x = Math.cos(toRad(lat1)) * Math.sin(toRad(lat2)) - Math.sin(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.cos(toRad(lon2 - lon1));
    return toDeg(Math.atan2(y, x));
}

function destinationPoint(lat, lon, distMeters, bearingDeg) {
    const ad = distMeters / R_EARTH;
    const brng = toRad(bearingDeg);
    const l1 = toRad(lat);
    const n1 = toRad(lon);
    const l2 = Math.asin(Math.sin(l1) * Math.cos(ad) + Math.cos(l1) * Math.sin(ad) * Math.cos(brng));
    const n2 = n1 + Math.atan2(Math.sin(brng) * Math.sin(ad) * Math.cos(l1), Math.cos(ad) - Math.sin(l1) * Math.sin(l2));
    return [toDeg(l2) > 180 ? toDeg(l2) - 360 : toDeg(l2), ((n2 * 180) / Math.PI + 540) % 360 - 180];
}

function getEffectiveWindDir() {
    if (!appState || !appState.race) return 0;
    const r = appState.race;
    if (r.wind_mode === "AUTO" && r.marks && r.marks.mark_1 && r.marks.mark_2) {
        return Math.round(calcBearing(r.marks.mark_1.lat, r.marks.mark_1.lon, r.marks.mark_2.lat, r.marks.mark_2.lon));
    }
    return r.wind_dir_deg || 0;
}

function getTack(cog, twd) {
    const diff = ((cog - twd + 540) % 360) - 180;
    if (Math.abs(diff) < 15 || Math.abs(diff) > 165) return "Лемех / Фордевинд";
    return diff < 0 ? "Правый галс" : "Левый галс";
}function connectWS() {
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    ws = new WebSocket(proto + "//" + location.host + "/ws/judge/web_dashboard");

    ws.onopen = () => document.getElementById("ws-dot").classList.add("online");
    ws.onclose = () => {
        document.getElementById("ws-dot").classList.remove("online");
        setTimeout(connectWS, 2000);
    };

    ws.onmessage = (evt) => {
        const msg = JSON.parse(evt.data);
        if (msg.type === "STATE_UPDATE") {
            appState = msg;
            syncControls();
            redrawCourse();
            redrawBoats();
            renderFleet();
            renderVfps();
            updateRrsSelects();
            updateRrsAnalysis();
        }
    };
}

async function sendRaceCmd(action, value = null) {
    await fetch("/api/race/command", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, value })
    });
}

async function updateBoatMeta(boatId, patch) {
    await fetch("/api/boat/" + encodeURIComponent(boatId), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(patch)
    });
}

function updateWind() {
    sendRaceCmd("SET_WIND", {
        mode: document.getElementById("wind-mode").value,
        dir: parseFloat(document.getElementById("wind-dir").value) || 0,
        speed: parseFloat(document.getElementById("wind-spd").value) || 8
    });
}

function syncControls() {
    if (!appState || !appState.race) return;
    const r = appState.race;
    document.getElementById("wind-mode").value = r.wind_mode;
    const di = document.getElementById("wind-dir");
    if (document.activeElement !== di) di.value = getEffectiveWindDir();
    di.disabled = (r.wind_mode === "AUTO");
    const si = document.getElementById("wind-spd");
    if (document.activeElement !== si) si.value = r.wind_speed_kts;
    document.getElementById("fleet-count").textContent = "Флот: " + Object.keys(appState.boats || {}).length;
}

function startPickMark(key) {
    pickingMarkKey = key;
    document.querySelectorAll(".btn-mark").forEach((b) => b.classList.remove("picking"));
    const btn = document.getElementById("pick-" + key);
    if (btn) btn.classList.add("picking");
    document.getElementById("pick-status").textContent = "Кликните на карте для установки знака...";
}

map.on("click", (e) => {
    if (!pickingMarkKey) return;
    sendRaceCmd("UPDATE_MARK", { key: pickingMarkKey, lat: e.latlng.lat, lon: e.latlng.lng });
    document.querySelectorAll(".btn-mark").forEach((b) => b.classList.remove("picking"));
    document.getElementById("pick-status").textContent = "Координаты знака обновлены!";
    pickingMarkKey = null;
});

function redrawCourse() {
    courseLayer.clearLayers();
    if (!appState || !appState.race || !appState.race.marks) return;
    const marks = appState.race.marks;
    const cols = { rc_boat: "#38bdf8", start_pin: "#f97316", mark_1: "#ef4444", mark_2: "#eab308" };

    Object.entries(marks).forEach(([k, m]) => {
        L.circleMarker([m.lat, m.lon], {
            radius: 7,
            color: "#ffffff",
            weight: 2,
            fillColor: cols[k] || "#38bdf8",
            fillOpacity: 1
        }).addTo(courseLayer).bindTooltip(m.name, { permanent: true, direction: "top", className: "boat-label" });
    });

    if (marks.rc_boat && marks.start_pin) {
        L.polyline(
            [[marks.rc_boat.lat, marks.rc_boat.lon], [marks.start_pin.lat, marks.start_pin.lon]],
            { color: "#f97316", weight: 3, dashArray: "6, 6" }
        ).addTo(courseLayer);
    }

    if (marks.mark_1) {
        L.circle([marks.mark_1.lat, marks.mark_1.lon], {
            radius: 6.9,
            color: "#ef4444",
            weight: 1.5,
            fillColor: "#ef4444",
            fillOpacity: 0.15
        }).addTo(courseLayer);

        if (document.getElementById("show-laylines").checked) {
            const twd = getEffectiveWindDir();
            L.polyline([[marks.mark_1.lat, marks.mark_1.lon], destinationPoint(marks.mark_1.lat, marks.mark_1.lon, 600, (twd - 45 + 360) % 360)], { color: "#22c55e", weight: 1.5, dashArray: "4, 6" }).addTo(courseLayer);
            L.polyline([[marks.mark_1.lat, marks.mark_1.lon], destinationPoint(marks.mark_1.lat, marks.mark_1.lon, 600, (twd + 45) % 360)], { color: "#ef4444", weight: 1.5, dashArray: "4, 6" }).addTo(courseLayer);
        }
    }
}

const liveTrails = {};
const boatCols = ["#38bdf8", "#a855f7", "#22c55e", "#f43f5e", "#eab308", "#14b8a6", "#f97316", "#ec4899"];

function redrawBoats() {
    boatsLayer.clearLayers();
    if (!appState || !appState.boats) return;
    Object.values(appState.boats).forEach((b, i) => {
        const t = b.telemetry || {};
        if (!t.lat || !t.lon) return;
        const c = boatCols[i % boatCols.length];
        if (!liveTrails[b.boat_id]) liveTrails[b.boat_id] = new Array();
        const tr = liveTrails[b.boat_id];
        const lp = tr[tr.length - 1];
        if (!lp || lp[0] !== t.lat || lp[1] !== t.lon) {
            tr.push([t.lat, t.lon]);
            if (tr.length > 180) tr.shift();
        }
        if (tr.length > 1) L.polyline(tr, { color: c, weight: 2, opacity: 0.7 }).addTo(boatsLayer);
        L.polyline([[t.lat, t.lon], destinationPoint(t.lat, t.lon, 25, t.cog || 0)], { color: "#ffffff", weight: 2 }).addTo(boatsLayer);
        L.circleMarker([t.lat, t.lon], { radius: 6, color: "#ffffff", weight: 2, fillColor: c, fillOpacity: 1 })
            .addTo(boatsLayer)
            .bindTooltip(b.sail_number + " (" + (t.sog || 0).toFixed(1) + " уз)", { permanent: true, direction: "right", className: "boat-label" });
    });
}function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
}

function renderFleet() {
    const box = document.getElementById("fleet-list");
    if (!appState || !appState.boats) return;
    const m1 = appState.race && appState.race.marks ? appState.race.marks.mark_1 : null;
    const boats = Object.values(appState.boats).map((b) => {
        const t = b.telemetry || {};
        const d = m1 && t.lat && t.lon ? Math.round(calcDistance(t.lat, t.lon, m1.lat, m1.lon)) : 99999;
        return Object.assign({}, b, { d: d });
    }).sort((a, b) => a.d - b.d);

    box.innerHTML = "";
    if (!boats.length) {
        box.appendChild(el("div", "empty-hint", "Ожидание подключения яхт..."));
        return;
    }

    boats.forEach((b, i) => {
        const t = b.telemetry || {};
        const dt = b.d < 90000 ? b.d + " м" : "—";
        const tb = b.track_uploaded ? "Трек OK" : "Пишет";

        const card = el("div", "boat-card");
        const top = el("div", "boat-card-top");
        const title = el("div", "boat-title");
        title.appendChild(el("span", "status-dot status-" + b.connection_status));
        title.appendChild(el("span", "", "#" + (i + 1) + " " + b.sail_number + " (" + b.helm_name + ")"));

        const right = el("div");
        const info = el("span", "", b.battery + "% | " + tb + " ");
        info.style.fontSize = "11px";
        const btn = el("button", "btn btn-secondary btn-sm", "Трек");
        btn.onclick = () => sendRaceCmd("REQUEST_BOAT_TRACK", { boat_id: b.boat_id });

        right.appendChild(info);
        right.appendChild(btn);

        top.appendChild(title);
        top.appendChild(right);

        const metrics = el("div", "boat-metrics");
        const cells = new Array(
            new Array("SOG", ((t.sog || 0)*1.852).toFixed(1) + " км/ч"),
            new Array("COG", Math.round(t.cog || 0) + "°"),
            new Array("КРЕН/РУЛЬ", Math.round(t.heel || 0) + "°/" + Math.round(t.rudder || 0) + "°"),
            new Array("ЗНАК 1", dt)
        );
        cells.forEach((pair) => {
            const cell = el("div");
            cell.appendChild(el("span", "", pair[0]));
            cell.appendChild(document.createTextNode(pair[1]));
            metrics.appendChild(cell);
        });

        card.appendChild(top);
        card.appendChild(metrics);
        box.appendChild(card);
    });
}

function updateRrsSelects() {
    if (!appState || !appState.boats) return;
    new Array(document.getElementById("rrs-boat-a"), document.getElementById("rrs-boat-b")).forEach((sel) => {
        const cur = sel.value;
        sel.innerHTML = "";
        const def = el("option", "", "Выбрать яхту...");
        def.value = "";
        sel.appendChild(def);
        Object.values(appState.boats).forEach((x) => {
            const opt = el("option", "", x.sail_number + " (" + x.helm_name + ")");
            opt.value = x.boat_id;
            sel.appendChild(opt);
        });
        sel.value = cur;
    });
}

function updateRrsAnalysis() {
    const out = document.getElementById("rrs-output");
    if (!appState || !appState.boats) return;
    const a = appState.boats[document.getElementById("rrs-boat-a").value];
    const b = appState.boats[document.getElementById("rrs-boat-b").value];
    if (!a || !b || !a.telemetry || !a.telemetry.lat || !b.telemetry || !b.telemetry.lat) {
        out.textContent = "Выберите две активные яхты для расчета галсов (Пр. 10), дистанции в корпусах (2.3м) и зоны у знака (Пр. 18).";
        return;
    }
    const tA = a.telemetry;
    const tB = b.telemetry;
    const twd = getEffectiveWindDir();
    const dm = calcDistance(tA.lat, tA.lon, tB.lat, tB.lon);
    const hl = (dm / 2.3).toFixed(1);
    const ta = getTack(tA.cog || 0, twd);
    const tb = getTack(tB.cog || 0, twd);
    let text = "Дистанция: " + dm.toFixed(1) + " м (" + hl + " корп.) | " + a.sail_number + ": " + ta + " | " + b.sail_number + ": " + tb;
    const m1 = appState.race && appState.race.marks ? appState.race.marks.mark_1 : null;
    if (m1) {
        const dA = calcDistance(tA.lat, tA.lon, m1.lat, m1.lon);
        const dB = calcDistance(tB.lat, tB.lon, m1.lat, m1.lon);
        text += " | Знак 1 (Пр. 18): " + a.sail_number + "=" + (dA <= 6.9 ? "В ЗОНЕ" : dA.toFixed(1) + "м") + ", " + b.sail_number + "=" + (dB <= 6.9 ? "В ЗОНЕ" : dB.toFixed(1) + "м");
    }
    out.textContent = text;
}

function renderVfps() {
    const tb = document.getElementById("vfps-tbody");
    if (!appState || !appState.boats || (document.activeElement && tb.contains(document.activeElement))) return;
    const cs = new Array("OK", "OCS", "UFD", "BFD", "DSQ", "DNF", "DNS");
    tb.innerHTML = "";
    Object.values(appState.boats).forEach((b) => {
        const tr = el("tr");
        const tdSail = el("td");
        tdSail.appendChild(el("strong", "", b.sail_number));

        const tdInfo = el("td");
        const inName = el("input");
        inName.value = b.helm_name;
        inName.onchange = () => updateBoatMeta(b.boat_id, { helm_name: inName.value });
        const inId = el("input");
        inId.value = b.vfps_id;
        inId.placeholder = "ID ВФПС";
        inId.style.marginTop = "2px";
        inId.onchange = () => updateBoatMeta(b.boat_id, { vfps_id: inId.value });
        tdInfo.appendChild(inName);
        tdInfo.appendChild(inId);

        const tdCode = el("td");
        const sel = el("select");
        cs.forEach((c) => {
            const opt = el("option", "", c);
            opt.value = c;
            if (b.penalty_code === c) opt.selected = true;
            sel.appendChild(opt);
        });
        sel.onchange = () => updateBoatMeta(b.boat_id, { penalty_code: sel.value });
        tdCode.appendChild(sel);

        const tdPlace = el("td");
        const inPl = el("input");
        inPl.type = "number";
        inPl.min = "0";
        inPl.value = b.finish_order;
        inPl.style.width = "44px";
        inPl.onchange = () => updateBoatMeta(b.boat_id, { finish_order: parseInt(inPl.value) || 0 });
        tdPlace.appendChild(inPl);

        tr.appendChild(tdSail);
        tr.appendChild(tdInfo);
        tr.appendChild(tdCode);
        tr.appendChild(tdPlace);
        tb.appendChild(tr);
    });
}

setInterval(() => {
    const elTimer = document.getElementById("race-timer");
    if (!appState || !appState.race || !appState.race.start_timestamp) {
        elTimer.textContent = "05:00";
        elTimer.classList.remove("ocs-alert");
        return;
    }
    const d = Math.round(appState.race.start_timestamp - Date.now() / 1000);
    const a = Math.abs(d);
    const m = String(Math.floor(a / 60)).padStart(2, "0");
    const s = String(a % 60).padStart(2, "0");
    elTimer.textContent = (d > 0 ? "-" : "+") + m + ":" + s;
    elTimer.classList.toggle("ocs-alert", d <= 0);
}, 500);

function switchTab(t) {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === t));
    document.querySelectorAll(".tab-content").forEach((c) => c.classList.toggle("active", c.id === "tab-" + t));
    if (t === "replay") loadTrackList();
}

async function loadTrackList() {
    const r = await fetch("/api/tracks");
    const d = await r.json();
    const box = document.getElementById("tracks-archive");
    box.innerHTML = "";
    if (!d.tracks || !d.tracks.length) {
        box.textContent = "Треков пока нет.";
        return;
    }
    d.tracks.forEach((f) => {
        const lbl = el("label", "track-item");
        const chk = el("input", "track-chk");
        chk.type = "checkbox";
        chk.value = f;
        lbl.appendChild(chk);
        lbl.appendChild(el("span", "", f));
        box.appendChild(lbl);
    });
}

let rTracks = new Array();
let rPlay = false;
let rIdx = 0;
let rTmr = null;

async function loadSelectedTracks() {
    const ch = Array.from(document.querySelectorAll(".track-chk:checked")).map((c) => c.value);
    if (!ch.length) return;
    rTracks = new Array();
    for (let i = 0; i < ch.length; i++) {
        const res = await fetch("/api/tracks/" + encodeURIComponent(ch[i]));
        const js = await res.json();
        const pts = js.points || js.track || new Array();
        if (pts.length) rTracks.push({ name: js.boat_id || ch[i], color: boatCols[i % boatCols.length], points: pts });
    }
    if (rTracks.length) {
        const mx = Math.max(...rTracks.map((t) => t.points.length));
        const sl = document.getElementById("replay-slider");
        sl.max = mx - 1;
        sl.value = 0;
        rIdx = 0;
        document.getElementById("replay-bar").classList.remove("hidden");
        renderReplayFrame(0);
    }
}

function renderReplayFrame(idx) {
    replayLayer.clearLayers();
    rTracks.forEach((tr) => {
        const sl = tr.points.slice(0, idx + 1).filter((p) => p.lat && p.lon);
        if (!sl.length) return;
        L.polyline(sl.map((p) => [p.lat, p.lon]), { color: tr.color, weight: 3 }).addTo(replayLayer);
        const c = sl[sl.length - 1];
        L.circleMarker([c.lat, c.lon], { radius: 6, color: "#fff", weight: 2, fillColor: tr.color, fillOpacity: 1 })
            .addTo(replayLayer)
            .bindTooltip(tr.name + " (" + (c.sog || 0).toFixed(1) + " уз)", { permanent: true, direction: "right", className: "boat-label" });
        if (c.ts) document.getElementById("replay-time").textContent = new Date(c.ts).toLocaleTimeString();
    });
}

function toggleReplayPlay() {
    rPlay = !rPlay;
    document.getElementById("replay-play-btn").textContent = rPlay ? "Пауза" : "Старт";
    if (rPlay) {
        rTmr = setInterval(() => {
            const sl = document.getElementById("replay-slider");
            const sp = parseInt(document.getElementById("replay-speed").value) || 1;
            rIdx += sp;
            if (rIdx >= parseInt(sl.max)) {
                rIdx = parseInt(sl.max);toggleReplayPlay();
}
sl.value = rIdx;
renderReplayFrame(rIdx);
}, 500);
} else {
clearInterval(rTmr);
}
}
function seekReplay(v) {
rIdx = parseInt(v) || 0;
renderReplayFrame(rIdx);
}
function closeReplay() {
if (rPlay) toggleReplayPlay();
replayLayer.clearLayers();
document.getElementById("replay-bar").classList.add("hidden");
}

let autoCentered=false; const _rb=redrawBoats; redrawBoats=function(){ _rb(); if(!autoCentered&&appState&&appState.boats){ const p=Object.values(appState.boats).map(b=>b.telemetry).filter(x=>x&&x.lat&&x.lon).map(x=>[x.lat,x.lon]); if(p.length){ map.fitBounds(p,{padding:[70,70],maxZoom:16}); autoCentered=true; } } }; const _rc=redrawCourse; redrawCourse=function(){ _rc(); if(!appState||!appState.race||!appState.race.marks)return; const m=appState.race.marks,twd=getEffectiveWindDir(); if(m.rc_boat&&m.start_pin){ [50,100,150].forEach(d=>{ const p1=destinationPoint(m.rc_boat.lat,m.rc_boat.lon,d,(twd+180)%360),p2=destinationPoint(m.start_pin.lat,m.start_pin.lon,d,(twd+180)%360); L.polyline([p1,p2],{color:'#94a3b8',weight:1,dashArray:'3,8'}).addTo(courseLayer); }); } };
connectWS();
const CLASS_SPECS = {Optimist:{l:2.3,b:1.13,opt:43},Cadet:{l:3.22,b:1.27,opt:42},ILCA:{l:4.23,b:1.37,opt:40},SB20:{l:6.15,b:2.15,opt:38}}; const boatStats = {}; function getBoatHullCoords(lat,lon,hdg,cls){ const sp=CLASS_SPECS[cls]||CLASS_SPECS.Optimist; const hl=sp.l/2, hb=sp.b/2; const pts=[[hl,0],[hl*0.2,hb],[-hl,hb*0.85],[-hl,-hb*0.85],[hl*0.2,-hb]]; const r=toRad(hdg); return pts.map(([x,y])=>{ const dx=x*Math.sin(r)+y*Math.cos(r), dy=x*Math.cos(r)-y*Math.sin(r); return [lat+dy/111132.0, lon+dx/(111320.0*Math.cos(toRad(lat)))]; }); } function updateManeuvers(id,cog,twd){ if(!boatStats[id]) boatStats[id]={prevCog:cog,tacks:0,gybes:0}; const st=boatStats[id], d=((cog-st.prevCog+540)%360)-180; if(Math.abs(d)>=50){ const a1=((st.prevCog-twd+540)%360)-180, a2=((cog-twd+540)%360)-180; if((a1<0&&a2>0)||(a1>0&&a2<0)) st.tacks++; } if(Math.abs(d)>=60){ const b1=((st.prevCog-(twd+180)+540)%360)-180, b2=((cog-(twd+180)+540)%360)-180; if((b1<0&&b2>0)||(b1>0&&b2<0)) st.gybes++; } st.prevCog=cog; return st; } redrawBoats = function(){ boatsLayer.clearLayers(); if(!appState||!appState.boats)return; const twd=getEffectiveWindDir(); Object.values(appState.boats).forEach((b,i)=>{ const t=b.telemetry||{}; if(!t.lat||!t.lon)return; const c=boatCols[i%boatCols.length], cls=t.boat_class||'Optimist', kmh=((t.sog||0)*1.852).toFixed(1); const st=updateManeuvers(b.boat_id,t.cog||0,twd); if(!liveTrails[b.boat_id]) liveTrails[b.boat_id]=[]; const tr=liveTrails[b.boat_id], lp=tr[tr.length-1]; if(!lp||lp[0]!==t.lat||lp[1]!==t.lon){ tr.push([t.lat,t.lon]); if(tr.length>180)tr.shift(); } if(tr.length>1) L.polyline(tr,{color:c,weight:2,opacity:0.7}).addTo(boatsLayer); L.polygon(getBoatHullCoords(t.lat,t.lon,t.cog||0,cls),{color:'#ffffff',weight:1.5,fillColor:c,fillOpacity:0.95}).addTo(boatsLayer).bindTooltip(b.sail_number+' · '+kmh+' км/ч (О:'+st.tacks+' Ф:'+st.gybes+')',{permanent:true,direction:'right',className:'boat-label'}); }); };

let courseSeq = ['mark_1','mark_2','finish']; const boatLeg = {}; async function cfgCourse(body){ await fetch('/api/course/config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}); } function initCourseBuilder(){ const sec=document.querySelector('#tab-judge .panel-section'); if(!sec||document.getElementById('cb-box'))return; const d=el('div',''); d.id='cb-box'; d.style.marginTop='8px'; const r1=el('div','btn-row'); const bAdd=el('button','btn btn-success btn-sm','+ нак'); bAdd.onclick=()=>cfgCourse({add_mark:true}); const bDel=el('button','btn btn-secondary btn-sm','- нак'); bDel.onclick=()=>{ const ks=Object.keys(appState?.race?.marks||{}).filter(k=>k.startsWith('mark_')); if(ks.length>1) cfgCourse({del_mark:ks[ks.length-1]}); }; const bFin=el('button','btn btn-primary btn-sm','иниш буй'); bFin.onclick=()=>cfgCourse({}); r1.append(bAdd,bDel,bFin); const lbl=el('label','checkbox-row'); const chk=el('input'); chk.type='checkbox'; chk.onchange=()=>cfgCourse({split_rc:chk.checked}); lbl.append(chk,document.createTextNode(' аздельное финишное судно ')); const inp=el('input'); inp.style.cssText='width:100%;margin-top:6px;background:#1e293b;color:#fff;border:1px solid #475569;padding:4px;border-radius:4px;font-size:12px'; inp.value=courseSeq.join(','); inp.onchange=()=>{ courseSeq=inp.value.split(',').map(s=>s.trim()).filter(Boolean); }; d.append(r1,lbl,inp); sec.appendChild(d); }

redrawCourse = function(){ initCourseBuilder(); courseLayer.clearLayers(); if(!appState||!appState.race||!appState.race.marks)return; const marks=appState.race.marks, btns=document.querySelector('.mark-buttons'); if(btns){ btns.innerHTML=''; Object.entries(marks).forEach(([k,m])=>{ const b=el('button','btn btn-mark',m.name); b.id='pick-'+k; b.onclick=()=>startPickMark(k); btns.appendChild(b); }); } Object.entries(marks).forEach(([k,m])=>{ const col = k==='start_pin'?'#ef4444':(k==='finish_pin'?'#3b82f6':(k.includes('rc')?'#38bdf8':'#eab308')); L.circleMarker([m.lat,m.lon],{radius:7,color:'#fff',weight:2,fillColor:col,fillOpacity:1}).addTo(courseLayer).bindTooltip(m.name,{permanent:true,direction:'top',className:'boat-label'}); }); if(marks.rc_boat&&marks.start_pin) L.polyline([[marks.rc_boat.lat,marks.rc_boat.lon],[marks.start_pin.lat,marks.start_pin.lon]],{color:'#ef4444',weight:3,dashArray:'6,6'}).addTo(courseLayer); const frc=marks.finish_rc||marks.rc_boat; if(frc&&marks.finish_pin) L.polyline([[frc.lat,frc.lon],[marks.finish_pin.lat,marks.finish_pin.lon]],{color:'#3b82f6',weight:3,dashArray:'6,6'}).addTo(courseLayer); if(marks.mark_1){ L.circle([marks.mark_1.lat,marks.mark_1.lon],{radius:6.9,color:'#ef4444',weight:1.5,fillOpacity:0.15}).addTo(courseLayer); if(document.getElementById('show-laylines').checked){ const twd=getEffectiveWindDir(); L.polyline([[marks.mark_1.lat,marks.mark_1.lon],destinationPoint(marks.mark_1.lat,marks.mark_1.lon,600,(twd-45+360)%360)],{color:'#22c55e',weight:1.5,dashArray:'4,6'}).addTo(courseLayer); L.polyline([[marks.mark_1.lat,marks.mark_1.lon],destinationPoint(marks.mark_1.lat,marks.mark_1.lon,600,(twd+45)%360)],{color:'#ef4444',weight:1.5,dashArray:'4,6'}).addTo(courseLayer); } } };

renderFleet = function(){ const box=document.getElementById('fleet-list'); if(!appState||!appState.boats)return; const marks=appState.race?.marks||{}; const boats=Object.values(appState.boats).map(b=>{ const t=b.telemetry||{}; if(boatLeg[b.boat_id]===undefined) boatLeg[b.boat_id]=0; const targetKey=courseSeq[boatLeg[b.boat_id]]||'mark_1'; const tm=marks[targetKey]||marks.mark_1; const d=(tm&&t.lat&&t.lon)?Math.round(calcDistance(t.lat,t.lon,tm.lat,tm.lon)):99999; if(d<=10 && boatLeg[b.boat_id]<courseSeq.length-1) boatLeg[b.boat_id]++; return Object.assign({},b,{d:d,leg:boatLeg[b.boat_id],targetName:tm?tm.name:targetKey}); }).sort((a,b)=>(b.leg-a.leg)||(a.d-b.d)); box.innerHTML=''; boats.forEach((b,i)=>{ const t=b.telemetry||{}, st=boatStats[b.boat_id]||{tacks:0,gybes:0}, kmh=((t.sog||0)*1.852).toFixed(1); const chainTxt = i===0 ? ('До '+b.targetName+': '+b.d+' м') : ('До #'+i+': '+Math.round(calcDistance(t.lat||0,t.lon||0,boats[i-1].telemetry?.lat||0,boats[i-1].telemetry?.lon||0))+' м'); const card=el('div','boat-card'); const top=el('div','boat-card-top'); top.append(el('div','boat-title','#'+(i+1)+' '+b.sail_number), el('span','','О:'+st.tacks+' Ф:'+st.gybes+' | '+b.battery+'%')); const m=el('div','boat-metrics'); [['СКОРОСТЬ',kmh+' км/ч'],['КУРС',Math.round(t.cog||0)+'°'],['КРЕН/РУЛЬ',Math.round(t.heel||0)+'°/'+Math.round(t.rudder||0)+'°'],['ДИСТАНЦИЯ',chainTxt]].forEach(([l,v])=>{ const c=el('div'); c.append(el('span','',l),document.createTextNode(v)); m.appendChild(c); }); card.append(top,m); box.appendChild(card); }); };


let sBoat='',sCls='Optimist Carter',sScale=1,sBb=false; const sVis={timer:1,speed:1,cog:1,vmg:1,mark1:1,heel:1,rudder:1,tacks:1};

function drawRacerCfg(bs){ const c=el('div','panel-section'),sb=el('select',''),sc=el('select',''),rg=el('input',''); sb.style.cssText='width:100%;margin-bottom:4px;background:#1e293b;color:#fff'; bs.forEach(x=>{const o=el('option','',x.sail_number);o.value=x.boat_id;if(x.boat_id===sBoat)o.selected=true;sb.appendChild(o)}); sb.onchange=()=>{sBoat=sb.value;drawRacer()}; sc.style.cssText='width:100%;margin-bottom:4px;background:#1e293b;color:#fff'; ['Optimist Carter','Cadet','ILCA','SB20'].forEach(k=>{const o=el('option','',k);o.value=k;if(k===sCls)o.selected=true;sc.appendChild(o)}); sc.onchange=()=>{sCls=sc.value;drawRacer()}; rg.type='range';rg.min='0.7';rg.max='1.4';rg.step='0.1';rg.value=sScale;rg.style.width='100%';rg.oninput=()=>{sScale=parseFloat(rg.value);drawRacer()}; c.append(sb,sc,rg); return c; }

function drawRacer(){ const box=document.getElementById('tab-racer'); if(!box||!box.classList.contains('active'))return; const bs=Object.values(appState?.boats||{}); if(!sBoat&&bs.length)sBoat=bs[0].boat_id; const b=appState?.boats?.[sBoat]||bs[0],t=b?.telemetry||{},kmh=((t.sog||0)*1.852).toFixed(1),opt={'Optimist Carter':43,'Cadet':42,'ILCA':40,'SB20':38}[sCls]||43,df=Math.round(Math.abs(((t.cog||0)-getEffectiveWindDir()+540)%360-180)-opt),vmg=Math.abs(df)<=3?'OPTIMAL':(df>0?'LUFF +'+df:'BEAR '+df); box.innerHTML=''; const cfg=drawRacerCfg(bs),ck=el('div',''); Object.keys(sVis).forEach(k=>{const l=el('label',''),i=el('input','');l.style.cssText='font-size:11px;margin-right:6px';i.type='checkbox';i.checked=!!sVis[k];i.onchange=()=>{sVis[k]=i.checked?1:0;drawRacer()};l.append(i,document.createTextNode(k));ck.appendChild(l)}); cfg.appendChild(ck); const ph=el('div','racer-sim-phone'),g=el('div','racer-grid'); [['timer','TIMER',document.getElementById('race-timer').textContent],['speed','SPEED',kmh+' km/h'],['cog','COG',Math.round(t.cog||0)+' deg'],['vmg','POLAR',vmg],['heel','HEEL',Math.round(t.heel||0)+' deg'],['rudder','RUDDER',Math.round(t.rudder||0)+' deg']].forEach(([k,l,v])=>{if(!sVis[k])return;const tl=el('div','racer-tile'),bv=el('b','',v);bv.style.fontSize=(18*sScale)+'px';tl.append(el('span','',l),bv);g.appendChild(tl)}); ph.appendChild(g); box.append(cfg,ph); }

const _sw=switchTab; switchTab=function(t){_sw(t);if(t==='racer')drawRacer()}; setInterval(drawRacer,1000);

function drawRacer(){ const box=document.getElementById('tab-racer'); if(!box||!box.classList.contains('active'))return; const bs=Object.values(appState?.boats||{}); if(!sBoat&&bs.length)sBoat=bs[0].boat_id; const b=appState?.boats?.[sBoat]||bs[0],t=b?.telemetry||{},kmh=((t.sog||0)*1.852).toFixed(1); box.innerHTML=''; const cfg=drawRacerCfg(bs),ck=el('div',''); Object.keys(sVis).forEach(k=>{const l=el('label',''),i=el('input','');l.style.cssText='font-size:11px;margin-right:6px';i.type='checkbox';i.checked=!!sVis[k];i.onchange=()=>{sVis[k]=i.checked?1:0;drawRacer()};l.append(i,document.createTextNode(k));ck.appendChild(l)}); cfg.appendChild(ck); const ph=el('div','racer-sim-phone'),g=el('div','racer-grid'); [['timer','TIMER',document.getElementById('race-timer').textContent],['speed','SPEED',kmh+' km/h'],['cog','COG',Math.round(t.cog||0)+' deg'],['heel','HEEL',Math.round(t.heel||0)+' deg'],['rudder','RUDDER',Math.round(t.rudder||0)+' deg']].forEach(([k,l,v])=>{if(!sVis[k])return;const tl=el('div','racer-tile'),bv=el('b','',v);bv.style.fontSize=(18*sScale)+'px';tl.append(el('span','',l),bv);g.appendChild(tl)}); ph.appendChild(g); box.append(cfg,ph); }
const _sw2=switchTab; switchTab=function(t){ if(t==='race')t='racer'; _sw2(t); if(t==='racer')drawRacer(); };
document.querySelectorAll('.tab-btn').forEach(b=>{ if(b.textContent.includes('Гонщик')){ b.onclick=()=>{ switchTab('racer'); if(typeof drawRacer==='function')drawRacer(); if(typeof drawRace==='function')drawRace(); }; } });
if(!document.getElementById('tab-racer')){ const d=el('div','tab-content'); d.id='tab-racer'; document.querySelector('.sidebar').appendChild(d); }
function hullPts(lat,lon,cog,cls){ const sp={Optimist:[2.3,1.13],Cadet:[3.22,1.27],ILCA:[4.23,1.37],SB20:[6.15,2.15]}[cls]||[2.3,1.13]; const sc=map.getZoom()>=17?1:(14/sp[0]); const hl=(sp[0]*sc)/2,hb=(sp[1]*sc)/2,r=cog*Math.PI/180; return [[hl,0],[hl*0.15,hb],[-hl,hb*0.8],[-hl,-hb*0.8],[hl*0.15,-hb]].map(([x,y])=>[lat+(x*Math.cos(r)-y*Math.sin(r))/111132,lon+(x*Math.sin(r)+y*Math.cos(r))/(111320*Math.cos(lat*Math.PI/180))]); }
redrawBoats=function(){ boatsLayer.clearLayers(); if(!appState||!appState.boats)return; Object.values(appState.boats).forEach((b,i)=>{ const t=b.telemetry||{}; if(!t.lat||!t.lon)return; const c=boatCols[i%boatCols.length],kmh=((t.sog||0)*1.852).toFixed(1),st=boatStats[b.boat_id]||{tacks:0,gybes:0}; L.polygon(hullPts(t.lat,t.lon,t.cog||0,t.boat_class||'Optimist'),{color:'#fff',weight:1.5,fillColor:c,fillOpacity:0.95}).addTo(boatsLayer).bindTooltip(b.sail_number+' · '+kmh+' км/ч',{permanent:true,direction:'right',className:'boat-label'}).bindPopup('<b>'+b.sail_number+'</b> ('+(t.boat_class||'Optimist')+')<br>Скорость: '+kmh+' км/ч<br>Курс: '+Math.round(t.cog||0)+'°<br>Крен: '+Math.round(t.heel||0)+'° | Руль: '+Math.round(t.rudder||0)+'°<br>Повороты О/Ф: '+st.tacks+'/'+st.gybes); }); };