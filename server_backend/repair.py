with open("app.js", "r", encoding="utf-8") as f:
    js = f.read()

# 1. Заменяем иконки яхт, флаги МСС на катере ГК и 3D-бочки буёв
s_idx = js.find("function buildBoatSvgIcon(")
e_idx = js.find("function syncRrsSelectors()")

new_3d_visuals = '''function buildBoatSvgIcon(boat, rankIdx, color, windDir, gapText) {
    const t = boat.telemetry || {};
    const cog = Number(t.cog || t.cog_deg || 0);
    const kmh = (Number(t.sog || t.sog_kts || 0) * 1.852).toFixed(1);
    const diff = ((cog - windDir + 540) % 360) - 180;
    const isPort = diff >= 0;
    const sailAngle = isPort ? -30 : 30;
    const tackEdge = isPort ? "#ef4444" : "#22c55e";
    const isPen = Boolean(boat.auto_ocs_flag || boat.active_penalty_turns > 0);
    const badgeBg = isPen ? "linear-gradient(180deg,#dc2626,#7f1d1d)" : (rankIdx === 0 ? "linear-gradient(180deg,#065f46,#022c22)" : "linear-gradient(180deg,#1e293b,#090d16)");
    const borderCol = isPen ? "#fca5a5" : (rankIdx === 0 ? "#facc15" : color);
    const star = rankIdx === 0 ? "★ " : "";
    const penTxt = boat.auto_ocs_flag ? " " + boat.auto_ocs_flag : (boat.active_penalty_turns > 0 ? " P:" + boat.active_penalty_turns : "");

    const svgHull = "<svg width='52' height='52' viewBox='-26 -26 52 52' style='overflow:visible;display:block;filter:drop-shadow(0 6px 6px rgba(0,0,0,0.75));'>" +
        "<g transform='rotate(" + cog + ")'>" +
        "<ellipse cx='0' cy='18' rx='4' ry='10' fill='rgba(255,255,255,0.28)'/>" +
        "<path d='M 0,-21 C 8,-11 9,6 6,17 L -6,17 C -9,6 -8,-11 0,-21 Z' fill='" + color + "' stroke='#ffffff' stroke-width='2'/>" +
        "<path d='M 0,-18 C 3,-9 4,5 2,15 L -2,15 C -4,5 -3,-9 0,-18 Z' fill='rgba(15,23,42,0.55)'/>" +
        "<path d='M 0,-7 Q " + (sailAngle > 0 ? "11" : "-11") + ",5 0,16' fill='rgba(255,255,255,0.95)' stroke='" + tackEdge + "' stroke-width='2.4' transform='rotate(" + sailAngle + " 0 -7)'/>" +
        "<circle cx='0' cy='-7' r='2.2' fill='#facc15'/>" +
        "</g></svg>";

    const mastTag = "<div style='position:absolute;left:26px;bottom:28px;display:flex;flex-direction:column;align-items:flex-start;pointer-events:none;'>" +
        "<div style='background:" + badgeBg + ";border:1.5px solid " + borderCol + ";border-bottom:3px solid " + borderCol + ";border-radius:6px;padding:4px 8px;color:#fff;font-size:11px;line-height:1.25;white-space:nowrap;box-shadow:0 6px 16px rgba(0,0,0,0.85);'>" +
        "<div style='font-weight:900;text-shadow:0 1px 2px #000;'><span style='color:#38bdf8;margin-right:4px;'>" + star + (rankIdx + 1) + "</span>" + boat.sail_number + penTxt + "</div>" +
        "<div style='font-family:Consolas,monospace;font-size:10px;color:#a7f3d0;'>" + kmh + " км/ч · <span style='color:#e2e8f0;'>" + (gapText || "LEADER") + "</span></div>" +
        "</div>" +
        "<div style='width:2.5px;height:16px;background:linear-gradient(180deg," + borderCol + ",#fff);margin-left:5px;'></div>" +
        "</div>";

    return L.divIcon({
        className: "",
        html: "<div style='position:relative;width:52px;height:52px;'>" + svgHull + mastTag + "</div>",
        iconSize: new Array(52, 52),
        iconAnchor: new Array(26, 26)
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
    let flagsHtml = "";
    if (isStart) {
        let items = "";
        if (isRecall) items += buildFlagSvg("RECALL");
        else {
            if (rem > 0 && rem <= 300) items += buildFlagSvg("CLASS");
            if (rem > 60 && rem <= 240) items += buildFlagSvg(pFlag);
        }
        if (items) {
            flagsHtml = "<div style='position:absolute;left:24px;bottom:28px;display:flex;flex-direction:column;gap:3px;padding-left:3px;border-left:2.5px solid #e2e8f0;'>" + items + "</div>";
        }
    }
    const boatSvg = "<svg width='46' height='46' viewBox='-23 -23 46 46' style='overflow:visible;filter:drop-shadow(0 5px 6px rgba(0,0,0,0.8));'>" +
        "<path d='M 0,-20 C 9,-12 10,4 8,18 L -8,18 C -10,4 -9,-12 0,-20 Z' fill='#f8fafc' stroke='#0284c7' stroke-width='2'/>" +
        "<rect x='-5' y='-4' width='10' height='12' rx='2' fill='#0284c7'/>" +
        "<rect x='-4' y='-2' width='8' height='4' fill='#38bdf8'/>" +
        "</svg>";
    return L.divIcon({
        className: "",
        html: "<div style='position:relative;width:46px;height:46px;cursor:grab;'>" + boatSvg + flagsHtml + "</div>",
        iconSize: new Array(46, 46),
        iconAnchor: new Array(23, 23)
    });
}

function buildBuoyBarrelIcon(key) {
    const col = key === "start_pin" ? "#ef4444" : (key === "finish_pin" ? "#3b82f6" : "#f97316");
    const topCol = key === "start_pin" ? "#fca5a5" : (key === "finish_pin" ? "#93c5fd" : "#fde047");
    const svg = "<svg width='30' height='36' viewBox='-15 -22 30 36' style='overflow:visible;filter:drop-shadow(0 5px 5px rgba(0,0,0,0.8));'>" +
        "<ellipse cx='0' cy='8' rx='10' ry='4' fill='rgba(0,245,212,0.35)'/>" +
        "<path d='M -7,-10 L -7,6 A 7,3.5 0 0,0 7,6 L 7,-10 Z' fill='" + col + "' stroke='#ffffff' stroke-width='1.5'/>" +
        "<ellipse cx='0' cy='-10' rx='7' ry='3.5' fill='" + topCol + "' stroke='#ffffff' stroke-width='1.5'/>" +
        "<line x1='0' y1='-10' x2='0' y2='-19' stroke='#ffffff' stroke-width='1.5'/>" +
        "<circle cx='0' cy='-20' r='2.5' fill='#facc15'/>" +
        "</svg>";
    return L.divIcon({ className: "", html: svg, iconSize: new Array(30, 36), iconAnchor: new Array(15, 28) });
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
L.polyline(boatTrails[b.client_id], { color: col, weight: 4, opacity: 0.8 }).addTo(arLayerGroup);
}
const lt0 = boats.at(0) && boats.at(0).telemetry;
const d0 = (idx === 0 || !lt0 || !lt0.lat) ? 0 : haversineM(lt0.lat, lt0.lon, t.lat, t.lon);
const gStr = formatGap(d0, Number(t.sog || 0), b.boat_class);
L.marker([t.lat, t.lon], { icon: buildBoatSvgIcon(b, idx, col, wDir, gStr) }).addTo(arLayerGroup);
});
}
'''
if s_idx > 0 and e_idx > s_idx:
    js = js[:s_idx] + new_3d_visuals + js[e_idx:]
with open("app.js", "w", encoding="utf-8") as f:
    f.write(js)
print("3D_VESSELS_FLAGS_BARRELS_OK")