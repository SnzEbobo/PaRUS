const coachLayerGroup = L.layerGroup().addTo(map);
let lastCoachData = null;

function buildPolarSvg(polar) {
    if (!polar || !polar.length) return "<div class='hint-lbl'>Недостаточно данных для поляры</div>";
    const maxKts = Math.max(4, ...polar.map(p => p.max_kts || 1));
    const cx = 110, cy = 110, rMax = 88;
    let rings = "";
    [0.5, 1.0].forEach(k => {
        rings += `<circle cx="${cx}" cy="${cy}" r="${Math.round(rMax * k)}" fill="none" stroke="#334155" stroke-dasharray="3,3"/>`;
    });
    const toPts = (sideSign, key) => polar.map(p => {
        const rad = (p.twa * sideSign - 90) * Math.PI / 180;
        const r = Math.min(rMax, ((p[key] || 0) / maxKts) * rMax);
        return `${(cx + r * Math.cos(rad)).toFixed(1)},${(cy + r * Math.sin(rad)).toFixed(1)}`;
    }).join(" ");
    return `<svg width="220" height="220" viewBox="0 0 220 220" style="display:block;margin:6px auto;background:#090d16;border-radius:10px;border:1px solid #1e293b;">
        ${rings}
        <line x1="${cx}" y1="14" x2="${cx}" y2="206" stroke="#334155"/>
        <line x1="14" y1="${cy}" x2="206" y2="${cy}" stroke="#334155"/>
        <text x="${cx}" y="12" fill="#38bdf8" font-size="9" text-anchor="middle">ВЕТЕР 0°</text>
        <text x="198" y="${cy - 3}" fill="#94a3b8" font-size="8" text-anchor="end">90°</text>
        <text x="22" y="${cy - 3}" fill="#94a3b8" font-size="8">90°</text>
        <polyline points="${toPts(1, 'avg_kts')}" fill="none" stroke="#22c55e" stroke-width="2.2"/>
        <polyline points="${toPts(-1, 'avg_kts')}" fill="none" stroke="#ef4444" stroke-width="2.2"/>
        <polyline points="${toPts(1, 'max_kts')}" fill="none" stroke="#38bdf8" stroke-width="1.2" stroke-dasharray="3,3"/>
    </svg>`;
}

function mountCoachTabUI() {
    if (document.getElementById("tab-coach")) return;
    const replayBtn = document.querySelector('.tab-btn[data-tab="replay"]');
    const sidebar = document.querySelector(".sidebar");
    if (!replayBtn || !sidebar) return;

    const btn = document.createElement("button");
    btn.className = "tab-btn";
    btn.dataset.tab = "coach";
    btn.textContent = "📊 Тренер";
    btn.onclick = function () { if (window.openUnifiedCoachModal) { window.openUnifiedCoachModal(); } else { switchTab("coach"); refreshCoachSources(); } };
    replayBtn.parentElement.insertBefore(btn, replayBtn.nextSibling);

    const pane = document.createElement("div");
    pane.id = "tab-coach";
    pane.className = "tab-content";
    pane.innerHTML = `
        <div class="panel-section">
            <div class="section-header">
                <h3>Дебрифинг и Аналитика (Sail Tactician)</h3>
                <button class="btn btn-secondary btn-xs" id="coach-refresh-btn">↻</button>
            </div>
            <label class="hint-lbl">Выберите яхту флота или архивный трек:</label>
            <div class="row-inline" style="margin-bottom:6px;">
                <select id="coach-source-sel" class="dark-input"></select>
                <button class="btn btn-primary btn-sm" id="coach-run-btn">Разбор</button>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:6px;">
                <div><span class="hint-lbl">Обрезка старт: <b id="c-t0-val">0%</b></span><input type="range" id="c-trim-0" min="0" max="80" value="0" style="width:100%;"></div>
                <div><span class="hint-lbl">Обрезка финиш: <b id="c-t1-val">100%</b></span><input type="range" id="c-trim-1" min="20" max="100" value="100" style="width:100%;"></div>
            </div>
            <div class="btn-row">
                <button class="btn btn-secondary btn-xs" id="coach-clear-map">Очистить слой трека</button>
            </div>
        </div>
        <div id="coach-report-box"></div>
    `;
    sidebar.appendChild(pane);

    document.getElementById("coach-refresh-btn").onclick = refreshCoachSources;
    document.getElementById("coach-run-btn").onclick = runCoachAnalysis;
    document.getElementById("coach-clear-map").onclick = function () { coachLayerGroup.clearLayers(); };
    const t0 = document.getElementById("c-trim-0"), t1 = document.getElementById("c-trim-1");
    t0.oninput = function () { document.getElementById("c-t0-val").textContent = t0.value + "%"; };
    t1.oninput = function () { document.getElementById("c-t1-val").textContent = t1.value + "%"; };
    t0.onchange = runCoachAnalysis;
    t1.onchange = runCoachAnalysis;
}

async function refreshCoachSources() {
    const sel = document.getElementById("coach-source-sel");
    if (!sel) return;
    const prev = sel.value;
    sel.innerHTML = "";
    const boats = Object.values((lastState && lastState.boats) || {});
    boats.forEach(b => {
        const o = document.createElement("option");
        o.value = "LIVE:" + b.client_id;
        o.textContent = "🟢 " + b.sail_number + " (" + b.boat_class + " · " + b.helm_name + ")";
        sel.appendChild(o);
    });
    try {
        const tr = await apiJson("/api/tracks");
        (tr.tracks || []).forEach(fn => {
            const o = document.createElement("option");
            o.value = "FILE:" + fn;
            o.textContent = "📁 Архив: " + fn;
            sel.appendChild(o);
        });
    } catch (_) {}
    if (prev) sel.value = prev;
}

async function runCoachAnalysis() {
    const sel = document.getElementById("coach-source-sel");
    const box = document.getElementById("coach-report-box");
    if (!sel || !sel.value || !box) return;
    const t0 = Number(document.getElementById("c-trim-0").value || 0);
    const t1 = Number(document.getElementById("c-trim-1").value || 100);
    box.innerHTML = "<div class='panel-section'><span class='hint-lbl'>Расчёт манёвров и поляры...</span></div>";
    try {
        let data;
        if (sel.value.startsWith("LIVE:")) {
            const cid = sel.value.slice(5);
            data = await apiJson(`/api/analytics/live/${encodeURIComponent(cid)}?trim_start=${t0}&trim_end=${t1}`);
        } else {
            const fn = sel.value.slice(5);
            data = await apiJson(`/api/analytics/track/${encodeURIComponent(fn)}`, {
                method: "POST", body: JSON.stringify({ trim_start: t0, trim_end: t1 })
            });
        }
        if (!data.ok) {
            box.innerHTML = `<div class='panel-section' style='color:#f87171;'>${data.error || "Нет данных"}</div>`;
            return;
        }
        lastCoachData = data;
        drawCoachTrackOnMap(data);
        renderCoachCards(data, box);
    } catch (e) {
        box.innerHTML = `<div class='panel-section' style='color:#f87171;'>Ошибка: ${e.message}</div>`;
    }
}

function drawCoachTrackOnMap(data) {
    coachLayerGroup.clearLayers();
    const pts = data.points || [];
    if (pts.length < 2) return;
    const maxSog = Math.max(2, data.summary.max_kts || 8);
    for (let i = 1; i < pts.length; i++) {
        const ratio = Math.min(1, Math.max(0, (pts[i].sog || 0) / maxSog));
        const col = ratio > 0.72 ? "#22c55e" : (ratio > 0.42 ? "#eab308" : "#ef4444");
        L.polyline([[pts[i - 1].lat, pts[i - 1].lon], [pts[i].lat, pts[i].lon]], { color: col, weight: 4.5, opacity: 0.92 }).addTo(coachLayerGroup);
    }
    const man = data.maneuvers || {};
    (man.tacks || []).forEach((t, idx) => {
        const bg = t.good ? "#0284c7" : "#dc2626";
        const ic = L.divIcon({ className: "", html: `<div style="background:${bg};color:#fff;border:1.5px solid #fff;border-radius:50%;width:18px;height:18px;font-size:10px;font-weight:900;display:flex;align-items:center;justify-content:center;">T</div>`, iconSize: new Array(18, 18), iconAnchor: [9, 9] });
        L.marker([t.lat, t.lon], { icon: ic }).bindPopup(`<b>Оверштаг #${idx + 1}</b><br>${t.note}<br>Вход: ${t.v_entry} уз → Мин: ${t.v_min} уз`).addTo(coachLayerGroup);
    });
    (man.gybes || []).forEach((g, idx) => {
        const ic = L.divIcon({ className: "", html: `<div style="background:#c026d3;color:#fff;border:1.5px solid #fff;border-radius:50%;width:18px;height:18px;font-size:10px;font-weight:900;display:flex;align-items:center;justify-content:center;">G</div>`, iconSize: new Array(18, 18), iconAnchor: [9, 9] });
        L.marker([g.lat, g.lon], { icon: ic }).bindPopup(`<b>Фордевинд #${idx + 1}</b><br>${g.note}`).addTo(coachLayerGroup);
    });
    map.fitBounds(L.latLngBounds(pts.map(p => [p.lat, p.lon])), { padding: [40, 40] });
}

function renderCoachCards(data, box) {
    const s = data.summary, tc = data.tacks_compare, lc = data.legs_compare;
    const cardsHtml = (data.coach_cards || []).map((c, i) => `
        <div class="rrs-box" style="margin-bottom:6px;cursor:pointer;border-left-color:#f59e0b;" onclick="map.setView([${c.lat},${c.lon}],17)">
            <div style="font-weight:800;color:#fde047;">#${i + 1} ${c.title}</div>
            <div style="font-size:11px;color:#cbd5e1;margin-top:2px;">${c.detail}</div>
            <div style="font-size:10px;color:#38bdf8;margin-top:3px;">💡 ${c.drill} (нажмите для фокуса)</div>
        </div>
    `).join("");

    box.innerHTML = `
        <div class="panel-section">
            <h3>Сводка заезда (${data.boat_class})</h3>
            <div class="boat-metrics" style="margin-bottom:6px;">
                <div><span>ДИСТ.</span>${s.distance_m} м</div>
                <div><span>СР. КМ/Ч</span>${(s.avg_kts * 1.852).toFixed(1)}</div>
                <div><span>МАКС</span>${(s.max_kts * 1.852).toFixed(1)}</div>
                <div><span>ПОТЕРИ</span>-${s.lost_loa} LOA</div>
            </div>
            <div class="boat-metrics">
                <div><span>ОВЕРШТАГ</span>${s.tacks}</div>
                <div><span>ФОРДЕВ.</span>${s.gybes}</div>
                <div><span>СР. КРЕН</span>${s.avg_heel}°</div>
                <div><span>ОВЕРКИЛЬ</span>${s.capsizes}</div>
            </div>
        </div>
        <div class="panel-section">
            <h3>Карточка тренера (Coach Card)</h3>
            ${cardsHtml}
        </div>
        <div class="panel-section">
            <h3>Левый vs Правый галс · Лавировка vs Фордевинд</h3>
            <div style="font-size:11px;margin-bottom:6px;">
                <b>Левый (${tc.port_pct}%):</b> ${(tc.port_kts * 1.852).toFixed(1)} км/ч · VMG ${tc.port_vmg} уз<br>
                <b>Правый (${tc.stbd_pct}%):</b> ${(tc.stbd_kts * 1.852).toFixed(1)} км/ч · VMG ${tc.stbd_vmg} уз
            </div>
            <div style="font-size:11px;color:#94a3b8;margin-bottom:6px;">
                <b>Лавировка:</b> ${lc.upwind_m} м (${(lc.upwind_kts * 1.852).toFixed(1)} км/ч) · <b>Фордевинд:</b> ${lc.downwind_m} м (${(lc.downwind_kts * 1.852).toFixed(1)} км/ч)
            </div>
            <h3>Фактическая поляра (Зелён: Лев / Красн: Прав)</h3>
            ${buildPolarSvg(data.polar)}
        </div>
    `;
}

setTimeout(mountCoachTabUI, 600);
