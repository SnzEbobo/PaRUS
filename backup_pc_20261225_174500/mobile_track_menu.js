(function () {
  function getActiveBoatSummary() {
    const boats = Object.values((window.lastState && window.lastState.boats) || {});
    const sailEl = document.getElementById("lk-sail") || document.getElementById("tr-edit-sail") || document.getElementById("ms-sail");
    const wanted = (sailEl && sailEl.value || "").trim().toUpperCase();
    const b = boats.find(x => String(x.sail_number || "").toUpperCase() === wanted) || boats[0] || {};
    const t = b.telemetry || {};
    return {
      sail_number: b.sail_number || wanted || "RUS 101",
      boat_class: b.boat_class || "Оптимист",
      lat: Number(t.lat || 0),
      lon: Number(t.lon || 0),
      avg_sog: Number(t.sog || 0),
      avg_vmg: Number(t.vmg || 0),
      avg_heel: Number(t.heel || 0),
      polar_scale: Number(t.polar_scale || 1.0),
      eta_shadow: Number(t.eta_shadow || 1.0),
      course_pattern: String(t.course_pattern || ""),
      maneuver: String(t.maneuver || "HOLD"),
      captured_at: new Date().toISOString()
    };
  }
  function closeMenu() {
    const dd = document.getElementById("parus-mob-trk-dd");
    if (dd) dd.style.display = "none";
  }
  window.saveLocalDeviceTrackCsv = function () {
    closeMenu();
    const s = getActiveBoatSummary();
    const key = "parus_local_track_" + s.sail_number.replace(/\s+/g, "_");
    const hist = JSON.parse(localStorage.getItem(key) || "[]");
    hist.push(s);
    localStorage.setItem(key, JSON.stringify(hist.slice(-1800)));
    const hdr = "captured_at,sail_number,boat_class,lat,lon,sog,vmg,heel,polar_scale,eta_shadow,course_pattern,maneuver\n";
    const rows = hist.map(r => [r.captured_at, r.sail_number, r.boat_class, r.lat, r.lon, r.avg_sog, r.avg_vmg, r.avg_heel, r.polar_scale, r.eta_shadow, r.course_pattern, r.maneuver].join(",")).join("\n");
    const day = new Date().toISOString().slice(0, 10).replace(/-/g, "");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([hdr + rows + "\n"], { type: "text/csv;charset=utf-8" }));
    a.download = s.sail_number.replace(/\s+/g, "_") + "_" + day + ".csv";
    a.click();
  };
  window.sendSummaryToCoachServer = async function () {
    closeMenu();
    const s = getActiveBoatSummary();
    try {
      const r = await fetch("/api/v5/tracks/device_summary", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(s) });
      const d = await r.json();
      alert(d && d.ok ? ("Сводка отправлена тренеру (" + s.sail_number + ").\n" + d.stored) : "Ошибка отправки сводки.");
    } catch (e) {
      alert("Нет связи с сервером — трек сохранён локально.");
    }
  };
  function syncLeaderInHeader() {
    const boats = Object.values((window.lastState && window.lastState.boats) || {});
    if (!boats.length) return;
    const byCls = {};
    boats.forEach(b => {
      const c = String(b.boat_class || "Оптимист");
      (byCls[c] = byCls[c] || []).push(b);
    });
    Object.values(byCls).forEach(arr => {
      arr.sort((a, b) => Number((b.telemetry && b.telemetry.sog) || 0) - Number((a.telemetry && a.telemetry.sog) || 0));
    });
    document.querySelectorAll("div, summary, button, span").forEach(el => {
      if (el.children.length > 1) return;
      const t = (el.textContent || "").trim();
      const m = t.match(/^([▸▾►▼•]?\s*)?(Оптимист|Кадет|Луч-мини|Луч-радиал|Луч|ILCA|420|4720|470)\s*\((\d+)\)/);
      if (m && byCls[m[2]] && byCls[m[2]][0]) {
        const lead = byCls[m[2]][0];
        const spd = Number((lead.telemetry && lead.telemetry.sog) || 0).toFixed(1);
        const wanted = (m[1] || "▸ ") + m[2] + " (" + m[3] + ") · Лидер: " + (lead.sail_number || lead.client_id) + " (" + spd + " уз)";
        if (el.textContent !== wanted) el.textContent = wanted;
      }
    });
  }
  function mount() {
    if (window._parusCourseLayer) { window._parusCourseLayer.clearLayers(); }
    if (window._parusShadowLayer) { window._parusShadowLayer.clearLayers(); }
    if (!document.getElementById("parus-mob-trk-wrap")) {
      const wrap = document.createElement("div");
      wrap.id = "parus-mob-trk-wrap";
      wrap.style.cssText = "position:fixed;right:10px;bottom:10px;z-index:9500;";
      wrap.innerHTML =
        "<div id='parus-mob-trk-dd' style='display:none;position:absolute;right:0;bottom:34px;min-width:255px;background:#070c16;border:1px solid #42556e;border-radius:3px;padding:5px;flex-direction:column;gap:4px;'>" +
        "<button type='button' class='btn btn-secondary btn-xs' style='width:100%;text-align:left;' onclick='window.saveLocalDeviceTrackCsv()'>Сохранить трек локально (.csv)</button>" +
        "<button type='button' class='btn btn-primary btn-xs' style='width:100%;text-align:left;' onclick='window.sendSummaryToCoachServer()'>Отправить сводку тренеру</button>" +
        "</div>" +
        "<button type='button' id='parus-mob-trk-btn' class='btn btn-primary btn-xs'>Трек устройства ▾</button>";
      document.body.appendChild(wrap);
      const btn = document.getElementById("parus-mob-trk-btn");
      const dd = document.getElementById("parus-mob-trk-dd");
      btn.onclick = ev => { ev.stopPropagation(); dd.style.display = dd.style.display === "flex" ? "none" : "flex"; };
      document.addEventListener("click", ev => { if (!wrap.contains(ev.target)) closeMenu(); });
    }
    setInterval(syncLeaderInHeader, 1500);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount); else mount();
})();
