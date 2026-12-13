
function makeTableSortable(tbl) {
    const ths = tbl.querySelectorAll("th");
    ths.forEach(function (th, colIdx) {
        th.style.cursor = "pointer";
        th.title = "Нажмите для сортировки по этому столбцу";
        let asc = true;
        th.onclick = function () {
            const rows = Array.from(tbl.querySelectorAll("tr")).slice(1);
            rows.sort(function (a, b) {
                const va = (a.children[colIdx] ? a.children[colIdx].textContent : "").trim();
                const vb = (b.children[colIdx] ? b.children[colIdx].textContent : "").trim();
                const na = parseFloat(va.replace(",", "."));
                const nb = parseFloat(vb.replace(",", "."));
                if (!isNaN(na) && !isNaN(nb)) {
                    return asc ? (na - nb) : (nb - na);
                }
                return asc ? va.localeCompare(vb, "ru") : vb.localeCompare(va, "ru");
            });
            asc = !asc;
            rows.forEach(function (r) { tbl.appendChild(r); });
        };
    });
}


const badgeFields = [
    { key: "rank", label: "Место", on: true },
    { key: "sail", label: "Парус", on: true },
    { key: "speed", label: "Скорость (км/ч)", on: true },
    { key: "gap", label: "Отрыв", on: false },
    { key: "cog", label: "Курс (°)", on: false }
];


const classBadgeHidden = {};
let camPitchDeg = 0;
let camYawDeg = 0;
const smoothBoatPos = {};

const WS_PROTO = location.protocol === "https:" ? "wss:" : "ws:";
const CLIENT_ID = "DIRECTOR_" + Math.floor(1000 + Math.random() * 9000);

let ws = null;
let lastState = null;
let activeTab = "live";
let pickMarkKey = null;
let drawingBoundary = false;
let tempBoundaryPoints = new Array();
let followLeader = false;
let is3DPitch = false;
let replayTimer = null;
let replayIdx = 0;
let replayPlaying = false;
let replayTracks = new Array();
let activeRegattaId = 1;
let activeOfficeSubTab = "params";
let selectedClassId = null;
let selectedRaceId = null;
let selectedProtocolType = "FINISH";

const BOAT_LOA_MAP = {
    "Оптимист": 2.31, "Кадет": 3.22, "Луч": 4.23, "420": 4.20,
    "ILCA 4": 4.23, "ILCA 6": 4.23, "ILCA 7": 4.23, "29er": 4.40,
    "Финн": 4.50, "470": 4.70, "Микро": 5.50, "SB20": 6.15,
    "MX700": 6.93, "Open 800": 8.00
};

function mk(tag, cls, txt, css) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (txt !== undefined && txt !== null) el.textContent = String(txt);
    if (css) el.style.cssText = css;
    return el;
}

const map = L.map("map").setView([56.0910, 60.7302], 15); document.getElementById("map").style.background = "#0a2540";
const satUrl = new Array("https://arcgisonline.com", "ArcGIS", "rest", "services", "World_Imagery", "MapServer", "tile", "{z}", "{y}", "{x}").join("/");
const tileSat = L.tileLayer(satUrl, { maxZoom: 19 });
const osmUrl = new Array("https://openstreetmap.org", "{z}", "{x}", "{y}.png").join("/");
const tileOsm = L.tileLayer(osmUrl, { maxZoom: 19 });

const boatTrails = {};
const arLayerGroup = L.layerGroup().addTo(map);
const replayLayerGroup = L.layerGroup().addTo(map);

map.on("click", function (e) {
    const lat = Number(e.latlng.lat.toFixed(6));
    const lon = Number(e.latlng.lng.toFixed(6));
    if (drawingBoundary) {
        tempBoundaryPoints.push([lat, lon]);
        setPickStatus("Точек границы: " + tempBoundaryPoints.length);
        redrawAllLayers();
        return;
    }
    if (pickMarkKey) {
        sendRaceCmd("UPDATE_MARK", { key: pickMarkKey, lat: lat, lon: lon });
        setPickStatus("Знак " + pickMarkKey + " установлен: " + lat + ", " + lon);
        pickMarkKey = null;
        renderMarkButtons();
    }
});

function setPickStatus(txt) {
    const el = document.getElementById("pick-status");
    if (el) el.textContent = txt;
}

function connectWS() {
    ws = new WebSocket(WS_PROTO + "//" + location.host + "/ws/judge/" + CLIENT_ID);
    ws.onopen = function () {
        const dot = document.getElementById("ws-dot");
        if (dot) dot.classList.add("online");
    };
    ws.onclose = function () {
        const dot = document.getElementById("ws-dot");
        if (dot) dot.classList.remove("online");
        setTimeout(connectWS, 2000);
    };
    ws.onmessage = function (ev) {
        try {
            const msg = JSON.parse(ev.data);
            if (msg.type === "STATE_UPDATE") {
                lastState = msg;
                if (msg.race && msg.race.active_regatta_id) {
                    activeRegattaId = msg.race.active_regatta_id;
                }
                recordTrails(msg.boats || {}, msg.trails || {});
                syncTopbar(msg);
                syncRrsSelectors();
                renderFleetAndHud();
                renderMarkButtons();
                renderOcsAlerts();
                updateRrsAnalysis();
                redrawAllLayers();
            } else if (msg.type === "UMPIRE_EVENT" && msg.event) {
                pushBroadcastCard(
                    "РЕШЕНИЕ АМПАЙРА · " + (msg.event.sail_number || ""),
                    (msg.event.flag || "") + " (" + (msg.event.rule || "ППГ") + ") " + (msg.event.note || ""),
                    "penalty"
                );
            }
        } catch (err) {
            console.error("WS parse error", err);
        }
    };
}

function pushBroadcastCard(title, body, kind) {
    const box = document.getElementById("broadcast-cards");
    if (!box) return;
    const card = mk("div", "bcast-card" + (kind === "velocity" ? " velocity" : ""));
    card.appendChild(mk("div", "bcast-title", title));
    card.appendChild(mk("div", "bcast-body", body));
    box.appendChild(card);
    setTimeout(function () {
        if (card.parentNode) card.parentNode.removeChild(card);
    }, 9000);
}

function recordTrails(boats, serverTrails) {
    if (serverTrails && typeof serverTrails === "object") {
        Object.entries(serverTrails).forEach(function (pair) {
            const cid = pair[0], pts = pair[1];
            if (Array.isArray(pts) && pts.length) {
                boatTrails[cid] = pts.slice();
            }
        });
    }
    Object.values(boats).forEach(function (b) {
        const t = b.telemetry || {};
        if (!t.lat || !t.lon) return;
        if (!boatTrails[b.client_id]) boatTrails[b.client_id] = new Array();
        const arr = boatTrails[b.client_id];
        const last = arr.length ? arr.at(-1) : null;
        if (!last || Math.abs(last.at(0) - t.lat) > 1e-6 || Math.abs(last.at(1) - t.lon) > 1e-6) {
            arr.push(new Array(t.lat, t.lon));
            if (arr.length > 300) arr.shift();
        }
    });
}

function syncTopbar(st) {
    const race = st.race || {};
    const boats = Object.values(st.boats || {});
    const fc = document.getElementById("fleet-count");
    if (fc) fc.textContent = "Флот: " + boats.length;

    const btnLife = document.getElementById("btn-regatta-toggle");
    const pinsStrip = document.getElementById("pins-strip");
    if (btnLife) {
        if (race.is_running) {
            btnLife.textContent = "⏹ Завершить Регату";
            btnLife.className = "btn btn-danger btn-regatta-live";
            if (pinsStrip) pinsStrip.classList.remove("hidden");
            const pr = document.getElementById("pin-racer");
            if (pr) pr.textContent = (race.pins && race.pins.racer) || "----";
        } else {
            btnLife.textContent = "▶ Запустить Регату";
            btnLife.className = "btn btn-start-regatta";
            if (pinsStrip) pinsStrip.classList.add("hidden");
        }
    }

    const wDir = document.getElementById("wind-dir");
    const wSpd = document.getElementById("wind-spd");
    const wMode = document.getElementById("wind-mode");
    if (wDir && document.activeElement !== wDir) wDir.value = Math.round(race.wind_dir_deg || 180);
    if (wSpd && document.activeElement !== wSpd) wSpd.value = Number(race.wind_speed_kts || 8.5).toFixed(1);
    if (wMode && document.activeElement !== wMode) wMode.value = race.wind_mode || "AUTO";

    const hudRace = document.getElementById("hud-race-info");
    if (hudRace) hudRace.textContent = "RACE " + (race.race_number || 1) + " · " + (race.status || "PREP");
    const hudWind = document.getElementById("hud-wind-info");
    if (hudWind) {
        const kmh = ((race.wind_speed_kts || 0) * 1.852).toFixed(1);
        hudWind.textContent = "💨 " + kmh + " км/ч · " + Math.round(race.wind_dir_deg || 180) + "°";
    }
}

setInterval(function () {
    const el = document.getElementById("race-timer");
    if (!el || !lastState || !lastState.race) return;
    const ts = Number(lastState.race.start_timestamp || 0);
    if (!ts) {
        el.textContent = "05:00";
        el.style.color = "#e2e8f0";
        return;
    }
    const diff = Math.round(ts - Date.now() / 1000);
    const abs = Math.abs(diff);
    const mm = String(Math.floor(abs / 60)).padStart(2, "0");
    const ss = String(abs % 60).padStart(2, "0");
    if (diff > 0) {
        el.textContent = "-" + mm + ":" + ss;
        el.style.color = diff <= 60 ? "#f59e0b" : "#38bdf8";
    } else {
        el.textContent = "+" + mm + ":" + ss;
        el.style.color = "#10b981";
    }
}, 250);

async function apiJson(url, opts) {
    const options = opts || {};
    const res = await fetch(url, {
        headers: { "Content-Type": "application/json" },
        method: options.method || "GET",
        body: options.body
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
}

async function toggleRegattaLifecycle() {
    const running = lastState && lastState.race && lastState.race.is_running;
    if (running) {
        if (!confirm("Остановить активную регату?")) return;
        await apiJson("/api/regatta/stop", { method: "POST" });
    } else {
        const res = await apiJson("/api/regatta/start", {
            method: "POST",
            body: JSON.stringify({ regatta_id: activeRegattaId })
        });
        openPinsModal(res);
    }
}

function openPinsModal(overrideData) {
    const modal = document.getElementById("pins-modal");
    const body = document.getElementById("pins-modal-body");
    if (!modal || !body) return;
    body.innerHTML = "";
    const pins = (overrideData && overrideData.pins) || (lastState && lastState.race && lastState.race.pins) || {};
    const ip = (overrideData && overrideData.lan_ip) || (lastState && lastState.lan_ip) || location.hostname;
    const port = location.port || "8000";
    const labels = {
        racer: "Спортсмены (Яхты)", coach: "Тренер команды", chief_judge: "Главный судья (ГК)",
        course_setter: "Установщик дистанции", start_judge: "Стартовое судно ГК",
        finish_judge: "Финишное судно ГК", umpire: "Ампайры (Вода)",
        measurer: "Меритель (Обмер)", shore_judge: "Береговой судья"
    };
    body.appendChild(mk("p", "", "Адрес сервера в Wi-Fi / LAN: http://" + ip + ":" + port, "margin-bottom:10px;color:#38bdf8;font-weight:700;"));
    const grid = mk("div", "pin-grid");
    Object.entries(labels).forEach(function (pair) {
        const card = mk("div", "pin-card");
        card.appendChild(mk("span", "", pair[1]));
        card.appendChild(mk("span", "pin-code-val", pins[pair[0]] || "----"));
        grid.appendChild(card);
    });
    body.appendChild(grid);
    modal.classList.remove("hidden");
}

function closePinsModal() {
    const m = document.getElementById("pins-modal");
    if (m) m.classList.add("hidden");
}

async function sendRaceCmd(action, value) {
    await apiJson("/api/race/command", {
        method: "POST",
        body: JSON.stringify({ action: action, value: value || null })
    });
}

function startRaceTimer(seconds) {
    const flagEl = document.getElementById("prep-flag");
    sendRaceCmd("START_TIMER", { seconds: seconds, prep_flag: flagEl ? flagEl.value : "P" });
}

function updateWind() {
    const mode = document.getElementById("wind-mode").value || "AUTO";
    const dir = Number(document.getElementById("wind-dir").value || 180);
    const speed = Number(document.getElementById("wind-spd").value || 8.5);
    const ovrEl = document.getElementById("wind-sensor-ovr");
    const sensor_override = Boolean(ovrEl && ovrEl.checked);
    sendRaceCmd("SET_WIND", { mode: mode, dir: dir, speed: speed, sensor_override: sensor_override });
}

function switchTab(tabName) {
    activeTab = tabName;
    document.querySelectorAll(".tab-btn").forEach(function (b) {
        b.classList.toggle("active", b.dataset.tab === tabName);
    });
    document.querySelectorAll(".tab-content").forEach(function (c) {
        c.classList.toggle("active", c.id === "tab-" + tabName);
    });
    if (tabName === "replay") refreshTrackList();
    if (tabName === "office") openOfficeModal();
}

function toggle3DPitch() {
    is3DPitch = !is3DPitch;
    const mapEl = document.getElementById("map");
    if (mapEl) {
        mapEl.style.transformOrigin = "50% 60%";
        mapEl.style.transform = is3DPitch ? "perspective(1050px) rotateX(40deg) scale(1.28)" : "none";
        mapEl.style.transition = "transform 0.4s cubic-bezier(0.22, 1, 0.36, 1)";
    }
    const btn = document.getElementById("btn-pitch");
    if (btn) btn.classList.toggle("active", is3DPitch);
    setTimeout(function () { map.invalidateSize(); }, 420);
}

function toggleFollowLeader() {
    followLeader = !followLeader;
    const btn = document.getElementById("btn-follow");
    if (btn) btn.classList.toggle("active", followLeader);
}

function applyMapBackground() {
    const mode = document.getElementById("bg-mode").value;
    const mapDiv = document.getElementById("map");
    const solidCol = document.getElementById("solid-bg-color").value || "#0a2540";
    map.removeLayer(tileSat);
    map.removeLayer(tileOsm);
    if (mode === "SATELLITE") {
        tileSat.addTo(map);
        mapDiv.style.background = "#0a2540";
    } else if (mode === "DARK") {
        tileOsm.addTo(map);
        mapDiv.style.background = "#0f172a";
    } else if (mode === "CHROMA") {
        mapDiv.style.background = "#00FF00";
    } else {
        mapDiv.style.background = solidCol;
    }
}

function toggleHudVisibility() {
    const show = document.getElementById("lyr-hud").checked;
    document.querySelectorAll(".broadcast-hud").forEach(function (el) {
        el.style.display = show ? "" : "none";
    });
}

async function cfgCourse(payload) {
    await apiJson("/api/course/config", { method: "POST", body: JSON.stringify(payload) });
}

function removeLastMark() {
    const marks = Object.keys((lastState && lastState.race && lastState.race.marks) || {}).filter(function (k) {
        return k.indexOf("mark_") === 0;
    });
    if (marks.length) cfgCourse({ del_mark: marks[marks.length - 1] });
}

function toggleBoundaryDraw() {
    const btn = document.getElementById("btn-draw-boundary");
    if (!drawingBoundary) {
        drawingBoundary = true;
        tempBoundaryPoints = new Array();
        if (btn) btn.textContent = "✔ Сохранить границу";
        setPickStatus("Кликайте углы акватории на карте...");
    } else {
        drawingBoundary = false;
        if (btn) btn.textContent = "⬡ Граница зоны";
        sendRaceCmd("SET_BOUNDARY", { points: tempBoundaryPoints });
        setPickStatus("Граница сохранена (" + tempBoundaryPoints.length + " точек)");
    }
}

function saveCourseRoute() {
    const seq = document.getElementById("course-seq-input").value || "";
    apiJson("/api/course/routes", { method: "POST", body: JSON.stringify({ sequence: seq }) });
}

function renderMarkButtons() {
    const box = document.getElementById("mark-buttons");
    if (!box) return;
    box.innerHTML = "";
    const marks = (lastState && lastState.race && lastState.race.marks) || {};
    Object.entries(marks).forEach(function (pair) {
        const k = pair[0], m = pair[1];
        const btn = mk("button", pickMarkKey === k ? "btn btn-mark picking btn-sm" : "btn btn-mark btn-sm", "📍 " + (m.name || k));
        btn.onclick = function () { startPickMark(k); };
        box.appendChild(btn);
    });
}

function startPickMark(key) {
    pickMarkKey = key;
    setPickStatus("Кликните на воде точку для установки: " + key);
    renderMarkButtons();
}

function renderOcsAlerts() {
    const box = document.getElementById("ocs-alerts-box");
    if (!box) return;
    box.innerHTML = "";
    const boats = Object.values((lastState && lastState.boats) || {}).filter(function (b) { return Boolean(b.auto_ocs_flag); });
    if (!boats.length) {
        box.textContent = "Нарушений линии старта нет.";
        return;
    }
    boats.forEach(function (b) {
        const row = mk("div", "", "", "display:flex;justify-content:space-between;align-items:center;padding:4px 0;border-bottom:1px solid #334155;");row.appendChild(mk("span", "", b.auto_ocs_flag + " · " + b.sail_number + " (" + b.helm_name + ")", "color:#f87171;font-weight:700;"));
const clrBtn = mk("button", "btn btn-secondary btn-xs", "Снять");
clrBtn.onclick = function () { sendRaceCmd("CLEAR_OCS", { boat_id: b.client_id }); };
row.appendChild(clrBtn);
box.appendChild(row);
});
}


function haversineM(lat1, lon1, lat2, lon2) {
    const R = 6371000.0;
    const p1 = lat1 * Math.PI / 180.0, p2 = lat2 * Math.PI / 180.0;
    const dp = (lat2 - lat1) * Math.PI / 180.0, dl = (lon2 - lon1) * Math.PI / 180.0;
    const a = Math.sin(dp / 2) * Math.sin(dp / 2) + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) * Math.sin(dl / 2);
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function destLatLon(lat, lon, brngDeg, distM) {
    const R = 6371000.0, p1 = lat * Math.PI / 180.0, l1 = lon * Math.PI / 180.0, t = brngDeg * Math.PI / 180.0;
    const p2 = Math.asin(Math.sin(p1) * Math.cos(distM / R) + Math.cos(p1) * Math.sin(distM / R) * Math.cos(t));
    const l2 = l1 + Math.atan2(Math.sin(t) * Math.sin(distM / R) * Math.cos(p1), Math.cos(distM / R) - Math.sin(p1) * Math.sin(p2));
    return [p2 * 180.0 / Math.PI, l2 * 180.0 / Math.PI];
}

function rankFleet(boats) {
    const m1 = lastState && lastState.race && lastState.race.marks && lastState.race.marks.mark_1;
    return boats.slice().sort(function (a, b) {
        const ta = a.telemetry || {}, tb = b.telemetry || {};
        if (m1 && ta.lat && tb.lat) return haversineM(ta.lat, ta.lon, m1.lat, m1.lon) - haversineM(tb.lat, tb.lon, m1.lat, m1.lon);
        return Number(tb.sog || tb.sog_kts || 0) - Number(ta.sog || ta.sog_kts || 0);
    });
}

function formatGap(meters, sogKts, boatClass) {
    const unit = (document.getElementById("chain-units") && document.getElementById("chain-units").value) || "M";
    if (meters < 0.5) return "LEADER";
    if (unit === "LOA") return "+" + (meters / (BOAT_LOA_MAP[boatClass] || 2.31)).toFixed(1) + " LOA";
    if (unit === "SEC") return "+" + (meters / Math.max(0.5, sogKts * 0.5144)).toFixed(1) + " с";
    return "+" + Math.round(meters) + " м";
}

function renderFleetAndHud() {
    const list = document.getElementById("fleet-list");
    const hudLb = document.getElementById("hud-leaderboard");
    if (!list) return;
    list.innerHTML = "";
    if (hudLb) hudLb.innerHTML = "";
    const rawBoats = Object.values((lastState && lastState.boats) || {});
    if (!rawBoats.length) {
        list.appendChild(mk("div", "empty-hint", "Ожидание телеметрии яхт..."));
        return;
    }
    const ranked = rankFleet(rawBoats);
    const lt = ranked[0].telemetry || {};
    if (followLeader && lt.lat && lt.lon) map.panTo([lt.lat, lt.lon]);

    ranked.forEach(function (b, idx) {
        const t = b.telemetry || {};
        const sog = Number(t.sog || t.sog_kts || 0);
        const dist = (idx === 0 || !lt.lat || !t.lat) ? 0 : haversineM(lt.lat, lt.lon, t.lat, t.lon);
        const gapStr = formatGap(dist, sog, b.boat_class);

        if (hudLb && idx < 8) {
            const hrow = mk("div", "hud-row");
            hrow.appendChild(mk("span", "hud-pos", idx + 1));
            hrow.appendChild(mk("span", "hud-sail", b.sail_number));
            if (b.auto_ocs_flag) hrow.appendChild(mk("span", "hud-pen", b.auto_ocs_flag));
            else if (b.active_penalty_turns > 0) hrow.appendChild(mk("span", "hud-pen", "P:" + b.active_penalty_turns));
            hrow.appendChild(mk("span", "hud-gap", gapStr));
            hudLb.appendChild(hrow);
        }

        const card = mk("div", "boat-card" + (b.auto_ocs_flag ? " ocs-card" : ""));
        const top = mk("div", "boat-card-top");
        const title = mk("div", "boat-title");
        title.appendChild(mk("span", "status-dot status-" + b.connection_status));
        title.appendChild(mk("span", "", "#" + (idx + 1) + " " + b.sail_number));
        if (b.auto_ocs_flag) title.appendChild(mk("span", "hud-pen", b.auto_ocs_flag));
        top.appendChild(title);
        top.appendChild(mk("span", "", gapStr));
        card.appendChild(top);
        card.appendChild(mk("div", "", b.helm_name + " · " + b.boat_class + " · 🔋" + b.battery + "%", "font-size:11px;color:#94a3b8;margin-bottom:5px;"));
        const mgrid = mk("div", "boat-metrics");
        const m1 = mk("div", "", sog.toFixed(1) + " уз"); m1.prepend(mk("span", "", "СКОР."));
        const m2 = mk("div", "", (sog * 1.852).toFixed(1)); m2.prepend(mk("span", "", "КМ/Ч"));
        const m3 = mk("div", "", Math.round(t.cog || t.cog_deg || 0) + "°"); m3.prepend(mk("span", "", "КУРС"));
        const m4 = mk("div", "", Math.round(t.heel || 0) + "°"); m4.prepend(mk("span", "", "КРЕН"));
        mgrid.appendChild(m1); mgrid.appendChild(m2); mgrid.appendChild(m3); mgrid.appendChild(m4);
        card.appendChild(mgrid);
        list.appendChild(card);
    });
}

function metersToPx(meters, lat) {
    const z = map.getZoom();
    const mPerPx = 156543.03392 * Math.cos((lat || 56.09) * Math.PI / 180.0) / Math.pow(2, z);
    return Math.max(14, Math.round(meters / mPerPx));
}

function buildBoatSvgIcon(boat, rankIdx, color, windDir, gapText, dispPos) {
    const t = dispPos || boat.telemetry || {};
    const cog = Number(t.cog || t.cog_deg || 0);
    const heel = Number(t.heel || 0);
    const kmh = (Number(t.sog || t.sog_kts || 0) * 1.852).toFixed(1);
    const clsName = boat.boat_class || "Оптимист";
    const loaM = BOAT_LOA_MAP[clsName] || 2.31;
    const sz = Math.max(20, Math.min(96, metersToPx(loaM, t.lat)));
    const half = Math.round(sz / 2);

    const relWind = ((cog - windDir + 540) % 360) - 180;
    const absTwa = Math.abs(relWind);
    const isPort = relWind >= 0;
    const trimDeg = Math.min(78, Math.max(18, (absTwa / 180.0) * 82.0));
    const sailAngle = isPort ? -trimDeg : trimDeg;
    const tackEdge = isPort ? "#ef4444" : "#22c55e";
    const heelShift = Math.max(-4, Math.min(4, heel * 0.22));

    // Коэффициент 3D-перспективы (0 при виде сверху -> 1 при наклоне камеры к горизонту)
    const pRatio = Math.min(1.0, camPitchDeg / 65.0);
    const invYaw = -camYawDeg;
    const invPitch = -Math.round(camPitchDeg * 0.88);
    const mastH = Math.round(sz * (0.65 + pRatio * 0.85));

    const isPen = Boolean(boat.auto_ocs_flag || boat.active_penalty_turns > 0);
    const badgeBg = isPen ? "rgba(185,28,28,0.92)" : (rankIdx === 0 ? "rgba(6,78,59,0.92)" : "rgba(15,23,42,0.88)");
    const borderCol = isPen ? "#fca5a5" : (rankIdx === 0 ? "#facc15" : color);
    const star = rankIdx === 0 ? "★" : "";

    // 1. Плоский водный слой (тень, кильватер, 3D-корпус лодки)
    const hullSvg = "<svg width='" + sz + "' height='" + sz + "' viewBox='-28 -28 56 56' style='overflow:visible;display:block;'>" +
        "<g transform='rotate(" + cog + ")'>" +
        "<ellipse cx='" + (4 + heelShift) + "' cy='5' rx='10' ry='23' fill='rgba(0,0,0,0.65)'/>" +
        "<path d='M -4,20 L -9,28 L 9,28 L 4,20 Z' fill='rgba(255,255,255,0.32)'/>" +
        "<path d='M 0,-25 C 10,-13 11,7 7.5,21 L -7.5,21 C -11,7 -10,-13 0,-25 Z' fill='#090d16' stroke='#ffffff' stroke-width='1.8'/>" +
        "<path d='M 0,-23 C 8.5,-12 9.5,6 6.5,19.5 L -6.5,19.5 C -9.5,6 -8.5,-12 0,-23 Z' fill='" + color + "'/>" +
        "<path d='M 0,-17 C 4.5,-8 5.5,5 3.8,17 L -3.8,17 C -5.5,5 -4.5,-8 0,-17 Z' fill='#0f172a' stroke='rgba(255,255,255,0.4)' stroke-width='0.9'/>" +
        "</g></svg>";

    // 2. Вертикальный 3D-парус (при наклоне камеры стоит вертикально над водой и не сплющивается!)
    const sailDir = isPort ? -1 : 1;
    const sailBillSvg = "<svg width='" + sz + "' height='" + mastH + "' viewBox='-24 -" + mastH + " 48 " + mastH + "' style='overflow:visible;display:block;'>" +
        "<line x1='0' y1='0' x2='0' y2='-" + (mastH - 4) + "' stroke='#f8fafc' stroke-width='2.2'/>" +
        "<path d='M 0,-" + (mastH - 5) + " Q " + (sailDir * 22) + ",-" + Math.round(mastH * 0.55) + " " + (sailDir * 18) + ",-6 L 0,-6 Z' fill='rgba(255,255,255,0.96)' stroke='" + tackEdge + "' stroke-width='2'/>" +
        "<line x1='0' y1='-" + Math.round(mastH * 0.65) + "' x2='" + (sailDir * 11) + "' y2='-" + Math.round(mastH * 0.62) + "' stroke='#64748b' stroke-width='1.1'/>" +
        "<line x1='0' y1='-" + Math.round(mastH * 0.35) + "' x2='" + (sailDir * 15) + "' y2='-" + Math.round(mastH * 0.32) + "' stroke='#64748b' stroke-width='1.1'/>" +
        "<polygon points='0,-" + (mastH - 4) + " " + (sailDir * 7) + ",-" + (mastH - 2) + " 0,-" + (mastH - 8) + "' fill='#facc15'/>" +
        "</svg>";

    const chkBadges = document.getElementById("lyr-badges");
    const showBadges = (!chkBadges || chkBadges.checked) && !classBadgeHidden[clsName];
    let mastTag = "";
    if (showBadges) {
        const parts = new Array();
        badgeFields.forEach(function (bf) {
            if (!bf.on) return;
            if (bf.key === "rank") parts.push("<span style='color:#38bdf8;'>" + star + (rankIdx + 1) + "</span>");
            else if (bf.key === "sail") parts.push("<b>" + boat.sail_number + "</b>");
            else if (bf.key === "speed") parts.push("<span style='color:#a7f3d0;'>" + kmh + "</span>");
            else if (bf.key === "gap") parts.push("<span>" + (gapText || "L") + "</span>");
            else if (bf.key === "cog") parts.push("<span>" + Math.round(cog) + "°</span>");
        });
        if (parts.length) {
            mastTag = "<div style='position:absolute;left:4px;bottom:" + (mastH + 2) + "px;pointer-events:none;'>" +
                "<div style='background:" + badgeBg + ";border:1px solid " + borderCol + ";border-radius:4px;padding:1px 4px;color:#fff;font-size:9px;line-height:1.15;white-space:nowrap;box-shadow:0 2px 6px rgba(0,0,0,0.9);'>" +
                parts.join(" · ") +
                "</div></div>";
        }
    }

    // Вертикальный контейнер компенсирует rotateX/rotateZ карты, оставаясь перпендикулярным воде
    const billboardHtml = "<div style='position:absolute;left:" + half + "px;top:" + half + "px;transform-origin:0 0;transform:rotateZ(" + invYaw + "deg) rotateX(" + invPitch + "deg);pointer-events:none;'>" +
        "<div style='position:absolute;left:-" + half + "px;bottom:0;'>" + sailBillSvg + "</div>" +
        mastTag +
        "</div>";

    return L.divIcon({
        className: "",
        html: "<div style='position:relative;width:" + sz + "px;height:" + sz + "px;'>" + hullSvg + billboardHtml + "</div>",
        iconSize: new Array(sz, sz),
        iconAnchor: new Array(half, half)
    });
}

function buildFlagSvg(code) {
    if (code === "CLASS") {
        return "<svg width='34' height='22' viewBox='0 0 34 22' style='border:1px solid #fff;box-shadow:0 2px 5px #000;'><rect width='34' height='22' fill='#ffffff'/><circle cx='17' cy='11' r='6' fill='none' stroke='#0284c7' stroke-width='2.5'/></svg>";
    }
    if (code === "P") {
        return "<svg width='34' height='22' viewBox='0 0 34 22' style='border:1px solid #fff;box-shadow:0 2px 5px #000;'><rect width='34' height='22' fill='#1d4ed8'/><rect x='10' y='6' width='14' height='10' fill='#ffffff'/></svg>";
    }
    if (code === "I") {
        return "<svg width='34' height='22' viewBox='0 0 34 22' style='border:1px solid #fff;box-shadow:0 2px 5px #000;'><rect width='34' height='22' fill='#facc15'/><circle cx='17' cy='11' r='5.5' fill='#090d16'/></svg>";
    }
    if (code === "Z") {
        return "<svg width='34' height='22' viewBox='0 0 34 22' style='border:1px solid #fff;box-shadow:0 2px 5px #000;'><polygon points='0,0 34,0 17,11' fill='#facc15'/><polygon points='34,0 34,22 17,11' fill='#1d4ed8'/><polygon points='34,22 0,22 17,11' fill='#dc2626'/><polygon points='0,22 0,0 17,11' fill='#090d16'/></svg>";
    }
    if (code === "U") {
        return "<svg width='34' height='22' viewBox='0 0 34 22' style='border:1px solid #fff;box-shadow:0 2px 5px #000;'><rect width='17' height='11' fill='#dc2626'/><rect x='17' width='17' height='11' fill='#ffffff'/><rect y='11' width='17' height='11' fill='#ffffff'/><rect x='17' y='11' width='17' height='11' fill='#dc2626'/></svg>";
    }
    if (code === "BLACK") {
        return "<svg width='34' height='22' viewBox='0 0 34 22' style='border:1px solid #fff;box-shadow:0 2px 5px #000;'><rect width='34' height='22' fill='#090d16'/></svg>";
    }
    if (code === "RECALL") {
        return "<svg width='34' height='22' viewBox='0 0 34 22' style='border:1px solid #fff;box-shadow:0 2px 5px #000;'><polygon points='0,0 34,11 0,22' fill='#1d4ed8'/><polygon points='4,5 22,11 4,17' fill='#facc15'/></svg>";
    }
    return "";
}

function buildCommitteeBoatIcon(isStart, race) {
    const ts = Number(race.start_timestamp || 0);
    const rem = ts ? (ts - Date.now() / 1000.0) : -1;
    const pFlag = String(race.prep_flag || "P").toUpperCase();
    const isRecall = race.status === "GENERAL_RECALL";
    const mObj = (race.marks && (isStart ? race.marks.rc_boat : race.marks.finish_rc)) || {};
    const sz = Math.max(20, Math.min(64, metersToPx(5.0, mObj.lat)));
    const half = Math.round(sz / 2);

    let flagsHtml = "";
    if (isStart) {
        let items = "";
        if (isRecall) items += buildFlagSvg("RECALL");
        else {
            if (rem > 0 && rem <= 300) items += buildFlagSvg("CLASS");
            if (rem > 60 && rem <= 240) items += buildFlagSvg(pFlag);
        }
        if (items) {
            flagsHtml = "<div style='position:absolute;left:" + half + "px;bottom:" + (sz - 4) + "px;display:flex;flex-direction:column;gap:3px;padding-left:3px;border-left:2.5px solid #e2e8f0;'>" + items + "</div>";
        }
    }
    const boatSvg = "<svg width='" + sz + "' height='" + sz + "' viewBox='-23 -23 46 46' style='overflow:visible;'>" +
        "<ellipse cx='3' cy='3' rx='10' ry='20' fill='rgba(0,0,0,0.5)'/>" +
        "<path d='M 0,-21 C 10,-12 11,5 9,19 L -9,19 C -11,5 -10,-12 0,-21 Z' fill='#f8fafc' stroke='#0284c7' stroke-width='2.2'/>" +
        "<path d='M -7,16 L 7,16 L 6,19 L -6,19 Z' fill='#334155'/>" +
        "<rect x='-5.5' y='-5' width='11' height='13' rx='2.5' fill='#0284c7' stroke='#e0f2fe' stroke-width='1'/>" +
        "<rect x='-4.5' y='-3' width='9' height='4.5' rx='1' fill='#38bdf8'/>" +
        "</svg>";
    return L.divIcon({
        className: "",
        html: "<div style='position:relative;width:" + sz + "px;height:" + sz + "px;cursor:grab;'>" + boatSvg + flagsHtml + "</div>",
        iconSize: new Array(sz, sz),
        iconAnchor: new Array(half, half)
    });
}

function buildBuoyBarrelIcon(key, lat) {
    const col = key === "start_pin" ? "#ef4444" : (key === "finish_pin" ? "#3b82f6" : "#f97316");
    const topCol = key === "start_pin" ? "#fca5a5" : (key === "finish_pin" ? "#93c5fd" : "#fde047");
    const dPx = Math.max(12, Math.min(30, metersToPx(0.5, lat)));
    const half = Math.round(dPx / 2);
    const invYaw = -camYawDeg;
    const invPitch = -Math.round(camPitchDeg * 0.88);
    const hPx = Math.round(dPx * (1.1 + (camPitchDeg / 75.0) * 0.9));
    const svg = "<div style='position:relative;width:" + dPx + "px;height:" + dPx + "px;'>" +
        "<div style='position:absolute;left:" + half + "px;top:" + half + "px;transform-origin:0 0;transform:rotateZ(" + invYaw + "deg) rotateX(" + invPitch + "deg);'>" +
        "<svg width='" + dPx + "' height='" + hPx + "' viewBox='-15 -" + (hPx + 6) + " 30 " + (hPx + 10) + "' style='position:absolute;left:-" + half + "px;bottom:0;overflow:visible;filter:drop-shadow(0 3px 4px rgba(0,0,0,0.85));'>" +
        "<ellipse cx='0' cy='2' rx='10' ry='4' fill='rgba(0,245,212,0.45)'/>" +
        "<path d='M -8,-" + hPx + " L -8,0 A 8,4 0 0,0 8,0 L 8,-" + hPx + " Z' fill='" + col + "' stroke='#ffffff' stroke-width='1.8'/>" +
        "<ellipse cx='0' cy='-" + hPx + "' rx='8' ry='4' fill='" + topCol + "' stroke='#ffffff' stroke-width='1.8'/>" +
        "<line x1='0' y1='-" + hPx + "' x2='0' y2='-" + (hPx + 8) + "' stroke='#ffffff' stroke-width='1.8'/>" +
        "<circle cx='0' cy='-" + (hPx + 9) + "' r='2.5' fill='#facc15'/>" +
        "</svg></div></div>";
    return L.divIcon({ className: "", html: svg, iconSize: new Array(dPx, dPx), iconAnchor: new Array(half, half) });
}

function buildZoneArrowIcon(roundSide) {
    const rot = roundSide === "STBD" ? "scale(-1,1)" : "";
    const svg = "<svg width='60' height='60' viewBox='-30 -30 60 60' style='transform:" + rot + ";opacity:0.9;'>" +
        "<path d='M -17,-8 A 19,19 0 1,0 15,-12' fill='none' stroke='#00f5d4' stroke-width='2.8' stroke-linecap='round'/>" +
        "<polygon points='15,-17 22,-10 12,-7' fill='#00f5d4'/>" +
        "</svg>";
    return L.divIcon({ className: "", html: svg, iconSize: new Array(60, 60), iconAnchor: new Array(30, 30) });
}

function redrawAllLayers() {
    if (!lastState) return;
    arLayerGroup.clearLayers();
    const race = lastState.race || {};
    const marks = race.marks || {};
    const boats = rankFleet(Object.values(lastState.boats || {}));
    const chk = function (id) { const el = document.getElementById(id); return el ? el.checked : true; };
    const wDir = Number(race.wind_dir_deg || 0);

    const bnd = drawingBoundary ? tempBoundaryPoints : (race.boundary || new Array());
    if (chk("lyr-boundary") && bnd.length >= 2) {
        L.polygon(bnd, { color: "#00f5d4", weight: 4, opacity: 0.92, fillColor: "#00f5d4", fillOpacity: 0.04 }).addTo(arLayerGroup);
        if (bnd.length >= 4) {
            [100, 200, 300, 400, 500].forEach(function (d) {
                const pL = destLatLon(bnd[0][0], bnd[0][1], wDir, d);
                const pR = destLatLon(bnd[3][0], bnd[3][1], wDir, d);
                if (haversineM(bnd[0][0], bnd[0][1], pL[0], pL[1]) < haversineM(bnd[0][0], bnd[0][1], bnd[1][0], bnd[1][1])) {
                    L.marker(pL, { icon: L.divIcon({ className: "", html: "<span style='color:#00f5d4;font-weight:800;font-size:10px;text-shadow:0 1px 3px #000;'>" + d + "</span>", iconSize: new Array(28, 12) }) }).addTo(arLayerGroup);
                    L.marker(pR, { icon: L.divIcon({ className: "", html: "<span style='color:#00f5d4;font-weight:800;font-size:10px;text-shadow:0 1px 3px #000;'>" + d + "</span>", iconSize: new Array(28, 12) }) }).addTo(arLayerGroup);
                }
            });
        }
    }

    if (marks.rc_boat && marks.start_pin) {
        const hasOcs = boats.some(function (b) { return Boolean(b.auto_ocs_flag); });
        const lineCol = hasOcs ? "#ef4444" : "#00f5d4";L.polyline([[marks.rc_boat.lat, marks.rc_boat.lon], [marks.start_pin.lat, marks.start_pin.lon]], { color: lineCol, weight: 5 }).addTo(arLayerGroup);
const len = Math.round(haversineM(marks.rc_boat.lat, marks.rc_boat.lon, marks.start_pin.lat, marks.start_pin.lon));
L.marker([(marks.rc_boat.lat + marks.start_pin.lat) / 2, (marks.rc_boat.lon + marks.start_pin.lon) / 2], {
icon: L.divIcon({ className: "", html: "STARTЛИНИЯ · " + len + " м", iconSize: new Array(130, 44), iconAnchor: new Array(65, 22) })
}).addTo(arLayerGroup);
if (chk("lyr-laylines")) {
[50, 100, 150, 200].forEach(function (distStep) {
const pA = destLatLon(marks.rc_boat.lat, marks.rc_boat.lon, (wDir + 180) % 360, distStep);
const pB = destLatLon(marks.start_pin.lat, marks.start_pin.lon, (wDir + 180) % 360, distStep);
L.polyline([pA, pB], { color: "#ffffff", weight: 1.5, dashArray: "6,8", opacity: 0.45 }).addTo(arLayerGroup);
L.marker([(pA[0] + pB[0]) / 2, (pA[1] + pB[1]) / 2], {
icon: L.divIcon({ className: "", html: "" + distStep + " м", iconSize: new Array(44, 14) })
}).addTo(arLayerGroup);
});
}
}
if (marks.finish_rc && marks.finish_pin) {
const fPts = [[marks.finish_rc.lat, marks.finish_rc.lon], [marks.finish_pin.lat, marks.finish_pin.lon]];
L.polyline(fPts, { color: "#ffffff", weight: 7, opacity: 0.95 }).addTo(arLayerGroup);
L.polyline(fPts, { color: "#0f172a", weight: 7, dashArray: "8,8", opacity: 0.95 }).addTo(arLayerGroup);
L.marker([(marks.finish_rc.lat + marks.finish_pin.lat) / 2, (marks.finish_rc.lon + marks.finish_pin.lon) / 2], {
icon: L.divIcon({ className: "", html: "FINISH", iconSize: new Array(70, 20) })
}).addTo(arLayerGroup);
}
if (chk("lyr-laylines") && marks.mark_1) {
const m1 = [marks.mark_1.lat, marks.mark_1.lon];
L.polyline([m1, destLatLon(m1[0], m1[1], (wDir + 135) % 360, 650)], { color: "#ef4444", weight: 2.2, dashArray: "6,6", opacity: 0.85 }).addTo(arLayerGroup);
L.polyline([m1, destLatLon(m1[0], m1[1], (wDir + 225) % 360, 650)], { color: "#22c55e", weight: 2.2, dashArray: "6,6", opacity: 0.85 }).addTo(arLayerGroup);
}
if (chk("lyr-wind") && marks.mark_1) {
const flowDeg = (wDir + 180) % 360;
for (let r = -3; r <= 2; r++) {
for (let c = -2; c <= 2; c++) {
const glat = marks.mark_1.lat - 0.0015 + r * 0.0014;
const glon = marks.mark_1.lon + c * 0.0022;
const wSvg = "";
L.marker([glat, glon], { icon: L.divIcon({ className: "", html: wSvg, iconSize: new Array(28, 28), iconAnchor: new Array(14, 14) }), interactive: false }).addTo(arLayerGroup);
}
}
}
Object.entries(marks).forEach(function (pair) {
const k = pair[0], m = pair[1];
if (!m || !m.lat || !m.lon) return;
const isVessel = (k === "rc_boat" || k === "finish_rc");
const iconObj = isVessel ? buildCommitteeBoatIcon(k === "rc_boat", race) : buildBuoyBarrelIcon(k);
const mMarker = L.marker([m.lat, m.lon], { icon: iconObj, draggable: true }).bindTooltip(m.name || k).addTo(arLayerGroup);
mMarker.on("dragend", function (ev) {
const pos = ev.target.getLatLng();
sendRaceCmd("UPDATE_MARK", { key: k, lat: Number(pos.lat.toFixed(6)), lon: Number(pos.lng.toFixed(6)) });
});
if (chk("lyr-zones") && k.indexOf("mark_") === 0) {
const zRad = 3 * 2.31;
const inZone = boats.some(function (b) {
const t = b.telemetry || {};
return t.lat && t.lon && haversineM(t.lat, t.lon, m.lat, m.lon) <= zRad * 2.5;
});
L.circle([m.lat, m.lon], {
radius: zRad * 2.2,
color: inZone ? "#facc15" : "#00f5d4",
weight: inZone ? 3.5 : 2.5,
fillColor: "#00f5d4",
fillOpacity: inZone ? 0.22 : 0.12
}).addTo(arLayerGroup);
L.marker([m.lat, m.lon], { icon: buildZoneArrowIcon(m.round || "PORT"), interactive: false }).addTo(arLayerGroup);
}
});
const palette = ["#00f5d4", "#22c55e", "#facc15", "#e879f9", "#fb7185", "#38bdf8"];
boats.forEach(function (b, idx) {
const t = b.telemetry || {};
if (!t.lat || !t.lon) return;
const col = b.auto_ocs_flag ? "#ef4444" : palette[idx % palette.length];
if (chk("lyr-trails") && boatTrails[b.client_id] && boatTrails[b.client_id].length > 1) {
const rawPts = boatTrails[b.client_id] || new Array();
            if (rawPts.length >= 2) {
                const maxTailM = 25.0 * (BOAT_LOA_MAP[b.boat_class || "Оптимист"] || 2.31);
                const tailPts = new Array(rawPts.at(-1));
                let accM = 0;
                for (let k = rawPts.length - 2; k >= 0; k--) {
                    const pNext = rawPts.at(k + 1), pCur = rawPts.at(k);
                    const segM = haversineM(pNext.at(0), pNext.at(1), pCur.at(0), pCur.at(1));
                    if (accM + segM > maxTailM) break;
                    accM += segM;
                    tailPts.unshift(pCur);
                }
                if (tailPts.length >= 2) {
                    L.polyline(tailPts, { color: col, weight: 1.0, opacity: 0.35, lineJoin: "round" }).addTo(arLayerGroup);
                }
            }
}
const lt0 = boats.at(0) && boats.at(0).telemetry;
const d0 = (idx === 0 || !lt0 || !lt0.lat) ? 0 : haversineM(lt0.lat, lt0.lon, t.lat, t.lon);
const gStr = formatGap(d0, Number(t.sog || 0), b.boat_class);
const sp = smoothBoatPos[b.client_id] || t; L.marker([sp.lat || t.lat, sp.lon || t.lon], { icon: buildBoatSvgIcon(b, idx, col, wDir, gStr, sp) }).addTo(arLayerGroup);
});
}
function syncRrsSelectors() {
const selA = document.getElementById("rrs-boat-a"), selB = document.getElementById("rrs-boat-b");
if (!selA || !selB) return;
const boats = Object.values((lastState && lastState.boats) || {});
if (selA.options.length - 1 === boats.length) return;
const curA = selA.value, curB = selB.value;
[selA, selB].forEach(function (s) {
s.innerHTML = "";
const def = mk("option", "", "Выбрать яхту..."); def.value = "";
s.appendChild(def);
boats.forEach(function (b) {
const o = mk("option", "", b.sail_number + " (" + b.boat_class + ")"); o.value = b.client_id;
s.appendChild(o);
});
});
selA.value = curA; selB.value = curB;
}
function updateRrsAnalysis() {
const out = document.getElementById("rrs-output");
const selA = document.getElementById("rrs-boat-a"), selB = document.getElementById("rrs-boat-b");
if (!out || !selA || !selB || !lastState) return;
const boats = lastState.boats || {};
const a = boats[selA.value], b = boats[selB.value];
if (!a || !b || !a.telemetry || !b.telemetry) {
out.textContent = "Выберите две яхты для анализа правил 10, 11/12/17 и зоны 3×LOA (Пр. 18).";
return;
}
const distM = haversineM(a.telemetry.lat, a.telemetry.lon, b.telemetry.lat, b.telemetry.lon);
const loa = BOAT_LOA_MAP[a.boat_class] || 2.31;
const wDir = Number((lastState.race && lastState.race.wind_dir_deg) || 180);
const tack = function (c) { return (((c - wDir + 540) % 360) - 180) >= 0 ? "ЛЕВЫЙ ГАЛС" : "ПРАВЫЙ ГАЛС"; };
const tA = tack(Number(a.telemetry.cog || 0)), tB = tack(Number(b.telemetry.cog || 0));
const rule = tA !== tB ? "Пр. 10 ППГ: яхта левого галса сторонится правого." : "Пр. 11/12 ППГ: подветренная или чисто впереди идущая имеет право дороги.";
out.textContent = "Дистанция: " + distM.toFixed(1) + " м (" + (distM / loa).toFixed(1) + " LOA) | " + a.sail_number + ": " + tA + " · " + b.sail_number + ": " + tB + " | " + rule;
}
async function sendUmpireDecision() {
const sail = (document.getElementById("ump-sail").value || "").trim().toUpperCase();
const flag = document.getElementById("ump-flag").value || "RED_1";
const rule = document.getElementById("ump-rule").value || "ППГ";
if (!sail) return;
const turns = flag === "RED_1" ? 1 : (flag === "RED_2" ? 2 : 0);
await sendRaceCmd("UMPIRE_DECISION", { sail_number: sail, flag: flag, turns: turns, rule: rule });
document.getElementById("ump-sail").value = "";
}
function openOfficeModal() {
const m = document.getElementById("office-modal");
if (m) m.classList.remove("hidden");
loadOfficeData();
}
function closeOfficeModal() {
const m = document.getElementById("office-modal");
if (m) m.classList.add("hidden");
}
function switchOfficeTab(sub) {
activeOfficeSubTab = sub;
document.querySelectorAll(".office-tab-btn").forEach(function (b) { b.classList.toggle("active", b.dataset.sub === sub); });
loadOfficeData();
}
async function createNewRegatta() {
const name = prompt("Название новой регаты:", "Кубок оз. Синара 2026");
if (!name) return;
const res = await apiJson("/api/regattas", { method: "POST", body: JSON.stringify({ name: name }) });
activeRegattaId = res.regatta_id;
loadOfficeData();
}
let srLiveFinishTimer = null;
let srLiveFinishStart = 0;

function formatElapsedSec(sec) {
    const s = Math.max(0, Math.floor(sec));
    const hh = String(Math.floor(s / 3600)).padStart(2, "0");
    const mm = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
    const ss = String(s % 60).padStart(2, "0");
    return hh + ":" + mm + ":" + ss;
}

async function loadOfficeData() {
    const box = document.getElementById("office-body");
    if (!box) return;
    box.innerHTML = "";
    try {
        const regListRes = await apiJson("/api/all_regattas");
        const regList = regListRes.regattas || new Array();
        if (regList.length && !regList.some(function (r) { return r.id === activeRegattaId; })) {
            activeRegattaId = regList.at(0).id;
        }

        // Верхняя панель меню SailingRaces (Регата | Страница | Расчеты | Флоты | Документы | Справочники | Сервис)
        const menuBar = mk("div", "row-inline", "", "margin-bottom:10px;padding:8px 12px;background:#1e293b;border-radius:8px;justify-content:space-between;flex-wrap:wrap;gap:8px;");
        const leftMenu = mk("div", "row-inline", "", "flex-wrap:wrap;");
        leftMenu.appendChild(mk("span", "", "Регата:", "font-weight:bold;color:#38bdf8;"));
        const regSel = mk("select", "dark-input", "", "min-width:250px;");
        regList.forEach(function (rg) {
            const o = mk("option", "", "#" + rg.id + " · " + rg.name + (rg.place ? " (" + rg.place + ")" : ""));
            o.value = rg.id;
            if (rg.id === activeRegattaId) o.selected = true;
            regSel.appendChild(o);
        });
        regSel.onchange = function () { activeRegattaId = Number(regSel.value); selectedClassId = null; selectedRaceId = null; loadOfficeData(); };
        leftMenu.appendChild(regSel);

        const bRecalc = mk("button", "btn btn-secondary btn-sm", "↻ Пересчет (Ctrl+R)");
        bRecalc.onclick = function () { loadOfficeData(); pushBroadcastCard("РАСЧЕТЫ", "Результаты пересчитаны по ППГ 2025–2028", "velocity"); };
        leftMenu.appendChild(bRecalc);

        const bCalc = mk("button", "btn btn-secondary btn-sm", "⏱ Калькулятор времени");
        bCalc.onclick = function () {
            const et = prompt("Введите чистое время прохождения ET (сек):", "1840");
            const k = prompt("Введите гоночный балл / коэффициент ToT (например 1.045):", "1.045");
            if (et && k) alert("Исправленное время CT = " + (Number(et) * Number(k)).toFixed(2) + " сек (" + formatElapsedSec(Number(et) * Number(k)) + ")");
        };
        leftMenu.appendChild(bCalc);

        menuBar.appendChild(leftMenu);
        menuBar.appendChild(mk("span", "hint-lbl", "SailingRaces Engine v3.0 · ППГ 2025–2028"));
        box.appendChild(menuBar);

        const full = await apiJson("/api/regattas/" + activeRegattaId + "/full");
        const reg = full.regatta || {};
        const classes = full.classes || new Array();
        const entries = full.entries || new Array();
        const races = full.races || new Array();
        if (!selectedClassId && classes.length) selectedClassId = classes.at(0).id;
        if (!selectedRaceId && races.length) selectedRaceId = races.at(0).id;

        if (activeOfficeSubTab === "params") {
            const wrap = mk("div", "", "", "display:grid;grid-template-columns:1.25fr 1fr;gap:16px;");
            const left = mk("div", "panel-section");
            left.appendChild(mk("h3", "", "Параметры регаты и Настройки работы программы"));
            const addInp = function (id, lbl, val) {
                left.appendChild(mk("label", "hint-lbl", lbl));
                const inp = mk("input", "dark-input", "", "margin-bottom:8px;");
                inp.id = id; inp.value = val || "";
                left.appendChild(inp);
            };
            addInp("off-name", "Название регаты:", reg.name);
            addInp("off-place", "Место проведения / Акватория:", reg.place);
            addInp("off-dates", "Даты проведения:", reg.dates);
            addInp("off-cj", "Председатель Гоночного комитета (ГК):", reg.chief_judge_name);
            addInp("off-cs", "Главный секретарь:", reg.chief_secretary_name);

            const rowSys = mk("div", "row-inline", "", "margin:8px 0;");
            const selType = mk("select", "dark-input");
            [["SPORT", "Спортивные яхты (Линейная ППГ)"], ["CRUISER", "Крейсерские яхты (ORC / RS-2000 / УПО / PY)"], ["CUP", "Кубок класса (S = K × G)"]].forEach(function (t) {
                const o = mk("option", "", t.at(1)); o.value = t.at(0); selType.appendChild(o);
            });
            const sel1st = mk("select", "dark-input");
            [["1.0", "За 1-е место: 1.0 очко (ППГ)"], ["0.75", "За 1-е место: 0.75 очка (Бонус)"]].forEach(function (t) {
                const o = mk("option", "", t.at(1)); o.value = t.at(0); sel1st.appendChild(o);
            });
            rowSys.appendChild(selType); rowSys.appendChild(sel1st);
            left.appendChild(rowSys);

            const chkBox = mk("div", "", "", "margin:8px 0;display:flex;flex-direction:column;gap:5px;font-size:12px;color:#cbd5e1;");
            [
                "Автоматически загружать последнюю регату при старте",
                "Автоматически пересчитывать результаты при изменении параметров",
                "При вводе протоколов защищать колонки «Название яхты», «Класс», «Страна»",
                "Если обнаружены яхты с одинаковым парусом — выводить окно выбора",
                "Красить строки/ФИО в цвет флота (Жёлтый / Синий / Красный / Зелёный)"
            ].forEach(function (txt) {
                const l = mk("label", "chk-row");
                const c = mk("input"); c.type = "checkbox"; c.checked = true;
                l.appendChild(c); l.appendChild(mk("span", "", txt));
                chkBox.appendChild(l);
            });
            left.appendChild(chkBox);

            const sbtn = mk("button", "btn btn-primary", "Применить и сохранить настройки (Ctrl+S)");
            sbtn.onclick = async function () {
                await apiJson("/api/regattas/" + activeRegattaId, {
                    method: "PATCH",
                    body: JSON.stringify({
                        name: document.getElementById("off-name").value,
                        place: document.getElementById("off-place").value,
                        dates: document.getElementById("off-dates").value,
                        chief_judge_name: document.getElementById("off-cj").value,
                        chief_secretary_name: document.getElementById("off-cs").value
                    })
                });
                pushBroadcastCard("ОФИС РЕГАТЫ", "Параметры регаты сохранены", "velocity");
            };
            left.appendChild(sbtn);

            const right = mk("div", "panel-section");
            right.appendChild(mk("h3", "", "Классы (Зачётные группы)"));
            const addRow = mk("div", "row-inline", "", "margin-bottom:10px;");
            const cinp = mk("input", "dark-input"); cinp.placeholder = "Название класса (Оптимист / Луч / 420 / Картер-30)";
            const cbtn = mk("button", "btn btn-success btn-sm", "+ Добавить класс");
            cbtn.onclick = async function () {
                if (!cinp.value) return;
                await apiJson("/api/regattas/" + activeRegattaId + "/classes", { method: "POST", body: JSON.stringify({ name: cinp.value }) });
                loadOfficeData();
            };
            addRow.appendChild(cinp); addRow.appendChild(cbtn); right.appendChild(addRow);
            classes.forEach(function (c) {
                const r = mk("div", "", "", "display:flex;justify-content:space-between;align-items:center;padding:7px;border-bottom:1px solid #1e293b;");
                r.appendChild(mk("b", "", c.name));
                const db = mk("button", "btn btn-danger btn-xs", "Удалить");
                db.onclick = async function () { await apiJson("/api/classes/" + c.id, { method: "DELETE" }); loadOfficeData(); };
                r.appendChild(db); right.appendChild(r);
            });
            wrap.appendChild(left); wrap.appendChild(right); box.appendChild(wrap);

        } else if (activeOfficeSubTab === "entries") {
            const tools = mk("div", "row-inline", "", "margin-bottom:10px;justify-content:space-between;flex-wrap:wrap;");
            const leftTools = mk("div", "row-inline");
            const bSnake = mk("button", "btn btn-secondary btn-sm", "Распределение по флотам «змейкой» (Ctrl+L)");
            bSnake.onclick = async function () {
                const nf = prompt("На сколько флотов разделить участников (2 или 4)?", "2");
                if (!nf) return;
                await apiJson("/api/regattas/" + activeRegattaId + "/distribute_fleets", { method: "POST", body: JSON.stringify({ num_fleets: Number(nf) }) });
                loadOfficeData();
            };
            const bSwap = mk("button", "btn btn-secondary btn-sm", "Таблица пересадок экипажей");
            bSwap.onclick = async function () {
                const sw = await apiJson("/api/regattas/" + activeRegattaId + "/swap_table?num_races=6");
                const txt = (sw.swaps || new Array()).map(function (r) { return "Гонка " + r.race + ": лодки [" + r.assignments.join(", ") + "]"; }).join(String.fromCharCode(10));
                alert("ТАБЛИЦА ПЕРЕСАДОК (6 гонок):" + String.fromCharCode(10) + + (txt || "Добавьте участников"));
            };
            leftTools.appendChild(bSnake); leftTools.appendChild(bSwap);
            tools.appendChild(leftTools);
            tools.appendChild(mk("span", "hint-lbl", "Заявлено экипажей: " + entries.length));
            box.appendChild(tools);
const form = mk("div", "row-inline", "", "margin-bottom:12px;flex-wrap:wrap;gap:6px;");
const sel = mk("select", "dark-input");
classes.forEach(function (c) { const o = mk("option", "", c.name); o.value = c.id; sel.appendChild(o); });
const iCountry = mk("input", "dark-input"); iCountry.value = "RUS"; iCountry.style.width = "60px";
const iSail = mk("input", "dark-input"); iSail.placeholder = "Парус (RUS 101)";
const iYacht = mk("input", "dark-input"); iYacht.placeholder = "Название яхты";
const iHelm = mk("input", "dark-input"); iHelm.placeholder = "ФИО Спортсмена";
const iYear = mk("input", "dark-input"); iYear.placeholder = "Г.р."; iYear.style.width = "70px";
const iRank = mk("select", "dark-input");
["б/р", "3ю", "2ю", "1ю", "III", "II", "I", "КМС", "МС", "МСМК", "ЗМС"].forEach(function (rk) { const o = mk("option", "", rk); o.value = rk; iRank.appendChild(o); });
const iCity = mk("input", "dark-input"); iCity.placeholder = "Город / СШОР";
const iCoach = mk("input", "dark-input"); iCoach.placeholder = "Тренер";
const iHcp = mk("input", "dark-input"); iHcp.placeholder = "Балл/PY"; iHcp.style.width = "75px";
const bAdd = mk("button", "btn btn-success", "+ Добавить участника");
bAdd.onclick = async function () {
if (!iSail.value) return;
await apiJson("/api/regattas/" + activeRegattaId + "/entries/extended", {
method: "POST",
body: JSON.stringify({
class_id: Number(sel.value || selectedClassId),
country: iCountry.value,
sail_number: iSail.value,
yacht_name: iYacht.value,
helm_name: iHelm.value,
birth_year: iYear.value,
rank_title: iRank.value,
city: iCity.value,
coach_name: iCoach.value,
handicap: Number(iHcp.value || 1.0)
})
});
loadOfficeData();
};
[sel, iCountry, iSail, iYacht, iHelm, iYear, iRank, iCity, iCoach, iHcp, bAdd].forEach(function (el) { form.appendChild(el); });
box.appendChild(form);
const tbl = mk("table", "sr-table");
const th = mk("tr");
["№", "Флот", "Страна", "Парус", "Название яхты", "ФИО Спортсмена", "Г.р.", "Разряд", "Город / Клуб", "Тренер", "Балл", "Удал."].forEach(function (h) { th.appendChild(mk("th", "", h)); });
tbl.appendChild(th);
entries.forEach(function (e, idx) {
const tr = mk("tr");
if (e.fleet === "Жёлтый") tr.style.background = "rgba(250,204,21,0.14)";
else if (e.fleet === "Синий") tr.style.background = "rgba(56,189,248,0.14)";
tr.appendChild(mk("td", "", idx + 1));
tr.appendChild(mk("td", "", e.fleet || "Общий"));
tr.appendChild(mk("td", "", e.country || "RUS"));
tr.appendChild(mk("td", "", e.sail_number));
tr.appendChild(mk("td", "", e.yacht_name || "-"));
tr.appendChild(mk("td", "", e.helm_name));
tr.appendChild(mk("td", "", e.birth_year || "-"));
tr.appendChild(mk("td", "", e.rank_title || "б/р"));
tr.appendChild(mk("td", "", e.city || "-"));
tr.appendChild(mk("td", "", e.coach_name || "-"));
tr.appendChild(mk("td", "", e.handicap || "1.0"));
const td = mk("td");
const db = mk("button", "btn btn-danger btn-xs", "X");
db.onclick = async function () { await apiJson("/api/entries/" + e.id, { method: "DELETE" }); loadOfficeData(); };
td.appendChild(db); tr.appendChild(td); tbl.appendChild(tr);
});
box.appendChild(tbl);
} else if (activeOfficeSubTab === "protocols") {
const topBar = mk("div", "row-inline", "", "margin-bottom:10px;justify-content:space-between;flex-wrap:wrap;");
const leftBar = mk("div", "row-inline");
const bAddRace = mk("button", "btn btn-success btn-sm", "+ Добавить гонку (Ins)");
bAddRace.onclick = async function () { await apiJson("/api/regattas/" + activeRegattaId + "/races", { method: "POST", body: "{}" }); loadOfficeData(); };
leftBar.appendChild(bAddRace);
const bTimer = mk("button", "btn btn-warning btn-sm", srLiveFinishTimer ? "⏹ Стоп секундомер финиша" : "⏱ Фиксация финиша в реальном времени (Ctrl+Shift+T)");
bTimer.onclick = function () {
if (srLiveFinishTimer) {
clearInterval(srLiveFinishTimer); srLiveFinishTimer = null;
} else {
srLiveFinishStart = Date.now();
srLiveFinishTimer = setInterval(function () {
const clk = document.getElementById("sr-live-clock");
if (clk) clk.textContent = "ET: " + formatElapsedSec((Date.now() - srLiveFinishStart) / 1000.0);
}, 500);
}
loadOfficeData();
};
leftBar.appendChild(bTimer);
const clkBadge = mk("span", "", srLiveFinishTimer ? "ET: 00:00:00" : "", "font-family:Consolas,monospace;font-weight:bold;color:#4ade80;");
clkBadge.id = "sr-live-clock";
leftBar.appendChild(clkBadge);
topBar.appendChild(leftBar);
box.appendChild(topBar);
// Главная таблица гонок SailingRaces (как на скриншотах 169-171)
const rTbl = mk("table", "sr-table", "", "margin-bottom:14px;");
const rTh = mk("tr");
["Действие", "Гонка", "Дата", "Классы", "Флаг Пр.30", "1. Зона", "2. Стартовый", "3. Финишный", "4. Протесты", "Погодные условия", "Комментарий", "Статус"].forEach(function (h) { rTh.appendChild(mk("th", "", h)); });
rTbl.appendChild(rTh);
races.forEach(function (rc) {
const tr = mk("tr");
if (rc.id === selectedRaceId) tr.style.background = "rgba(56,189,248,0.16)";
const tdAct = mk("td");
const bInc = mk("button", rc.included ? "btn btn-success btn-xs" : "btn btn-secondary btn-xs", rc.included ? "Включена" : "Исключена");
bInc.onclick = async function () {
await apiJson("/api/races/" + rc.id + "/meta", { method: "PATCH", body: JSON.stringify({ included: rc.included ? 0 : 1 }) });
loadOfficeData();
};
tdAct.appendChild(bInc);
tr.appendChild(tdAct);
tr.appendChild(mk("td", "", rc.name));
tr.appendChild(mk("td", "", rc.race_date || "Сегодня"));
tr.appendChild(mk("td", "", "(все)"));
tr.appendChild(mk("td", "", rc.prep_flag || "P"));
[["ZONE", "Зона"], ["START", "Старт"], ["FINISH", "Финиш"], ["PROTEST", "Протест"]].forEach(function (pr) {
const tdP = mk("td");
const bP = mk("button", (selectedRaceId === rc.id && selectedProtocolType === pr.at(0)) ? "btn btn-primary btn-xs" : "btn btn-secondary btn-xs", pr.at(1));
bP.onclick = function () { selectedRaceId = rc.id; selectedProtocolType = pr.at(0); loadOfficeData(); };
tdP.appendChild(bP);
tr.appendChild(tdP);
});
tr.appendChild(mk("td", "", rc.weather_info || "Сев. 10 уз"));
tr.appendChild(mk("td", "", rc.comment_text || "-"));
tr.appendChild(mk("td", "", rc.race_status || "Официальная"));
rTbl.appendChild(tr);
});
makeTableSortable(rTbl); box.appendChild(rTbl);
if (selectedRaceId) {
const pdata = await apiJson("/api/races/" + selectedRaceId + "/protocols");
const errData = await apiJson("/api/races/" + selectedRaceId + "/errors");
const rows = (pdata.protocols && pdata.protocols[selectedProtocolType]) || new Array();
const errs = errData.errors || new Array();
const edGrid = mk("div", "", "", "display:grid;grid-template-columns:1.5fr 1fr;gap:14px;");
const edLeft = mk("div", "panel-section");
edLeft.appendChild(mk("h3", "", "Протокол: " + selectedProtocolType + " (Гонка ID #" + selectedRaceId + ")"));
const quickAddRow = mk("div", "row-inline", "", "margin-bottom:8px;");
const qSail = mk("input", "dark-input"); qSail.placeholder = "Парус (RUS 101)";
const qPen = mk("select", "dark-input");
["", "OCS", "ZFP", "UFD", "BFD", "SCP", "DNF", "NSC", "DNS", "DNC", "RET", "DSQ", "DNE", "DGM", "DPI", "TLE", "RDG(a)", "RDG(b)", "RDG(c)"].forEach(function (cd) {
const o = mk("option", "", cd || "Чисто (OK)"); o.value = cd; qPen.appendChild(o);
});
const qBtn = mk("button", "btn btn-success btn-sm", "+ Фиксировать в протокол");
qBtn.onclick = async function () {
if (!qSail.value) return;
const tNow = srLiveFinishTimer ? formatElapsedSec((Date.now() - srLiveFinishStart) / 1000.0) : "";
const updated = rows.concat(new Array({ sail_number: qSail.value.toUpperCase(), penalty_code: qPen.value, finish_time: tNow }));
await apiJson("/api/races/" + selectedRaceId + "/protocols/" + selectedProtocolType, { method: "POST", body: JSON.stringify({ rows: updated }) });
loadOfficeData();
};
quickAddRow.appendChild(qSail); quickAddRow.appendChild(qPen); quickAddRow.appendChild(qBtn);
edLeft.appendChild(quickAddRow);
const pTbl = mk("table", "sr-table");
const pTh = mk("tr");
["Место/№", "Парус", "Штраф (ППГ-25)", "Время (ET)", "Удалить"].forEach(function (h) { pTh.appendChild(mk("th", "", h)); });
pTbl.appendChild(pTh);
rows.forEach(function (r, idx) {
const tr = mk("tr");
tr.appendChild(mk("td", "", idx + 1));
tr.appendChild(mk("td", "", r.sail_number));
tr.appendChild(mk("td", "", r.penalty_code || "-"));
tr.appendChild(mk("td", "", r.finish_time || "-"));
const tdDel = mk("td");
const bDel = mk("button", "btn btn-danger btn-xs", "X");
bDel.onclick = async function () {
const filtered = rows.filter(function (_, i) { return i !== idx; });
await apiJson("/api/races/" + selectedRaceId + "/protocols/" + selectedProtocolType, { method: "POST", body: JSON.stringify({ rows: filtered }) });
loadOfficeData();
};
tdDel.appendChild(bDel); tr.appendChild(tdDel); pTbl.appendChild(tr);
});
makeTableSortable(pTbl); edLeft.appendChild(pTbl);
const edRight = mk("div", "panel-section");
edRight.appendChild(mk("h3", "", "Контроль ошибок протоколов (SailingRaces)"));
if (!errs.length) {
edRight.appendChild(mk("div", "rrs-box", "✔ Ошибок в протоколах гонки не обнаружено. Все паруса сверены со списком участников."));
} else {
errs.forEach(function (er) {
edRight.appendChild(mk("div", "", "⚠ " + er, "color:#f87171;font-size:12px;padding:5px;border-bottom:1px solid #334155;"));
});
}
edGrid.appendChild(edLeft); edGrid.appendChild(edRight); box.appendChild(edGrid);
}
} else if (activeOfficeSubTab === "standings") {
const st = await apiJson("/api/regattas/" + activeRegattaId + "/standings/" + selectedClassId);
const bar = mk("div", "row-inline", "", "margin-bottom:10px;flex-wrap:wrap;");
const cSel = mk("select", "dark-input");
classes.forEach(function (c) { const o = mk("option", "", c.name); o.value = c.id; if (c.id === selectedClassId) o.selected = true; cSel.appendChild(o); });
cSel.onchange = function () { selectedClassId = Number(cSel.value); loadOfficeData(); };
const aCsv = mk("a", "btn btn-secondary btn-sm", "Отчёт ВФПС / SailingRaces (CSV)"); aCsv.href = "/api/regattas/" + activeRegattaId + "/export/" + selectedClassId + "?fmt=csv_utf8"; aCsv.target = "_blank";
const aHtml = mk("a", "btn btn-secondary btn-sm", "Печать в браузере (HTML)"); aHtml.href = "/api/regattas/" + activeRegattaId + "/export/" + selectedClassId + "?fmt=html"; aHtml.target = "_blank";
const aDoc = mk("a", "btn btn-primary btn-sm", "Официальный протокол MS Word (.docx)"); aDoc.href = "/api/regattas/" + activeRegattaId + "/export/" + selectedClassId + "?fmt=docx"; aDoc.target = "_blank";
bar.appendChild(cSel); bar.appendChild(aCsv); bar.appendChild(aHtml); bar.appendChild(aDoc); box.appendChild(bar);
const tbl = mk("table", "sr-table");
const th = mk("tr");
th.appendChild(mk("th", "", "Место"));
th.appendChild(mk("th", "", "Парус"));
th.appendChild(mk("th", "", "Рулевой"));
th.appendChild(mk("th", "", "Город / Клуб"));
(st.races || new Array()).forEach(function (rc) { th.appendChild(mk("th", "", rc.name)); });
th.appendChild(mk("th", "", "Всего"));
th.appendChild(mk("th", "", "Чистые"));
tbl.appendChild(th);
(st.standings || new Array()).forEach(function (r) {
const tr = mk("tr");
tr.appendChild(mk("td", "", r.place));
tr.appendChild(mk("td", "", r.sail_number));
tr.appendChild(mk("td", "", r.helm_name));
tr.appendChild(mk("td", "", r.city || "-"));
(r.race_cells || new Array()).forEach(function (cell) { tr.appendChild(mk("td", "", cell)); });
tr.appendChild(mk("td", "", r.total_points));
tr.appendChild(mk("td", "", r.net_points));
tbl.appendChild(tr);
});
box.appendChild(tbl);
} else {
const subGrid = mk("div", "", "", "display:grid;grid-template-columns:1fr 1fr;gap:16px;");
const leftDoc = mk("div", "panel-section");
leftDoc.appendChild(mk("h3", "", "Мерительная декларация и Справочник ВФПС"));
const mData = await apiJson("/api/regattas/" + activeRegattaId + "/measurements");
const mForm = mk("div", "row-inline", "", "margin-bottom:8px;flex-wrap:wrap;");
const mSail = mk("input", "dark-input"); mSail.placeholder = "Парус"; mSail.style.width = "100px";
const mStamp = mk("input", "dark-input"); mStamp.placeholder = "№ Штампа мерителя ВФПС";
const mWt = mk("input", "dark-input"); mWt.placeholder = "Вес одежды (кг)"; mWt.style.width = "110px";
const mBtn = mk("button", "btn btn-success btn-sm", "+ Записать акт");
mBtn.onclick = async function () {
if (!mSail.value) return;
await apiJson("/api/regattas/" + activeRegattaId + "/measurements", {
method: "POST",
body: JSON.stringify({ sail_number: mSail.value, measurer_stamp: mStamp.value, clothing_weight_kg: Number(mWt.value || 0), status: "PASSED" })
});
loadOfficeData();
};
mForm.appendChild(mSail); mForm.appendChild(mStamp); mForm.appendChild(mWt); mForm.appendChild(mBtn);
leftDoc.appendChild(mForm);
(mData.measurements || new Array()).forEach(function (it) {
leftDoc.appendChild(mk("div", "", it.sail_number + " · Штамп: " + (it.measurer_stamp || "-") + " · Вес: " + it.clothing_weight_kg + " кг (" + it.status + ")", "font-size:12px;padding:4px 0;border-bottom:1px solid #1e293b;"));
});
const rightDoc = mk("div", "panel-section");
rightDoc.appendChild(mk("h3", "", "Протестовые бланки ПК и Справочники"));
const pData = await apiJson("/api/regattas/" + activeRegattaId + "/protests");
const pForm = mk("div", "row-inline", "", "margin-bottom:8px;flex-wrap:wrap;");
const pInc = mk("input", "dark-input"); pInc.placeholder = "Истец"; pInc.style.width = "100px";
const pResp = mk("input", "dark-input"); pResp.placeholder = "Ответчик"; pResp.style.width = "100px";
const pRule = mk("input", "dark-input"); pRule.placeholder = "Пр. ППГ"; pRule.style.width = "100px";
const pBtn = mk("button", "btn btn-danger btn-sm", "+ Бланк протеста");
pBtn.onclick = async function () {
if (!pInc.value) return;
await apiJson("/api/regattas/" + activeRegattaId + "/protests", {
method: "POST",
body: JSON.stringify({ protestor_sail: pInc.value, protestee_sail: pResp.value, rule_cited: pRule.value })
});
loadOfficeData();
};
pForm.appendChild(pInc); pForm.appendChild(pResp); pForm.appendChild(pRule); pForm.appendChild(pBtn);
rightDoc.appendChild(pForm);
(pData.protests || new Array()).forEach(function (pr) {
rightDoc.appendChild(mk("div", "", pr.protestor_sail + " vs " + pr.protestee_sail + " (" + pr.rule_cited + ") — " + pr.decision, "font-size:12px;padding:4px 0;border-bottom:1px solid #1e293b;"));
});
subGrid.appendChild(leftDoc); subGrid.appendChild(rightDoc); box.appendChild(subGrid);
}
} catch (e) {
box.textContent = "Ошибка Офиса регаты: " + e.message;
}
}
async function refreshTrackList() {
const box = document.getElementById("track-list-box");
if (!box) return;
box.innerHTML = "";
const res = await apiJson("/api/tracks");
(res.tracks || new Array()).forEach(function (fn) {
const lbl = mk("label", "track-item");
const cb = mk("input"); cb.type = "checkbox"; cb.className = "trk-chk"; cb.value = fn; cb.checked = true;
lbl.appendChild(cb); lbl.appendChild(mk("span", "", fn));
box.appendChild(lbl);
});
}
async function loadSelectedTracks() {
const chks = Array.from(document.querySelectorAll(".trk-chk:checked")).map(function (el) { return el.value; });
if (!chks.length) return;
replayTracks = new Array();
const colors = ["#00f5d4", "#22c55e", "#facc15", "#e879f9", "#ef4444"];
for (let i = 0; i < chks.length; i++) {
const data = await apiJson("/api/tracks/" + encodeURIComponent(chks[i]));
replayTracks.push({ name: chks[i].replace(".json", ""), color: colors[i % colors.length], points: data.points || new Array() });
}
const maxLen = Math.max.apply(null, replayTracks.map(function (t) { return t.points.length; }));
const slider = document.getElementById("replay-slider");
if (slider) { slider.max = Math.max(0, maxLen - 1); slider.value = 0; }
replayIdx = 0;
const bar = document.getElementById("replay-bar");
if (bar) bar.classList.remove("hidden");
if (replayTracks[0] && replayTracks[0].points[0]) map.setView([replayTracks[0].points[0].lat, replayTracks[0].points[0].lon], 15);
drawReplayFrame();
}
function drawReplayFrame() {
replayLayerGroup.clearLayers();
replayTracks.forEach(function (trk) {
if (!trk.points.length) return;
const coords = trk.points.map(function (p) { return [p.lat, p.lon]; });
L.polyline(coords, { color: trk.color, weight: 2, opacity: 0.3 }).addTo(replayLayerGroup);
const idx = Math.min(replayIdx, trk.points.length - 1);
const sub = coords.slice(0, idx + 1);
if (sub.length > 1) L.polyline(sub, { color: trk.color, weight: 4, opacity: 0.95 }).addTo(replayLayerGroup);
const cur = trk.points[idx];
if (cur) {
L.circleMarker([cur.lat, cur.lon], { radius: 7, color: "#fff", fillColor: trk.color, fillOpacity: 1 }).addTo(replayLayerGroup);
L.marker([cur.lat, cur.lon], {
icon: L.divIcon({ className: "boat-callout", html: trk.name + " · " + (Number(cur.sog || 0) * 1.852).toFixed(1) + " км/ч", iconAnchor: [-10, 10] })
}).addTo(replayLayerGroup);
}
});
const tEl = document.getElementById("replay-time");
if (tEl) tEl.textContent = "00:" + String(Math.floor(replayIdx / 60)).padStart(2, "0") + ":" + String(replayIdx % 60).padStart(2, "0");
}
function toggleReplayPlay() {
const btn = document.getElementById("replay-play-btn");
if (replayPlaying) {
replayPlaying = false; clearInterval(replayTimer);
if (btn) btn.textContent = "▶ Старт";
} else {
replayPlaying = true;
if (btn) btn.textContent = "⏸ Пауза";
const spd = Number((document.getElementById("replay-speed") && document.getElementById("replay-speed").value) || 5);
replayTimer = setInterval(function () {
const slider = document.getElementById("replay-slider");
if (replayIdx >= (slider ? Number(slider.max) : 0)) { toggleReplayPlay(); return; }
replayIdx++;
if (slider) slider.value = replayIdx;
drawReplayFrame();
}, Math.max(40, Math.round(1000 / spd)));
}
}
function seekReplay(val) { replayIdx = Number(val); drawReplayFrame(); }
function closeReplay() {
replayPlaying = false; clearInterval(replayTimer); replayLayerGroup.clearLayers();
const bar = document.getElementById("replay-bar");
if (bar) bar.classList.add("hidden");
}
map.on("zoomend", redrawAllLayers);
connectWS();

function apply3DCameraTransform() {
    const mapEl = document.getElementById("map");
    if (!mapEl) return;
    camPitchDeg = 0;
    if (camYawDeg === 0) {
        mapEl.style.transform = "";
        mapEl.style.transformOrigin = "center center";
    } else {
        mapEl.style.transformOrigin = "50% 50%";
        mapEl.style.transform = "rotateZ(" + camYawDeg + "deg)";
    }
    const ind = document.getElementById("cam-mouse-status");
    if (ind) ind.textContent = "Обзор акватории · Поворот: " + Math.round(camYawDeg) + "°";
}

function initMouse3DCameraAndHudTools() {
    camPitchDeg = 0;
    const mapEl = document.getElementById("map");
    if (mapEl && !mapEl.dataset.camBound) {
        mapEl.dataset.camBound = "1";
        let isRotating = false, lastX = 0;
        mapEl.addEventListener("contextmenu", function (ev) { ev.preventDefault(); });
        mapEl.addEventListener("mousedown", function (ev) {
            if (ev.button === 2 || (ev.button === 0 && ev.shiftKey)) {
                isRotating = true;
                lastX = ev.clientX;
                ev.preventDefault();
            }
        });
        window.addEventListener("mousemove", function (ev) {
            if (!isRotating) return;
            const dx = ev.clientX - lastX;
            lastX = ev.clientX;
            camYawDeg = ((camYawDeg + dx * 0.45 + 540) % 360) - 180;
            apply3DCameraTransform();
        });
        window.addEventListener("mouseup", function () { isRotating = false; });
    }

    const mapContainer = document.getElementById("map-wrap") || document.body;
    if (!document.getElementById("cam-3d-badge")) {
        const bdg = document.createElement("div");
        bdg.id = "cam-3d-badge";
        bdg.style.cssText = "position:absolute;right:14px;bottom:22px;z-index:960;background:rgba(11,18,32,0.9);border:1px solid #334155;border-radius:8px;padding:6px 10px;color:#cbd5e1;font-size:11px;display:flex;align-items:center;gap:8px;box-shadow:0 4px 14px rgba(0,0,0,0.8);";
        bdg.innerHTML = "<span id='cam-mouse-status'>Обзор акватории · Поворот: 0°</span><button id='cam-reset-btn' style='background:#0284c7;color:#fff;border:none;border-radius:4px;padding:2px 7px;cursor:pointer;font-weight:bold;'>Север ↑</button>";
        mapContainer.appendChild(bdg);
        document.getElementById("cam-reset-btn").onclick = function () { camYawDeg = 0; camPitchDeg = 0; apply3DCameraTransform(); };
    }

    // Возвращаем лидерборд в видимую зону если он уехал за край
    const hud = document.querySelector(".sailgp-hud-top");
    if (hud) {
        hud.style.top = "14px";
        hud.style.left = "14px";
    }
}

apply3DCameraTransform();
initMouse3DCameraAndHudTools();




function mountRotatePinButton() {
    if (document.getElementById("btn-rotate-pins")) return;
    const pinEl = document.getElementById("pin-racer") || document.getElementById("top-racer-pin") || document.getElementById("pins-strip") || document.querySelector(".pin-box");
    if (!pinEl || !pinEl.parentElement) return;
    const btn = document.createElement("button");
    btn.id = "btn-rotate-pins";
    btn.className = "btn btn-secondary btn-xs";
    btn.style.marginLeft = "6px";
    btn.title = "Сгенерировать новые PIN-коды для гонщиков и судей";
    btn.textContent = "🔄 Сменить PIN";
    btn.onclick = async function () {
        if (!confirm("Сменить текущие PIN-коды гонщиков и судей на новые?")) return;
        const res = await apiJson("/api/regatta/rotate_pins", { method: "POST", body: "{}" });
        pushBroadcastCard("ДОСТУП", "Новые PIN: Гонщик " + res.racer_pin + " / Судьи " + res.judge_pin, "velocity");
    };
    pinEl.parentElement.appendChild(btn);
}
setTimeout(mountRotatePinButton, 800);

(function(){ const s = document.createElement("script"); s.src = "/coach_analytics.js?v=3"; document.body.appendChild(s); })();

(function(){ const s = document.createElement("script"); s.src = "/v5_workspace.js?v=5"; document.body.appendChild(s); })();
