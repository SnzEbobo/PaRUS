// === ГЛОБАЛЬНОЕ СОСТОЯНИЕ И КОНСТАНТЫ ===
let appState = null;
let boatClasses = {};
let ws = null;
let pickingMarkKey = null;
let drawingBoundary = false;
let boundaryDraft = [];
let followLeader = false;
let is3DPitch = false;
let courseSeq = ["mark_1", "mark_2", "finish"];
const boatLeg = {};
const boatStats = {};
const liveTrails = {};
const boatCalloutMarkers = {};
const markMarkers = {};
const R_EARTH = 6371000;
const BOAT_PALETTE = ["#38bdf8", "#a855f7", "#22c55e", "#f43f5e", "#eab308", "#14b8a6", "#f97316", "#ec4899"];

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
    return [((n2 * 180) / Math.PI + 540) % 360 - 180, toDeg(l2) > 180 ? toDeg(l2) - 360 : toDeg(l2)];
}

// === ИНИЦИАЛИЗАЦИЯ MAPLIBRE GL JS ===
const map = new maplibregl.Map({
    container: "map",
    center: [60.7302, 56.0915],
    zoom: 15,
    pitch: 0,
    bearing: 0,
    antialias: true,
    style: {
        version: 8,
        sources: {
            satellite: {
                type: "raster",
                tiles: ["https://arcgisonline.com{z}/{y}/{x}"],
                tileSize: 256,
            },
            osm: {
                type: "raster",
                tiles: ["https://openstreetmap.org{z}/{x}/{y}.png"],
                tileSize: 256,
            },
        },
        layers: [
            { id: "bg-solid", type: "background", paint: { "background-color": "#0a2540" } },
            { id: "layer-sat", type: "raster", source: "satellite", layout: { visibility: "visible" } },
            { id: "layer-osm", type: "raster", source: "osm", layout: { visibility: "none" } },
        ],
    },
});

// === THREE.JS CUSTOM LAYER ДЛЯ 3D-СИЛУЭТОВ ЯХТ С ПАРУСАМИ ===
const threeYachtLayer = {
    id: "three-yachts",
    type: "custom",
    renderingMode: "3d",
    onAdd: function (mapInstance, gl) {
        this.camera = new THREE.Camera();
        this.scene = new THREE.Scene();
        const light = new THREE.DirectionalLight(0xffffff, 1.2);
        light.position.set(0.5, -0.5, 1).normalize();
        this.scene.add(light);
        this.scene.add(new THREE.AmbientLight(0xffffff, 0.65));
        this.renderer = new THREE.WebGLRenderer({ canvas: mapInstance.getCanvas(), context: gl, antialias: true });
        this.renderer.autoClear = false;
        this.meshes = {};
    },
    render: function (gl, matrix) {
        if (!appState || !appState.boats || !this.renderer) return;
        const twd = getEffectiveWindDir();
        const activeIds = new Set();

        Object.values(appState.boats).forEach((b, idx) => {
            const t = b.telemetry || {};
            if (!t.lat || !t.lon) return;
            activeIds.add(b.boat_id);

            const spec = boatClasses[b.boat_class] || boatClasses["Оптимист"] || { loa: 2.31, beam: 1.13 };
            const mc = maplibregl.MercatorCoordinate.fromLngLat([t.lon, t.lat], 0);
            const scale = mc.meterInMercatorCoordinateUnits();

            let grp = this.meshes[b.boat_id];
            if (!grp) {
                grp = new THREE.Group();
                const col = new THREE.Color(BOAT_PALETTE[idx % BOAT_PALETTE.length]);
                const hullShape = new THREE.Shape();
                hullShape.moveTo(0, 0.5);
                hullShape.quadraticCurveTo(0.5, 0.1, 0.42, -0.5);
                hullShape.lineTo(-0.42, -0.5);
                hullShape.quadraticCurveTo(-0.5, 0.1, 0, 0.5);
                const hullGeo = new THREE.ExtrudeGeometry(hullShape, { depth: 0.18, bevelEnabled: false });
                const hullMat = new THREE.MeshLambertMaterial({ color: col });
                const hullMesh = new THREE.Mesh(hullGeo, hullMat);
                grp.add(hullMesh);

                const sailGeo = new THREE.PlaneGeometry(0.06, 0.85);
                const sailMat = new THREE.MeshBasicMaterial({ color: 0xffffff, side: THREE.DoubleSide });
                const sailMesh = new THREE.Mesh(sailGeo, sailMat);
                sailMesh.position.set(0, -0.05, 0.45);
                sailMesh.rotation.x = Math.PI / 2;
                sailMesh.name = "sail";
                grp.add(sailMesh);

                this.scene.add(grp);
                this.meshes[b.boat_id] = grp;
            }

            grp.position.set(mc.x, mc.y, mc.z);
            grp.scale.set(spec.beam * scale, spec.loa * scale, spec.loa * scale);
            const cogRad = toRad(t.cog || 0);
            grp.rotation.z = -cogRad;

            const sail = grp.getObjectByName("sail");
            if (sail) {
                const relWind = (((t.cog || 0) - twd + 540) % 360) - 180;
                sail.rotation.y = relWind >= 0 ? -0.45 : 0.45;
            }
        });

        Object.keys(this.meshes).forEach((id) => {
            if (!activeIds.has(id)) {
                this.scene.remove(this.meshes[id]);
                delete this.meshes[id];
            }
        });

        this.camera.projectionMatrix = new THREE.Matrix4().fromArray(matrix);
        this.renderer.resetState();
        this.renderer.render(this.scene, this.camera);
        map.triggerRepaint();
    },
};

map.on("load", () => {
    map.addSource("ar-lines", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    map.addSource("ar-polys", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    map.addSource("ar-points", { type: "geojson", data: { type: "FeatureCollection", features: [] } });

    map.addLayer({
        id: "ar-polys-fill",
        type: "fill",
        source: "ar-polys",
        paint: { "fill-color": ["get", "color"], "fill-opacity": ["get", "opacity"] },
    });
    map.addLayer({
        id: "ar-lines-stroke",
        type: "line",
        source: "ar-lines",
        paint: {
            "line-color": ["get", "color"],
            "line-width": ["get", "width"],
            "line-dasharray":,
        },
    });
    map.addLayer({
        id: "ar-points-circle",
        type: "circle",
        source: "ar-points",
        paint: {
            "circle-radius": ["get", "radius"],
            "circle-color": ["get", "color"],
            "circle-stroke-width": 2,
            "circle-stroke-color": "#ffffff",
        },
    });
    map.addLayer({
        id: "ar-text-labels",
        type: "symbol",
        source: "ar-points",
        layout: {
            "text-field": ["get", "label"],
            "text-size": 12,
            "text-offset": [0, -1.4],
            "text-anchor": "bottom",
        },
        paint: { "text-color": "#ffffff", "text-halo-color": "#090d16", "text-halo-width": 1.5 },
    });

    map.addLayer(threeYachtLayer);
    connectWS();
});

// === УПРАВЛЕНИЕ ФОНОМ, КАМЕРОЙ И ХРОМАКЕЕМ ===
function applyMapBackground() {
    const mode = document.getElementById("bg-mode").value;
    const solidCol = document.getElementById("solid-bg-color").value;
    if (mode === "SATELLITE") {
        map.setLayoutProperty("layer-sat", "visibility", "visible");
        map.setLayoutProperty("layer-osm", "visibility", "none");
        map.setPaintProperty("bg-solid", "background-color", "#0a2540");
    } else if (mode === "DARK") {
        map.setLayoutProperty("layer-sat", "visibility", "none");
        map.setLayoutProperty("layer-osm", "visibility", "visible");
        map.setPaintProperty("bg-solid", "background-color", "#090d16");
    } else if (mode === "CHROMA") {
        map.setLayoutProperty("layer-sat", "visibility", "none");
        map.setLayoutProperty("layer-osm", "visibility", "none");
        map.setPaintProperty("bg-solid", "background-color", "#00FF00");
    } else if (mode === "SOLID") {
        map.setLayoutProperty("layer-sat", "visibility", "none");
        map.setLayoutProperty("layer-osm", "visibility", "none");
        map.setPaintProperty("bg-solid", "background-color", solidCol);
    }
}

function toggle3DPitch() {
    is3DPitch = !is3DPitch;
    map.easeTo({ pitch: is3DPitch ? 54 : 0, duration: 500 });
    document.getElementById("btn-pitch").classList.toggle("btn-success", is3DPitch);
}

function toggleFollowLeader() {
    followLeader = !followLeader;
    document.getElementById("btn-follow").classList.toggle("btn-success", followLeader);
}

function toggleHudVisibility() {
    const show = document.getElementById("lyr-hud").checked;
    document.getElementById("sailgp-hud-top").classList.toggle("hidden", !show);
}

// === РАСЧЕТ ВЕТРА ПО ФЛОТУ И ДАТЧИКАМ ===
function getEffectiveWindDir() {
    if (!appState || !appState.race) return 180;
    const r = appState.race;
    if (r.wind_mode === "MANUAL") return r.wind_dir_deg || 180;

    // Авто-интерполяция по углам галсов всех идущих яхт флота
    const boats = Object.values(appState.boats || {});
    let sinSum = 0;
    let cosSum = 0;
    let cnt = 0;
    boats.forEach((b) => {
        const t = b.telemetry || {};if ((t.sog || 0) > 1.2 && t.cog !== undefined) {
sinSum += Math.sin(toRad(t.cog));
cosSum += Math.cos(toRad(t.cog));
cnt++;
}
});
if (cnt >= 2) {
return Math.round(toDeg(Math.atan2(sinSum / cnt, cosSum / cnt)));
}
if (r.marks && r.marks.mark_1 && r.marks.mark_2) {
return Math.round(calcBearing(r.marks.mark_1.lat, r.marks.mark_1.lon, r.marks.mark_2.lat, r.marks.mark_2.lon));
}
return r.wind_dir_deg || 180;
}
// === ОТРИСОВКА AR-СЛОЕВ (BOUNDARY, START, ZONES, RRS, WIND GRID) ===
let ocsFlashState = false;
setInterval(() => {
ocsFlashState = !ocsFlashState;
if (appState) redrawAllLayers();
}, 600);
function redrawAllLayers() {
if (!appState || !appState.race || !map.getSource("ar-lines")) return;
const r = appState.race;
const marks = r.marks || {};
const twd = getEffectiveWindDir();
const lines = [];
const polys = [];
const points = [];
// 1. Виртуальные границы зоны (BOUNDARY)
if (document.getElementById("lyr-boundary").checked && r.boundary && r.boundary.length >= 3) {
const ring = r.boundary.map((p) => [p[1], p[0]]);
ring.push(ring[0]);
polys.push({
type: "Feature",
properties: { color: "#0284c7", opacity: 0.08 },
geometry: { type: "Polygon", coordinates: [ring] },
});
lines.push({
type: "Feature",
properties: { color: "#38bdf8", width: 3 },
geometry: { type: "LineString", coordinates: ring },
});
}
// 2. Буи и знаки дистанции + зона 3xLOA (Пр. 18)
const showZones = document.getElementById("lyr-zones").checked;
Object.entries(marks).forEach(([k, m]) => {
const col = k === "start_pin" ? "#ef4444" : k === "finish_pin" ? "#3b82f6" : k.includes("rc") ? "#38bdf8" : "#eab308";
points.push({
type: "Feature",
properties: { color: col, radius: 7, label: m.name || k },
geometry: { type: "Point", coordinates: [m.lon, m.lat] },
});
if (showZones && k.startsWith("mark_")) {
const zoneRadiusM = 6.93;
const circleCoords = [];
for (let a = 0; a <= 360; a += 15) {
circleCoords.push(destinationPoint(m.lat, m.lon, zoneRadiusM, a));
}
polys.push({
type: "Feature",
properties: { color: "#f59e0b", opacity: 0.16 },
geometry: { type: "Polygon", coordinates: [circleCoords] },
});
}
});
// 3. Стартовый створ (Красный -> Зеленый -> Мигающий OCS) и сетка 50..250м
if (marks.rc_boat && marks.start_pin) {
const ocsBoats = Object.values(appState.boats || {}).filter((b) => b.auto_ocs_flag);
const now = Date.now() / 1000;
const started = r.start_timestamp > 0 && now >= r.start_timestamp;
let lineCol = "#ef4444";
let startLbl = "START";
if (ocsBoats.length > 0) {
lineCol = ocsFlashState ? "#ef4444" : "#ffffff";
startLbl = "EARLY START PENALTY (" + ocsBoats.map((b) => b.sail_number).join(", ") + ")";
} else if (started) {
lineCol = "#22c55e";
}
lines.push({
type: "Feature",
properties: { color: lineCol, width: 4 },
geometry: {
type: "LineString",
coordinates: [
[marks.rc_boat.lon, marks.rc_boat.lat],
[marks.start_pin.lon, marks.start_pin.lat],
],
},
});
points.push({
type: "Feature",
properties: { color: lineCol, radius: 1, label: startLbl },
geometry: {
type: "Point",
coordinates: [(marks.rc_boat.lon + marks.start_pin.lon) / 2, (marks.rc_boat.lat + marks.start_pin.lat) / 2],
},
});
if (document.getElementById("lyr-laylines").checked) {
[50, 100, 150, 200, 250].forEach((dist) => {
const p1 = destinationPoint(marks.rc_boat.lat, marks.rc_boat.lon, dist, (twd + 180) % 360);
const p2 = destinationPoint(marks.start_pin.lat, marks.start_pin.lon, dist, (twd + 180) % 360);
lines.push({
type: "Feature",
properties: { color: "#94a3b8", width: 1.5 },
geometry: { type: "LineString", coordinates: [p1, p2] },
});
});
if (marks.mark_1) {
lines.push({
type: "Feature",
properties: { color: "#22c55e", width: 2 },
geometry: {
type: "LineString",
coordinates: [[marks.mark_1.lon, marks.mark_1.lat], destinationPoint(marks.mark_1.lat, marks.mark_1.lon, 650, (twd - 45 + 360) % 360)],
},
});
lines.push({
type: "Feature",
properties: { color: "#ef4444", width: 2 },
geometry: {
type: "LineString",
coordinates: [[marks.mark_1.lon, marks.mark_1.lat], destinationPoint(marks.mark_1.lat, marks.mark_1.lon, 650, (twd + 45) % 360)],
},
});
}
}
}
// 4. Финишный створ
const frc = marks.finish_rc || marks.rc_boat;
if (frc && marks.finish_pin) {
lines.push({
type: "Feature",
properties: { color: "#3b82f6", width: 4 },
geometry: {
type: "LineString",
coordinates: [[frc.lon, frc.lat], [marks.finish_pin.lon, marks.finish_pin.lat]],
},
});
points.push({
type: "Feature",
properties: { color: "#3b82f6", radius: 1, label: "FINISH" },
geometry: {
type: "Point",
coordinates: [(frc.lon + marks.finish_pin.lon) / 2, (frc.lat + marks.finish_pin.lat) / 2],
},
});
}
// 5. Сетка ветра на верхнем слое карты (1 Гц)
if (document.getElementById("lyr-wind").checked) {
const bnds = map.getBounds();
const dens = parseInt(document.getElementById("wind-grid-density").value) || 5;
const w = bnds.getWest();
const e = bnds.getEast();
const s = bnds.getSouth();
const n = bnds.getNorth();
for (let ix = 1; ix < dens; ix++) {
for (let iy = 1; iy < dens; iy++) {
const glon = w + ((e - w) * ix) / dens;
const glat = s + ((n - s) * iy) / dens;
const tip = destinationPoint(glat, glon, 35, (twd + 180) % 360);
lines.push({
type: "Feature",
properties: { color: "#38bdf8", width: 2 },
geometry: { type: "LineString", coordinates: [[glon, glat], tip] },
});
}
}
}
// 6. Шлейфы треков, галсы ППГ и выноски над яхтами
const showTrails = document.getElementById("lyr-trails").checked;
const showRrs = document.getElementById("lyr-rrs").checked;
const showLabels = document.getElementById("lyr-labels").checked;
const activeSet = new Set();
Object.values(appState.boats || {}).forEach((b, idx) => {
const t = b.telemetry || {};
if (!t.lat || !t.lon) return;
activeSet.add(b.boat_id);
const col = BOAT_PALETTE[idx % BOAT_PALETTE.length];
if (!liveTrails[b.boat_id]) liveTrails[b.boat_id] = [];
const tr = liveTrails[b.boat_id];
const last = tr[tr.length - 1];
if (!last || last[0] !== t.lon || last[1] !== t.lat) {
tr.push([t.lon, t.lat]);
if (tr.length > 200) tr.shift();
}
if (showTrails && tr.length > 1) {
lines.push({
type: "Feature",
properties: { color: col, width: 2.5 },
geometry: { type: "LineString", coordinates: tr },
});
}
if (showRrs) {
const diff = (((t.cog || 0) - twd + 540) % 360) - 180;
const tackCol = diff < 0 ? "#22c55e" : "#ef4444";
lines.push({
type: "Feature",
properties: { color: tackCol, width: 3 },
geometry: {
type: "LineString",
coordinates: [[t.lon, t.lat], destinationPoint(t.lat, t.lon, 28, t.cog || 0)],
},
});
}
const kmh = ((t.sog || 0) * 1.852).toFixed(1);
let mk = boatCalloutMarkers[b.boat_id];
if (!mk) {
const elDiv = document.createElement("div");
elDiv.className = "boat-callout";
mk = new maplibregl.Marker({ element: elDiv, anchor: "bottom", offset: [0, -14] })
.setLngLat([t.lon, t.lat])
.addTo(map);
boatCalloutMarkers[b.boat_id] = mk;
}
mk.setLngLat([t.lon, t.lat]);
const elDiv = mk.getElement();
elDiv.style.display = showLabels ? "block" : "none";
const penBadge = b.auto_ocs_flag ?  [${b.auto_ocs_flag}] : b.active_penalty_turns > 0 ?  [P:${b.active_penalty_turns}] : "";
elDiv.textContent = ${b.sail_number} · ${kmh} км/ч${penBadge};
elDiv.classList.toggle("penalty", Boolean(b.auto_ocs_flag || b.active_penalty_turns > 0));
});
Object.keys(boatCalloutMarkers).forEach((id) => {
if (!activeSet.has(id)) {
boatCalloutMarkers[id].remove();
delete boatCalloutMarkers[id];
}
});
map.getSource("ar-polys").setData({ type: "FeatureCollection", features: polys });
map.getSource("ar-lines").setData({ type: "FeatureCollection", features: lines });
map.getSource("ar-points").setData({ type: "FeatureCollection", features: points });
}
// === ЦЕПОЧКА ДИСТАНЦИЙ, ЛИДЕРБОРД ЭФИРА И ФЛОТ ===
function renderFleetAndHud() {
if (!appState || !appState.boats) return;
const marks = appState.race?.marks || {};
const units = document.getElementById("chain-units").value;
const twd = getEffectiveWindDir();
const spdKmh = ((appState.race.wind_speed_kts || 8.5) * 1.852).toFixed(1);
document.getElementById("hud-race-leg").textContent = RACE ${appState.race.race_number || 1} · LEG 1/${courseSeq.length};
document.getElementById("hud-wind-badge").textContent = 💨 ${spdKmh} км/ч · ${twd}°;
const ranked = Object.values(appState.boats)
.map((b) => {
const t = b.telemetry || {};
if (boatLeg[b.boat_id] === undefined) boatLeg[b.boat_id] = 0;
const targetKey = courseSeq[boatLeg[b.boat_id]] || "mark_1";
const tm = marks[targetKey] || marks.mark_1;
const distM = tm && t.lat && t.lon ? calcDistance(t.lat, t.lon, tm.lat, tm.lon) : 99999;
if (distM <= 10 && boatLeg[b.boat_id] < courseSeq.length - 1) boatLeg[b.boat_id]++;
return { ...b, distM, leg: boatLeg[b.boat_id], targetName: tm ? tm.name : targetKey };
})
.sort((a, b) => b.leg - a.leg || a.distM - b.distM);
if (followLeader && ranked.length > 0 && ranked[0].telemetry?.lat) {
map.easeTo({ center: [ranked[0].telemetry.lon, ranked[0].telemetry.lat], duration: 600 });
}
const fmtChain = (meters, boat) => {
const spec = boatClasses[boat.boat_class] || { loa: 2.31 };
const spdMs = Math.max(0.5, (boat.telemetry?.sog || 1) * 0.5144);
if (units === "LOA") return ${(meters / spec.loa).toFixed(1)} корп.;
if (units === "SEC") return ${Math.round(meters / spdMs)} с;
return ${Math.round(meters)} м;
};
const hudBox = document.getElementById("hud-leaderboard");
hudBox.innerHTML = ranked
.slice(0, 8)
.map((b, i) => {
const gapTxt =
i === 0
? fmtChain(b.distM, b)
: "+" + fmtChain(calcDistance(b.telemetry?.lat || 0, b.telemetry?.lon || 0, ranked[i - 1].telemetry?.lat || 0, ranked[i - 1].telemetry?.lon || 0), b);
const pen = b.auto_ocs_flag ? <span class="hud-pen">${b.auto_ocs_flag}</span> : b.active_penalty_turns > 0 ? <span class="hud-pen">P</span> : "";
return <div class="hud-row"><span class="hud-pos">${i + 1}</span><span class="hud-sail">${b.sail_number}</span>${pen}<span class="hud-gap">${gapTxt}</span></div>;
})
.join("");
const listBox = document.getElementById("fleet-list");
listBox.innerHTML = ranked
.map((b, i) => {
const t = b.telemetry || {};
const kmh = ((t.sog || 0) * 1.852).toFixed(1);
const chain =
i === 0
? До ${b.targetName}: ${fmtChain(b.distM, b)}
: До #${i}: ${fmtChain(calcDistance(t.lat || 0, t.lon || 0, ranked[i - 1].telemetry?.lat || 0, ranked[i - 1].telemetry?.lon || 0), b)};
const ocsBtn = b.auto_ocs_flag
? <button class="btn btn-danger btn-xs" onclick="sendRaceCmd('CLEAR_OCS',{boat_id:'${b.boat_id}'})">Снять ${b.auto_ocs_flag}</button>
: "";
return  <div class="boat-card ${b.auto_ocs_flag ? "ocs-card" : ""}"> <div class="boat-card-top"> <div class="boat-title"> <span class="status-dot status-${b.connection_status}"></span> <span>#${i + 1} · ${b.sail_number}</span> <small style="color:#94a3b8;">(${b.boat_class})</small> </div> <div>${ocsBtn} <span style="font-size:11px;">🔋${b.battery}%</span></div> </div> <div class="boat-metrics"> <div><span>СКОРОСТЬ</span>${kmh} км/ч</div> <div><span>КУРС</span>${Math.round(t.cog || 0)}°</div> <div><span>КРЕН / РУЛЬ</span>${Math.round(t.heel || 0)}° / ${Math.round(t.rudder || 0)}°</div> <div><span>ДИСТАНЦИЯ</span>${chain}</div> </div> </div>;
})
.join("");
const ocsList = ranked.filter((b) => b.auto_ocs_flag);
const ocsBox = document.getElementById("ocs-alerts-box");
ocsBox.innerHTML = ocsList.length
? ocsList
.map(
(b) =>
<div style="display:flex;justify-content:space-between;margin-bottom:4px;"><b>${b.sail_number} — ${b.auto_ocs_flag}</b><button class="btn btn-secondary btn-xs" onclick="sendRaceCmd('CLEAR_OCS',{boat_id:'${b.boat_id}'})">Оправдать</button></div>
)
.join("")
: "Нарушений линии старта нет.";
}
// === WEBSOCKET И УПРАВЛЕНИЕ РЕГАТОЙ ===
function connectWS() {
const proto = location.protocol === "https:" ? "wss:" : "ws:";
ws = new WebSocket(${proto}//${location.host}/ws/chief_judge/web_console);
ws.onopen = () => document.getElementById("ws-dot").classList.add("online");
ws.onclose = () => {
document.getElementById("ws-dot").classList.remove("online");
setTimeout(connectWS, 2000);
};
ws.onmessage = (evt) => {
const msg = JSON.parse(evt.data);
if (msg.type === "STATE_UPDATE") {
appState = msg;
syncTopbarState();
redrawAllLayers();
renderFleetAndHud();
rebuildMarkButtons();
updateRrsSelectors();
} else if (msg.type === "UMPIRE_EVENT") {
showBroadcastCard("UMPIRE STUDIO MESSAGE", ${msg.event.sail_number}: ${msg.event.flag} (${msg.event.note || msg.event.rule}));
}
};
}
function showBroadcastCard(title, body, isVelocity = false) {
const box = document.getElementById("broadcast-cards");
const card = document.createElement("div");
card.className = "bcast-card" + (isVelocity ? " velocity" : "");
card.innerHTML = <div class="bcast-title">${title}</div><div class="bcast-body">${body}</div>;
box.appendChild(card);
setTimeout(() => card.remove(), 7000);
}
function syncTopbarState() {
if (!appState || !appState.race) return;
const r = appState.race;
const btn = document.getElementById("btn-regatta-toggle");
const pinsStrip = document.getElementById("pins-strip");
if (r.is_running) {
btn.textContent = "■ ИДЁТ РЕГАТА! (Стоп)";
btn.classList.add("btn-regatta-live");
pinsStrip.classList.remove("hidden");
document.getElementById("pin-racer").textContent = r.pins?.racer || "----";
} else {
btn.textContent = "▶ Запустить Регату";
btn.classList.remove("btn-regatta-live");
pinsStrip.classList.add("hidden");
}
document.getElementById("fleet-count").textContent = Флот: ${Object.keys(appState.boats || {}).length};
const dirInp = document.getElementById("wind-dir");
if (document.activeElement !== dirInp) dirInp.value = getEffectiveWindDir();
dirInp.disabled = r.wind_mode === "AUTO";
}
async function toggleRegattaLifecycle() {
if (appState?.race?.is_running) {
if (!confirm("Остановить регату и разблокировать смартфоны спортсменов?")) return;
await fetch("/api/regatta/stop", { method: "POST" });
} else {
const res = await fetch("/api/regatta/start", {
method: "POST",
headers: { "Content-Type": "application/json" },
body: JSON.stringify({ regatta_id: activeOfficeRegattaId }),
});
const data = await res.json();
if (data.pins) openPinsModal();
}
}
function openPinsModal() {
const r = appState?.race;
if (!r) return;
const roleNames = {
racer: "Спортсмены (Яхты)",
chief_judge: "Главный судья (Председатель ГК)",
course_setter: "Установщик дистанции",
start_judge: "Стартовый судья",
finish_judge: "Судья на финише",
umpire: "Ампайр (Umpire)",
measurer: "Меритель",
shore_judge: "Береговой судья",
};
const grid = document.getElementById("pins-modal-grid");
grid.innerHTML = Object.entries(roleNames)
.map(([k, title]) => <div class="pin-card"><span>${title}</span><span class="pin-code-val">${r.pins?.[k] || "----"}</span></div>)
.join("");
document.getElementById("pins-connect-url").textContent = http://${appState.lan_ip}:8000;
document.getElementById("pins-modal").classList.remove("hidden");
}
function closePinsModal() {
document.getElementById("pins-modal").classList.add("hidden");
}
async function sendRaceCmd(action, value = null) {
await fetch("/api/race/command", {
method: "POST",
headers: { "Content-Type": "application/json" },
body: JSON.stringify({ action, value }),
});
}
function startRaceTimer(sec) {
const flag = document.getElementById("prep-flag").value;
sendRaceCmd("START_TIMER", { seconds: sec, prep_flag: flag });
}
function updateWind() {
sendRaceCmd("SET_WIND", {
mode: document.getElementById("wind-mode").value,
dir: parseFloat(document.getElementById("wind-dir").value) || 180,
speed: parseFloat(document.getElementById("wind-spd").value) || 8.5,
sensor_override: document.getElementById("wind-sensor-ovr").checked,
});
}
// === УСТАНОВКА ЗНАКОВ, BOUNDARY И АМПАЙРЫ ===
async function cfgCourse(body) {
await fetch("/api/course/config", {
method: "POST",
headers: { "Content-Type": "application/json" },
body: JSON.stringify(body),
});
}
function removeLastMark() {
const ks = Object.keys(appState?.race?.marks || {}).filter((k) => k.startsWith("mark_"));
if (ks.length > 1) cfgCourse({ del_mark: ks[ks.length - 1] });
}
function rebuildMarkButtons() {
const box = document.getElementById("mark-buttons");
if (!box || !appState?.race?.marks) return;
box.innerHTML = Object.entries(appState.race.marks)
.map(([k, m]) => <button class="btn btn-mark ${pickingMarkKey === k ? "picking" : ""}" onclick="startPickMark('${k}')">📍 ${m.name}</button>)
.join("");
}
function startPickMark(k) {
pickingMarkKey = k;
drawingBoundary = false;
document.getElementById("pick-status").textContent = "Кликните точку на воде для установки знака...";
rebuildMarkButtons();
}
function toggleBoundaryDraw() {
drawingBoundary = !drawingBoundary;
pickingMarkKey = null;
if (drawingBoundary) {
boundaryDraft = [];
document.getElementById("pick-status").textContent = "Кликайте углы акватории на карте. Нажмите кнопку снова для сохранения.";
} else {
sendRaceCmd("SET_BOUNDARY", { points: boundaryDraft });
document.getElementById("pick-status").textContent = "Граница акватории BOUNDARY сохранена!";
}
}
map.on("click", (e) => {
if (pickingMarkKey) {
sendRaceCmd("UPDATE_MARK", { key: pickingMarkKey, lat: e.lngLat.lat, lon: e.lngLat.lng });
pickingMarkKey = null;
document.getElementById("pick-status").textContent = "Знак установлен!";
} else if (drawingBoundary) {
boundaryDraft.push([e.lngLat.lat, e.lngLat.lng]);
document.getElementById("pick-status").textContent = Точек границы: ${boundaryDraft.length};
}
});
async function saveCourseRoute() {
courseSeq = document
.getElementById("course-seq-input")
.value.split(",")
.map((s) => s.trim())
.filter(Boolean);
await fetch("/api/course/routes", {
method: "POST",
headers: { "Content-Type": "application/json" },
body: JSON.stringify({ ALL: courseSeq }),
});
}
function updateRrsSelectors() {
if (!appState?.boats) return;
const boats = Object.values(appState.boats);
["rrs-boat-a", "rrs-boat-b", "umpire-sail-select"].forEach((selId) => {
const sel = document.getElementById(selId);
if (!sel) return;
const cur = sel.value;
sel.innerHTML = <option value="">Выбрать яхту...</option> + boats.map((b) => <option value="${b.sail_number}">${b.sail_number}</option>).join("");
sel.value = cur;
});
}
function updateRrsAnalysis() {
const out = document.getElementById("rrs-output");
if (!appState?.boats) return;
const snA = document.getElementById("rrs-boat-a").value;
const snB = document.getElementById("rrs-boat-b").value;
const bA = Object.values(appState.boats).find((x) => x.sail_number === snA);
const bB = Object.values(appState.boats).find((x) => x.sail_number === snB);
if (!bA || !bB || !bA.telemetry?.lat || !bB.telemetry?.lat) return;
const twd = getEffectiveWindDir();
const dist = calcDistance(bA.telemetry.lat, bA.telemetry.lon, bB.telemetry.lat, bB.telemetry.lon);
const spec = boatClasses[bA.boat_class] || { loa: 2.31 };
const tackA = (((bA.telemetry.cog || 0) - twd + 540) % 360) - 180 < 0 ? "Правый галс" : "Левый галс";
const tackB = (((bB.telemetry.cog || 0) - twd + 540) % 360) - 180 < 0 ? "Правый галс" : "Левый галс";
out.innerHTML = Дистанция: <b>${dist.toFixed(1)} м</b> (${(dist / spec.loa).toFixed(1)} LOA)<br>${snA}: <b>${tackA}</b> | ${snB}: <b>${tackB}</b>;
}
function sendUmpireDecision() {
const sn = document.getElementById("umpire-sail-select").value;
const flag = document.getElementById("umpire-flag-select").value;
const rule = document.getElementById("umpire-rule-input").value;
const turns = flag === "RED_1" ? 1 : flag === "RED_2" ? 2 : 0;
sendRaceCmd("UMPIRE_DECISION", { sail_number: sn, flag, turns, rule, note: rule });
}
setInterval(() => {
const el = document.getElementById("race-timer");
if (!appState?.race?.start_timestamp) {
el.textContent = "05:00";
el.classList.remove("ocs-alert");
return;
}
const diff = Math.round(appState.race.start_timestamp - Date.now() / 1000);
const abs = Math.abs(diff);
el.textContent = ${diff > 0 ? "-" : "+"}${String(Math.floor(abs / 60)).padStart(2, "0")}:${String(abs % 60).padStart(2, "0")};
el.classList.toggle("ocs-alert", diff <= 0);
}, 500);
function switchTab(t) {
document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === t));
document.querySelectorAll(".tab-content").forEach((c) => c.classList.toggle("active", c.id === tab-${t}));
if (t === "replay") loadTrackList();
}
// === РЕПЛЕЙ ТРЕКОВ ===
let replayTracks = [];
let replayPlaying = false;
let replayIdx = 0;
let replayTmr = null;
async function loadTrackList() {
const res = await fetch("/api/tracks");
const data = await res.json();
const box = document.getElementById("tracks-archive");
box.innerHTML = (data.tracks || [])
.map((f) => <label class="track-item"><input type="checkbox" class="track-chk" value="${f}"><span>${f}</span></label>)
.join("");
}
async function loadSelectedTracks() {
const ch = Array.from(document.querySelectorAll(".track-chk:checked")).map((c) => c.value);
if (!ch.length) return;
replayTracks = [];
for (let i = 0; i < ch.length; i++) {
const res = await fetch(/api/tracks/${encodeURIComponent(ch[i])});
const js = await res.json();
const pts = js.points || [];
if (pts.length) replayTracks.push({ name: js.boat_id || ch[i], color: BOAT_PALETTE[i % BOAT_PALETTE.length], points: pts });
}
if (replayTracks.length) {
const mx = Math.max(...replayTracks.map((t) => t.points.length));
const sl = document.getElementById("replay-slider");
sl.max = mx - 1;
sl.value = 0;
replayIdx = 0;
document.getElementById("replay-bar").classList.remove("hidden");
renderReplayFrame(0);
}
}
function renderReplayFrame(idx) {
const lines = [];
const points = [];
replayTracks.forEach((tr) => {
const sl = tr.points.slice(0, idx + 1).filter((p) => p.lat && p.lon);
if (!sl.length) return;
lines.push({
type: "Feature",
properties: { color: tr.color, width: 3 },
geometry: { type: "LineString", coordinates: sl.map((p) => [p.lon, p.lat]) },
});
const cur = sl[sl.length - 1];
points.push({
type: "Feature",
properties: { color: tr.color, radius: 7, label: ${tr.name} · ${((cur.sog || 0) * 1.852).toFixed(1)} км/ч },
geometry: { type: "Point", coordinates: [cur.lon, cur.lat] },
});
if (cur.ts) document.getElementById("replay-time").textContent = new Date(cur.ts).toLocaleTimeString();
});
map.getSource("ar-lines").setData({ type: "FeatureCollection", features: lines });
map.getSource("ar-points").setData({ type: "FeatureCollection", features: points });
}
function toggleReplayPlay() {
replayPlaying = !replayPlaying;
document.getElementById("replay-play-btn").textContent = replayPlaying ? "⏸ Пауза" : "▶ Старт";
if (replayPlaying) {
replayTmr = setInterval(() => {
const sl = document.getElementById("replay-slider");
replayIdx += parseInt(document.getElementById("replay-speed").value) || 1;
if (replayIdx >= parseInt(sl.max)) {
replayIdx = parseInt(sl.max);
toggleReplayPlay();
}
sl.value = replayIdx;
renderReplayFrame(replayIdx);
}, 400);
} else {
clearInterval(replayTmr);
}
}
function seekReplay(v) {
replayIdx = parseInt(v) || 0;
renderReplayFrame(replayIdx);
}
function closeReplay() {
if (replayPlaying) toggleReplayPlay();
document.getElementById("replay-bar").classList.add("hidden");
redrawAllLayers();
}
// === ОФИС РЕГАТЫ (SAILINGRACES 1.13.96 + ППГ 2025-2028) ===
let activeOfficeRegattaId = 1;
let officeData = null;
let officeSubTab = "params";
let selectedOfficeClassId = null;
let selectedOfficeRaceId = null;
async function openRegattaOffice() {
document.getElementById("office-modal").classList.remove("hidden");
await loadOfficeRegattasList();
await loadOfficeRegattaData(activeOfficeRegattaId);
}
function closeRegattaOffice() {
document.getElementById("office-modal").classList.add("hidden");
}
async function loadOfficeRegattasList() {
const res = await fetch("/api/regattas");
const d = await res.json();
const sel = document.getElementById("office-regatta-select");
sel.innerHTML = (d.regattas || []).map((r) => <option value="${r.id}">${r.name} (${r.regatta_type})</option>).join("");
sel.value = activeOfficeRegattaId;
}
async function loadOfficeRegattaData(regId) {
activeOfficeRegattaId = parseInt(regId) || 1;
const res = await fetch(/api/regattas/${activeOfficeRegattaId}/full);
officeData = await res.json();
document.getElementById("office-lang-chk").checked = officeData.regatta.lang === "EN";
if (!selectedOfficeClassId && officeData.classes.length) selectedOfficeClassId = officeData.classes[0].id;
if (!selectedOfficeRaceId && officeData.races.length) selectedOfficeRaceId = officeData.races[0].id;
renderOfficeSubTab();
}
async function createNewRegattaPrompt() {
const name = prompt("Название новой регаты:", "Первенство города по парусному спорту");
if (!name) return;
const type = prompt("Тип регаты: SPORT (Спортивная), OFFSHORE (Крейсерская), CUP (Кубок класса):", "SPORT");
const res = await fetch("/api/regattas", {
method: "POST",
headers: { "Content-Type": "application/json" },
body: JSON.stringify({ name, regatta_type: (type || "SPORT").toUpperCase() }),
});
const d = await res.json();
await loadOfficeRegattasList();
await loadOfficeRegattaData(d.regatta_id);
}
async function toggleOfficeLang() {
const lang = document.getElementById("office-lang-chk").checked ? "EN" : "RU";
await fetch(/api/regattas/${activeOfficeRegattaId}, {
method: "PATCH",
headers: { "Content-Type": "application/json" },
body: JSON.stringify({ lang }),
});
await loadOfficeRegattaData(activeOfficeRegattaId);
}
function switchOfficeSubTab(tab) {
officeSubTab = tab;
document.querySelectorAll(".otab-btn").forEach((b) => b.classList.toggle("active", b.dataset.otab === tab));
renderOfficeSubTab();
}
async function renderOfficeSubTab() {
const box = document.getElementById("office-content");
if (!officeData) return;
const reg = officeData.regatta;
if (officeSubTab === "params") {
box.innerHTML = `

Параметры соревнования

Название:
Место проведения:
Даты:
Председатель ГК:
Главный секретарь:
Повторный финиш (ППГ):

<option value="FIRST" ${reg.finish_multi_rule === "FIRST" ? "selected" : ""}>По первой записи
<option value="LAST" ${reg.finish_multi_rule === "LAST" ? "selected" : ""}>По последней записи



Сохранить параметры



Классы и Зачетные группы
+ Добавить класс / группу
${officeData.classes
.map(
(c) => `
</tr>`
    )
    .join("")}

Класс    Сокр.    Система зачета    Гандикап    Подзачеты (до 4)    Действия
${c.name}    ${c.short_codes}    \(c.scoring_{s}ystem\){c.bonus_first ? "(-0.25)" : ""}    ${c.handicap_formula}    ${[c.sub_1, c.sub_2, c.sub_3, c.sub_4].filter(Boolean).join(", ")}    

; } else if (officeSubTab === "entries") { const clsOpts = officeData.classes.map((c) => <option value="${c.id}" ${c.id === selectedOfficeClassId ? "selected" : ""}>${c.name}).join(""); const filtered = officeData.entries.filter((e) => e.class_id === selectedOfficeClassId); box.innerHTML = 

${clsOpts}
+ Добавить участника / яхту
🐍 Флоты «змейкой»
🔄 Таблица пересадок
📂 Импорт CSV/Excel 
${filtered
.map(
(e, idx) => `
</tr>`
    )
    .join("")}

№    Страна    Парус    Яхта / Тип    Рулевой (ФИО)    Год р.    Разряд    ID ВФПС    Команда / Город    Флот    Статус    
${idx + 1}                                    ${e.fleet_color || "—"}    {e.status === "PENDING" ? `<button class="btn btn-success btn-xs" onclick="patchEntry({e.id},{status:'APPROVED'})">Одобрить` : "✅ Допущен"}    

`;
} else if (officeSubTab === "races") {
const raceOpts = officeData.races.map((r) => <option value="${r.id}" ${r.id === selectedOfficeRaceId ? "selected" : ""}>${r.name}</option>).join("");
const pRes = await fetch(/api/races/${selectedOfficeRaceId}/protocols);
const pData = await pRes.json();
const errHtml = (pData.errors || []).length
? <div class="rrs-box" style="border-left-color:#ef4444;margin-bottom:8px;"><b>Ошибки протоколов:</b><br>${pData.errors.map((x) => [${x.protocol}] ${x.message}).join("<br>")}</div>
: "";
const renderProtoCol = (ptype, title) => {
const rows = pData.protocols[ptype] || [];
return  <div class="panel-section"> <div class="section-header"> <h3>${title} (${rows.length})</h3> <button class="btn btn-primary btn-xs" onclick="saveProtocolFromTextarea('${ptype}')">💾 Сохранить</button> </div> <span class="hint-lbl">${ ptype === "PROTEST" ? "Формат: ПАРУС;КОД;ОЧКИ_ИЛИ_% (напр. 101;OCS или 205;ZFP;20%)" : ptype === "FINISH" ? "Формат: ПАРУС;ВРЕМЯ_ФИНИША_ЧЧ:ММ:СС (для крейсеров)" : "Формат: ПАРУС (по одному на строку)" }</span> <textarea id="proto-txt-${ptype}" class="dark-input" rows="12" style="font-family:Consolas,monospace;">${rows .map((r) => [r.sail_number, r.penalty_code || r.finish_time_str, r.penalty_value].filter(Boolean).join(";")) .join("\n")}</textarea> </div>;
};
box.innerHTML =  <div class="row-inline" style="margin-bottom:8px;"> <select onchange="selectedOfficeRaceId=parseInt(this.value);renderOfficeSubTab()">${raceOpts}</select> <button class="btn btn-success btn-sm" onclick="addOfficeRace()">+ Добавить гонку</button> <button class="btn btn-warn btn-sm" onclick="toggleMedalRace(${selectedOfficeRaceId}, ${pData.race.is_medal_race ? 0 : 1})"> ${pData.race.is_medal_race ? "🏅 Медальная (ВКЛ)" : "Обычная гонка"} </button> </div> ${errHtml} <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;"> ${renderProtoCol("ZONE", "1. Зона старта")} ${renderProtoCol("START", "2. Стартовый")} ${renderProtoCol("FINISH", "3. Финишный")} ${renderProtoCol("PROTEST", "4. Протестовый")} </div>;
} else if (officeSubTab === "standings") {
const clsOpts = officeData.classes.map((c) => <option value="${c.id}" ${c.id === selectedOfficeClassId ? "selected" : ""}>${c.name}</option>).join("");
const sRes = await fetch(/api/regattas/${activeOfficeRegattaId}/standings/${selectedOfficeClassId});
const sData = await sRes.json();
const races = sData.races || [];
box.innerHTML = `

${clsOpts}
🖨 Печать (Браузер)
📄 MS Word (.docx)
📊 CSV (SailingRaces Win-1251)
📊 CSV (UTF-8)

Выбросов худших гонок: ${sData.num_discards || 0}. Кликните на ячейку гонки для ручной корректировки с защитой символом .
${races.map((r) => <th>r.name{r.is_medal_race ? " (M)" : ""}</th>).join("")}
{(sData.standings || [])
.map((row) => {
const e = row.entry;
const raceCells = races
.map((r) => {
const c = row.races[r.id] || {};
const clsCss = c.discarded ? "discarded-cell" : c.locked ? "locked-cell" : "";
const txt = `\({c.display \vert{}\vert{} ""} (\){c.points ?? 0})`;
return `<td class="\${clsCss}" style="cursor:pointer;" onclick="editManualCell(e.id, {r.id}, 'c.points ?? 0')">{c.discarded ? `[{txt}] : txt}</td>;
})
.join("");
return `
){raceCells}
`;})
.join("")}

Место    Парус    Рулевой / Яхта    Год р.    ID ВФПС    Команда    Сумма    Очки
${row.place || "—"}    e.country {e.sail_number}    ${e.helm_name || e.boat_name}    ${e.helm_birth_year}    ${e.vfps_id}    ${e.team} ({e.city}    ${row.gross_points}    ${row.excluded_note || row.net_points}

`;
} else if (officeSubTab === "catalogs") {
const cRes = await fetch("/api/catalogs");
const cData = await cRes.json();
box.innerHTML = `

💾 Скачать справочники sailors.list и offshore.list для SailingRaces


Справочник яхтсменов (${(cData.sailors || []).length})
${(cData.sailors || [])
.map((s) => <tr><td>${s.vfps_id}</td><td>${s.full_name}</td><td>${s.birth_year}</td><td>${s.sport_rank}</td><td>${s.team} ${s.city}</td><td>${s.coach}</td><td>${s.default_sail}</td></tr>)
.join("")}

ID ВФПС    ФИО    Год р.    Разряд    Команда / Город    Тренер    Парус

`;
}
}
async function saveRegattaParams() {
await fetch(/api/regattas/${activeOfficeRegattaId}, {
method: "PATCH",
headers: { "Content-Type": "application/json" },
body: JSON.stringify({
name: document.getElementById("of-name").value,
place: document.getElementById("of-place").value,
dates: document.getElementById("of-dates").value,
chief_judge_name: document.getElementById("of-cj").value,
chief_secretary_name: document.getElementById("of-cs").value,
finish_multi_rule: document.getElementById("of-fmulti").value,
}),
});
await loadOfficeRegattaData(activeOfficeRegattaId);
}
async function addClassPrompt() {
const name = prompt("Название класса (напр. Оптимист, Кадет, Луч, ORC-1):", "Кадет");
if (!name) return;
const hcap = prompt("Гандикап (NONE, ORC_TOT, ORC_TOD, ORC_TRIPLE_TOT, RS2000, UPO_TOTD, RPO, PORTSMOUTH):", "NONE");
await fetch(/api/regattas/${activeOfficeRegattaId}/classes, {
method: "POST",
headers: { "Content-Type": "application/json" },
body: JSON.stringify({ name, short_codes: name.slice(0, 3).toUpperCase(), handicap_formula: (hcap || "NONE").toUpperCase() }),
});
await loadOfficeRegattaData(activeOfficeRegattaId);
}
async function deleteOfficeClass(cid) {
if (!confirm("Удалить класс и все его результаты?")) return;
await fetch(/api/classes/${cid}, { method: "DELETE" });
selectedOfficeClassId = null;
await loadOfficeRegattaData(activeOfficeRegattaId);
}
async function addEntryPrompt() {
const sail = prompt("Номер на парусе (напр. 1045):", "");
if (!sail) return;
const helm = prompt("ФИО рулевого (или название яхты):", "");
const year = prompt("Год рождения:", "2012");
const vfps = prompt("ID ВФПС (если есть):", "");
await fetch(/api/regattas/${activeOfficeRegattaId}/entries, {
method: "POST",
headers: { "Content-Type": "application/json" },
body: JSON.stringify({ class_id: selectedOfficeClassId, sail_number: sail, helm_name: helm, helm_birth_year: year, vfps_id: vfps }),
});
await loadOfficeRegattaData(activeOfficeRegattaId);
}
async function patchEntry(eid, patch) {
await fetch(/api/entries/${eid}, {
method: "PATCH",
headers: { "Content-Type": "application/json" },
body: JSON.stringify(patch),
});
await loadOfficeRegattaData(activeOfficeRegattaId);
}
async function deleteEntry(eid) {
await fetch(/api/entries/${eid}, { method: "DELETE" });
await loadOfficeRegattaData(activeOfficeRegattaId);
}
async function importEntriesCsv(file) {
if (!file) return;
const fd = new FormData();
fd.append("class_id", selectedOfficeClassId);
fd.append("file", file);
await fetch(/api/regattas/${activeOfficeRegattaId}/import_entries, { method: "POST", body: fd });
await loadOfficeRegattaData(activeOfficeRegattaId);
}
async function autoFleetsSnake() {
const n = parseInt(prompt("Количество флотов (2–6):", "2")) || 2;
await fetch(/api/regattas/${activeOfficeRegattaId}/classes/${selectedOfficeClassId}/fleets_snake, {
method: "POST",
headers: { "Content-Type": "application/json" },
body: JSON.stringify({ num_fleets: n }),
});
await loadOfficeRegattaData(activeOfficeRegattaId);
}
async function showCrewSwapModal() {
const n = parseInt(prompt("Число гонок для таблицы пересадок:", "6")) || 6;
const res = await fetch(/api/regattas/${activeOfficeRegattaId}/classes/${selectedOfficeClassId}/crew_swap, {
method: "POST",
headers: { "Content-Type": "application/json" },
body: JSON.stringify({ num_races: n }),
});
const d = await res.json();
alert("Таблица пересадок сформирована:\n" + JSON.stringify(d.schedule, null, 2));
}
async function addOfficeRace() {
await fetch(/api/regattas/${activeOfficeRegattaId}/races, {
method: "POST",
headers: { "Content-Type": "application/json" },
body: JSON.stringify({}),
});
await loadOfficeRegattaData(activeOfficeRegattaId);
}
async function toggleMedalRace(rid, val) {
await fetch(/api/races/${rid}, {
method: "PATCH",
headers: { "Content-Type": "application/json" },
body: JSON.stringify({ is_medal_race: val }),
});
await renderOfficeSubTab();
}
async function saveProtocolFromTextarea(ptype) {
const raw = document.getElementById(proto-txt-${ptype}).value;
const rows = raw
.split("\n")
.map((l) => l.trim())
.filter(Boolean)
.map((line) => {
const parts = line.split(";").map((s) => s.trim());
if (ptype === "PROTEST") {
return { sail_number: parts[0], penalty_code: parts[1] || "DSQ", penalty_value: parts[2] || "" };
}
if (ptype === "FINISH") {
return { sail_number: parts[0], finish_time_str: parts[1] || "" };
}
return { sail_number: parts[0] };
});
await fetch(/api/races/${selectedOfficeRaceId}/protocols/${ptype}, {
method: "POST",
headers: { "Content-Type": "application/json" },
body: JSON.stringify({ rows }),
});
await renderOfficeSubTab();
}
async function editManualCell(eid, rid, curPts) {
const val = prompt("Введите ручное значение очков (защита символом !):", curPts);
if (val === null) return;
const ent = officeData.entries.find((x) => x.id === eid);
const ov = JSON.parse(ent.manual_override_json || "{}");
ov[String(rid)] = { points: parseFloat(val.replace("!", "")) || 0, display: val };
await patchEntry(eid, { manual_override: ov });
}
async function downloadSailingRacesLists() {
const res = await fetch("/api/sailingraces/lists");
const d = await res.json();
const dl = (name, txt) => {
const a = document.createElement("a");
a.href = URL.createObjectURL(new Blob([txt], { type: "text/plain;charset=windows-1251" }));
a.download = name;
a.click();
};
dl("sailors.list", d.sailors_list_b64 || "");
dl("offshore.list", d.offshore_list_b64 || "");
}
// Загрузка справочника классов при старте
fetch("/api/classes")
.then((r) => r.json())
.then((d) => {
boatClasses = d || {};
});
