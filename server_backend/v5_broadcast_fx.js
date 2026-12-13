let v5BroadcastPreset = "STANDARD";
const flagOverlayLayer = L.layerGroup().addTo(map);
function setV5BroadcastPreset(mode) {
    v5BroadcastPreset = mode;
    ["MIN", "STANDARD", "TACTIC"].forEach(k => {
        const b = document.getElementById("v5-pr-" + k);
        if (b) b.style.background = (k === mode) ? "#0284c7" : "#1e293b";
    });
    renderBroadcastFlagpoles();
}
function mountBroadcastPresetBar() {
    if (document.getElementById("v5-preset-bar")) return;
    const bar = document.createElement("div");
    bar.id = "v5-preset-bar";
    bar.style.cssText = "position:fixed;bottom:14px;left:50%;transform:translateX(-50%);z-index:1150;display:flex;gap:4px;background:rgba(9,13,22,0.92);padding:4px 8px;border-radius:8px;border:1px solid #334155;";
    bar.innerHTML = "<span style='font-size:11px;color:#94a3b8;align-self:center;margin-right:4px;'>ТВ-Эфир:</span>" +
        "<button id='v5-pr-MIN' class='btn btn-xs' style='background:#1e293b;' onclick=\"setV5BroadcastPreset('MIN')\">Минимум</button>" +
        "<button id='v5-pr-STANDARD' class='btn btn-xs' style='background:#0284c7;' onclick=\"setV5BroadcastPreset('STANDARD')\">Стандарт (Флагштоки)</button>" +
        "<button id='v5-pr-TACTIC' class='btn btn-xs' style='background:#1e293b;' onclick=\"setV5BroadcastPreset('TACTIC')\">Тактика (VMG/Крен)</button>";
    document.body.appendChild(bar);
}
function renderBroadcastFlagpoles() {
    flagOverlayLayer.clearLayers();
    if (!lastState || !lastState.boats || v5BroadcastPreset === "MIN") return;
    const ranked = rankFleet(Object.values(lastState.boats));
    const leader = ranked[0];
    ranked.forEach((b, idx) => {
        const t = b.telemetry || {};
        if (!t.lat || !t.lon) return;
        const kmh = ((t.sog || 0) * 1.852).toFixed(1);
        const gapM = (leader && idx > 0 && leader.telemetry) ? Math.round(haversineM(t.lat, t.lon, leader.telemetry.lat, leader.telemetry.lon)) : 0;
        const extra = v5BroadcastPreset === "TACTIC" ? (" · " + Math.round(t.cog || 0) + "° / крен " + Math.round(t.heel || 0) + "°") : (idx > 0 ? (" · -" + gapM + "м") : " · ЛИДЕР");
        const html = "<div style='display:flex;flex-direction:column;align-items:center;pointer-events:none;transform:translateY(-28px);'>" +
            "<div style='background:rgba(9,13,22,0.92);border:1px solid #38bdf8;color:#fff;padding:1px 5px;border-radius:4px;font-size:10px;font-weight:800;white-space:nowrap;'>#" + (idx + 1) + " " + b.sail_number + " · " + kmh + " км/ч" + extra + "</div>" +
            "<div style='display:flex;align-items:flex-start;'><div style='width:2px;height:18px;background:#e2e8f0;'></div>" +
            "<div style='width:14px;height:9px;border:1px solid #475569;background:linear-gradient(to bottom,#ffffff 33%,#0039a6 33%,#0039a6 66%,#d52b1e 66%);'></div></div></div>";
        L.marker([t.lat, t.lon], { interactive: false, icon: L.divIcon({ className: "", html: html, iconSize: [0, 0] }) }).addTo(flagOverlayLayer);
    });
}
setTimeout(function () {
    mountBroadcastPresetBar();
    setInterval(renderBroadcastFlagpoles, 750);
}, 1000);
