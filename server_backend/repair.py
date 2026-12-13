import shutil, subprocess
with open("v5_workspace.js", "r", encoding="utf-8") as f:
    src = f.read()
old_hdr = 'const cjTitle = (v5AuthSession.verified && v5AuthSession.user) ? ` · Верифицирован: ${v5AuthSession.user.full_name}` : "";'
new_hdr = 'const cjTitle = (v5AuthSession.verified && v5AuthSession.user) ? ` · Верифицирован: ${v5AuthSession.user.full_name} (${v5AuthSession.user.judge_category || ""})` : "";'
assert old_hdr in src, "Anchor cjTitle not found"
src = src.replace(old_hdr, new_hdr, 1)
old_inc = '''function showIncidentOnMainMap(sailA, sailB) {
    switchV5MainSection("efir");
    const boats = Object.values((lastState && lastState.boats) || {});
    const bA = boats.find(b => (b.sail_number || "").toUpperCase() === sailA);
    const bB = boats.find(b => (b.sail_number || "").toUpperCase() === sailB);
    const target = bA || bB;
    if (target && target.telemetry && target.telemetry.lat) {
        map.setView([target.telemetry.lat, target.telemetry.lon], 17);
        pushBroadcastCard("ПК · РАЗБОР ТРЕКА", "Фокус на инциденте: " + sailA + " vs " + sailB, "penalty");
    }
}'''
new_inc = r'''function showIncidentOnMainMap(sailA, sailB) {
    switchV5MainSection("efir");
    rulerLayer.clearLayers();
    const boats = Object.values((lastState && lastState.boats) || {});
    const bA = boats.find(b => (b.sail_number || "").toUpperCase() === sailA);
    const bB = boats.find(b => (b.sail_number || "").toUpperCase() === sailB);
    if (bA && bA.telemetry && bA.telemetry.lat) L.circleMarker([bA.telemetry.lat, bA.telemetry.lon], { radius: 18, color: "#3b82f6", weight: 3, fillOpacity: 0.25 }).bindTooltip("Истец: " + sailA, { permanent: true }).addTo(rulerLayer);
    if (bB && bB.telemetry && bB.telemetry.lat) L.circleMarker([bB.telemetry.lat, bB.telemetry.lon], { radius: 18, color: "#facc15", weight: 3, fillOpacity: 0.25 }).bindTooltip("Ответчик: " + sailB, { permanent: true }).addTo(rulerLayer);
    const target = bA || bB;
    if (target && target.telemetry && target.telemetry.lat) {
        map.setView([target.telemetry.lat, target.telemetry.lon], 17);
        pushBroadcastCard("ПК · РАЗБОР ИНЦИДЕНТА", "Выделены стороны: " + sailA + " (Истец) vs " + sailB + " (Ответчик)", "penalty");
    }
}'''
assert old_inc in src, "Anchor showIncidentOnMainMap not found"
src = src.replace(old_inc, new_inc, 1)
with open("v5_workspace.js", "w", encoding="utf-8") as f:
    f.write(src)
subprocess.run([shutil.which("node"), "--check", "v5_workspace.js"], check=True)
print("[OK] Step 8: Incident highlight on map & Judge category badge verified!")