with open("app.js", "r", encoding="utf-8") as f:
    js = f.read()

s_idx = js.find("function buildBoatSvgIcon(")
e_idx = js.find("function buildFlagSvg(")

real_scale_3d_boats = '''function metersToPx(meters, lat) {
    const z = map.getZoom();
    const mPerPx = 156543.03392 * Math.cos((lat || 56.09) * Math.PI / 180.0) / Math.pow(2, z);
    return Math.max(14, Math.round(meters / mPerPx));
}

function buildBoatSvgIcon(boat, rankIdx, color, windDir, gapText) {
    const t = boat.telemetry || {};
    const cog = Number(t.cog || t.cog_deg || 0);
    const heel = Number(t.heel || 0);
    const kmh = (Number(t.sog || t.sog_kts || 0) * 1.852).toFixed(1);
    const loaM = BOAT_LOA_MAP[boat.boat_class] || 2.31;
    const sz = Math.max(24, Math.min(84, metersToPx(loaM * 1.6, t.lat)));
    const half = Math.round(sz / 2);

    const diff = ((cog - windDir + 540) % 360) - 180;
    const isPort = diff >= 0;
    const sailAngle = isPort ? -32 : 32;
    const tackEdge = isPort ? "#ef4444" : "#22c55e";
    const heelShift = Math.max(-5, Math.min(5, heel * 0.25));
    const isPen = Boolean(boat.auto_ocs_flag || boat.active_penalty_turns > 0);
    const badgeBg = isPen ? "linear-gradient(180deg,#dc2626,#7f1d1d)" : (rankIdx === 0 ? "linear-gradient(180deg,#065f46,#022c22)" : "linear-gradient(180deg,#1e293b,#090d16)");
    const borderCol = isPen ? "#fca5a5" : (rankIdx === 0 ? "#facc15" : color);
    const star = rankIdx === 0 ? "★ " : "";
    const penTxt = boat.auto_ocs_flag ? " " + boat.auto_ocs_flag : (boat.active_penalty_turns > 0 ? " P:" + boat.active_penalty_turns : "");

    const svgHull = "<svg width='" + sz + "' height='" + sz + "' viewBox='-26 -26 52 52' style='overflow:visible;display:block;'>" +
        "<g transform='rotate(" + cog + ")'>" +
        "<ellipse cx='" + (3 + heelShift) + "' cy='4' rx='9' ry='21' fill='rgba(0,0,0,0.55)'/>" +
        "<path d='M -4,18 L -8,25 L 8,25 L 4,18 Z' fill='rgba(255,255,255,0.35)'/>" +
        "<path d='M 0,-22 C 9,-12 10,6 7,18 L -7,18 C -10,6 -9,-12 0,-22 Z' fill='#0f172a' stroke='#ffffff' stroke-width='1.8'/>" +
        "<path d='M 0,-20 C 7,-11 8,5 5.5,16.5 L -5.5,16.5 C -8,5 -7,-11 0,-20 Z' fill='" + color + "'/>" +
        "<path d='M 0,-16 C 4,-8 5,4 3.5,14 L -3.5,14 C -5,4 -4,-8 0,-16 Z' fill='rgba(2,6,23,0.65)'/>" +
        "<line x1='0' y1='17' x2='" + (-heelShift) + "' y2='23' stroke='#facc15' stroke-width='2' stroke-linecap='round'/>" +
        "<g transform='rotate(" + sailAngle + " 0 -7)'>" +
        "<path d='M 0,-8 Q " + (sailAngle > 0 ? "14" : "-14") + ",4 0,18 Q " + (sailAngle > 0 ? "6" : "-6") + ",5 0,-8 Z' fill='rgba(255,255,255,0.96)' stroke='" + tackEdge + "' stroke-width='2.2'/>" +
        "<line x1='0' y1='0' x2='" + (sailAngle > 0 ? "7" : "-7") + "' y2='1' stroke='#94a3b8' stroke-width='1.2'/>" +
        "<line x1='0' y1='8' x2='" + (sailAngle > 0 ? "6" : "-6") + "' y2='9' stroke='#94a3b8' stroke-width='1.2'/>" +
        "</g>" +
        "<circle cx='0' cy='-7' r='2.5' fill='#facc15' stroke='#090d16' stroke-width='1'/>" +
        "</g></svg>";

    const mastTag = "<div style='position:absolute;left:" + half + "px;bottom:" + (half + 4) + "px;display:flex;flex-direction:column;align-items:flex-start;pointer-events:none;'>" +
        "<div style='background:" + badgeBg + ";border:1.5px solid " + borderCol + ";border-bottom:3px solid " + borderCol + ";border-radius:6px;padding:4px 8px;color:#fff;font-size:11px;line-height:1.25;white-space:nowrap;box-shadow:0 6px 16px rgba(0,0,0,0.85);'>" +
        "<div style='font-weight:900;text-shadow:0 1px 2px #000;'><span style='color:#38bdf8;margin-right:4px;'>" + star + (rankIdx + 1) + "</span>" + boat.sail_number + penTxt + "</div>" +
        "<div style='font-family:Consolas,monospace;font-size:10px;color:#a7f3d0;'>" + kmh + " км/ч · <span style='color:#e2e8f0;'>" + (gapText || "LEADER") + "</span></div>" +
        "</div>" +
        "<div style='width:2.5px;height:16px;background:linear-gradient(180deg," + borderCol + ",#fff);margin-left:5px;'></div>" +
        "</div>";

    return L.divIcon({
        className: "",
        html: "<div style='position:relative;width:" + sz + "px;height:" + sz + "px;'>" + svgHull + mastTag + "</div>",
        iconSize: new Array(sz, sz),
        iconAnchor: new Array(half, half)
    });
}

'''

if s_idx > 0 and e_idx > s_idx:
    js = js[:s_idx] + real_scale_3d_boats + js[e_idx:]

# 2. Судейские катера (rc_boat, finish_rc) строго 5.0 метров по масштабу карты
old_cb = js[js.find("function buildCommitteeBoatIcon("):js.find("function buildBuoyBarrelIcon(")]
new_cb = '''function buildCommitteeBoatIcon(isStart, race) {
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

'''

if old_cb:
    js = js.replace(old_cb, new_cb)

# Перерисовываем масштаб судов и яхт при изменении зума карты
if 'map.on("zoomend"' not in js:
    js = js.replace("connectWS();", 'map.on("zoomend", redrawAllLayers);\nconnectWS();')

with open("app.js", "w", encoding="utf-8") as f:
    f.write(js)

print("REAL_SCALE_5M_BOATS_AND_3D_HULLS_OK")