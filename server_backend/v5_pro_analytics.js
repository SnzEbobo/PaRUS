(function() {

    let playTimer = null, curData = null;

    const kpiBox = (lbl, val, sub="") => `<div style="background:#020617;border:1px solid #1e293b;border-radius:6px;padding:7px 9px;"><div style="font-size:10.5px;color:#94a3b8;">${lbl}</div><div style="font-size:13px;font-weight:800;color:#f8fafc;margin-top:2px;">${val}</div>${sub ? `<div style="font-size:10px;color:#38bdf8;">${sub}</div>` : ""}</div>`;



    window.renderV5CoachZone = async function() {

        const body = document.getElementById("v5-modal-body");

        if (!body) return;

        body.innerHTML = `<div class="panel-section"><h3>📘 Учебный центр и квалификационные тесты ВФПС</h3><div id="ce-content-box"></div></div>`;

        if (typeof renderSkipperCourseView === "function") renderSkipperCourseView();

    };



    window.openUnifiedCoachModal = function() {

        const ov = document.getElementById("v5-modal-overlay");

        const tabs = document.getElementById("v5-modal-tabs");

        const body = document.getElementById("v5-modal-body");

        if (!ov || !tabs || !body) return;

        ov.classList.remove("hidden");

        ov.style.display = "flex";



        tabs.innerHTML = `

            <strong style="color:#38bdf8;margin-right:10px;">🎓 ТРЕНЕРСКАЯ</strong>

            <button id="ctab-pro" class="btn btn-primary btn-sm">📊 Про-Аналитика & Плеер (H5000)</button>

            <button id="ctab-edu" class="btn btn-secondary btn-sm">📘 Конспект ВФПС</button>

            <button id="ctab-tst" class="btn btn-warning btn-sm">📝 Экзамен (10 вопросов)</button>

        `;

        document.getElementById("ctab-pro").onclick = () => renderProAnalyticsInCoach(body);

        document.getElementById("ctab-edu").onclick = async () => {

            if (playTimer) { clearInterval(playTimer); playTimer = null; }

            await window.renderV5CoachZone();

        };

        document.getElementById("ctab-tst").onclick = async () => {

            if (playTimer) { clearInterval(playTimer); playTimer = null; }

            await window.renderV5CoachZone();

            if (typeof renderSkipperTestView === "function") renderSkipperTestView();

        };

        renderProAnalyticsInCoach(body);

    };



    window.renderProAnalyticsInCoach = function(container) {

        const boats = Object.values((window.lastState && window.lastState.boats) || {});

        const opts = boats.map(b => `<option value="${b.client_id}">${b.sail_number} (${b.boat_class})</option>`).join("");

        container.innerHTML = `<div style="display:flex;align-items:center;justify-content:space-between;background:#0f172a;padding:9px 12px;border-radius:8px;border:1px solid #1e293b;margin-bottom:12px;flex-wrap:wrap;gap:8px;"><div style="display:flex;align-items:center;gap:8px;"><span style="font-size:12px;color:#94a3b8;">Яхта:</span><select id="pa-boat" class="dark-input">${opts}</select><span style="font-size:12px;color:#94a3b8;">Соперник:</span><select id="pa-cmp" class="dark-input"><option value="">— Без сравнения —</option>${opts}</select><button id="pa-run" class="btn btn-success btn-sm">▶ Разбор</button></div><button id="pa-export" class="btn btn-primary btn-sm">📄 Скачать отчёт</button></div><div id="pa-body"></div>`;

        document.getElementById("pa-run").onclick = loadProAnalyticsData;

        document.getElementById("pa-export").onclick = exportCoachReport;

        if (boats.length) loadProAnalyticsData();

        else document.getElementById("pa-body").innerHTML = `<div style="color:#94a3b8;padding:12px;">Ожидание телеметрии яхт (запуск и стоп — в разделе Слесарка)...</div>`;

    }



    async function loadProAnalyticsData() {

        if (playTimer) { clearInterval(playTimer); playTimer = null; }

        const cid = document.getElementById("pa-boat").value, cmp = document.getElementById("pa-cmp").value, body = document.getElementById("pa-body");

        if (!body || !cid) return;

        body.innerHTML = `<div style="color:#38bdf8;">⏳ Расчёт 5 модулей гоночной телеметрии...</div>`;

        const d = await (await fetch(`/api/v5/pro_analytics/${encodeURIComponent(cid)}?compare_id=${encodeURIComponent(cmp)}`)).json();

        curData = d;

        const sm = d.start_metrics, ms = d.maneuver_summary, wa = d.wind_analytics, ta = d.trim_aero, tf = d.tactical_fleet;

        const insHtml = (d.insights || []).map(i => `<div style="background:#020617;border-left:4px solid ${i.level==='good'?'#22c55e':'#f59e0b'};padding:7px 10px;border-radius:6px;margin-bottom:6px;"><b style="color:${i.level==='good'?'#22c55e':'#f59e0b'};font-size:12px;">${i.title}</b><div style="color:#cbd5e1;font-size:11px;margin-top:2px;">${i.text}</div></div>`).join("");

        const tackRows = (d.tacks || []).map(t => `<tr style="border-bottom:1px solid #1e293b;"><td>#${t.rank}</td><td>${t.type} (${t.new_tack})</td><td style="color:${t.gain_m>=0?'#22c55e':'#ef4444'};font-weight:700;">${t.gain_m} м</td><td>${t.duration_sec} с</td><td>${t.min_bs} уз</td><td>${t.exit_ang}° / ${t.exit_spd} уз</td></tr>`).join("");



        body.innerHTML = `

            <div style="display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin-bottom:12px;">

                <div style="background:#0f172a;border:1px solid #1e293b;border-radius:8px;padding:9px;"><div style="font-weight:800;color:#38bdf8;font-size:11.5px;margin-bottom:6px;">1. ПРЕДСТАРТ & BIAS</div><div style="display:grid;grid-template-columns:1fr 1fr;gap:5px;">${kpiBox("Line Bias", `${sm.bias_deg}° / ${sm.bias_m} м`, sm.favored_end)}${kpiBox("DTL (нос)", `${sm.dist_at_gun_m} м`, `Линия ${sm.line_len_m} м`)}${kpiBox("TTL", `${sm.time_to_line_sec} с`, `HTW ${sm.htw_deg}°`)}${kpiBox("TTB (запас)", `${sm.ttb_sec} с`, `${sm.speed_at_gun_kts} уз`)}</div></div>

                <div style="background:#0f172a;border:1px solid #1e293b;border-radius:8px;padding:9px;"><div style="font-weight:800;color:#38bdf8;font-size:11.5px;margin-bottom:6px;">2. МАНЕВРЫ</div><div style="display:grid;grid-template-columns:1fr 1fr;gap:5px;">${kpiBox("Tack Loss", `${ms.avg_loss_m} м`, `${ms.count} пов.`)}${kpiBox("Время ман.", `${ms.avg_dur_sec} с`, "до 95% BS")}${kpiBox("Min BS", `${ms.avg_min_bs} уз`, "в повороте")}${kpiBox("Выход", `${ms.avg_exit_ang}°`, `${ms.avg_exit_spd} уз`)}</div></div>

                <div style="background:#0f172a;border:1px solid #1e293b;border-radius:8px;padding:9px;"><div style="font-weight:800;color:#38bdf8;font-size:11.5px;margin-bottom:6px;">3. ВЕТЕР И МЕТЕО</div><div style="display:grid;grid-template-columns:1fr 1fr;gap:5px;">${kpiBox("Wind Shift Δ", `${wa.twd_delta_deg}°`, `Mean ${wa.twd_mean}°`)}${kpiBox("Период/Ампл.", `${wa.shift_period_min} м`, `±${wa.shift_amp_deg}°`)}${kpiBox("Gust Factor", `${wa.gust_factor}x`, `Std ${wa.tws_std}`)}${kpiBox("Shear/Upwash", `${wa.wind_shear_deg}°`, `Скос ${wa.upwash_deg}°`)}</div></div>

                <div style="background:#0f172a;border:1px solid #1e293b;border-radius:8px;padding:9px;"><div style="font-weight:800;color:#38bdf8;font-size:11.5px;margin-bottom:6px;">4. БАЛАНС И ТРИМ</div><div style="display:grid;grid-template-columns:1fr 1fr;gap:5px;">${kpiBox("Дрейф λ / CTW", `${ta.leeway_deg}°`, `CTW ${ta.ctw_deg}°`)}${kpiBox("Перо руля", `${ta.rudder_deg}°`, "норма 2°–4°")}${kpiBox("Крен / Pitch", `${ta.heel_deg}°`, `RMS ${ta.pitch_rms_deg}°`)}${kpiBox("Штаг / Режим", `${ta.forestay_load_kg} кг`, ta.foil_status)}</div></div>

                <div style="background:#0f172a;border:1px solid #1e293b;border-radius:8px;padding:9px;"><div style="font-weight:800;color:#38bdf8;font-size:11.5px;margin-bottom:6px;">5. ТАКТИКА И ФЛОТ</div><div style="display:grid;grid-template-columns:1fr 1fr;gap:5px;">${kpiBox("Dist Layline", `${tf.dt_layline_m} м`, "с учётом λ")}${kpiBox("Overstand", `${tf.overstand_m} м`, "перебор")}${kpiBox("Cross Margin", `${tf.cross_margin_m} м`, `${tf.cross_margin_loa} корп.`)}${kpiBox("Gain / Теч.", `${tf.gain_vs_fleet_m} м`, `Δ ${tf.current_delta_kts} уз`)}</div></div>

            </div>

            

            <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:12px;">

                <div style="background:#0f172a;border:1px solid #334155;border-radius:8px;padding:9px;"><div style="font-weight:800;color:#f59e0b;font-size:11px;margin-bottom:5px;">⚙️ Рангоут и остойчивость (RM & BROACH RISK)</div><div style="font-size:11px;color:#cbd5e1;">Восст. момент (RM): <b>${(d.rig_ml?.rig||{}).rm_kgm||0} кг·м</b> · Риск брочинга: <b>${(d.rig_ml?.rig||{}).broach_risk_pct||0}%</b><br>Штаг: <b>${(d.rig_ml?.rig||{}).forestay_kg||0} кг</b> (Δ ${(d.rig_ml?.rig||{}).delta_fs_kg||0} кг)<br><span style="color:#f59e0b;">${(d.rig_ml?.rig||{}).status||""}</span></div></div>

                <div style="background:#0f172a;border:1px solid #334155;border-radius:8px;padding:9px;"><div style="font-weight:800;color:#10b981;font-size:11px;margin-bottom:5px;">🤖 ML-подбор VMG (LIGHTGBM + SHAP)</div><div style="font-size:11px;color:#cbd5e1;">Оптимум: TWA <b>${(d.rig_ml?.ml_vmg||{}).opt_twa||0}°</b> · Крен <b>${(d.rig_ml?.ml_vmg||{}).opt_heel||0}°</b> · Штаг <b>${(d.rig_ml?.ml_vmg||{}).opt_forestay_kg||0} кг</b><br>Прогноз прироста VMG: <b style="color:#22c55e;">+${(d.rig_ml?.ml_vmg||{}).pred_vmg_gain||0} уз</b><br><span style="color:#94a3b8;">SHAP: ${(d.rig_ml?.ml_vmg||{}).top_shap||""}</span></div></div>

                <div style="background:#0f172a;border:1px solid #334155;border-radius:8px;padding:9px;"><div style="font-weight:800;color:#ec4899;font-size:11px;margin-bottom:5px;">❤️ Биомеханика экипажа (W' BALANCE)</div><div style="font-size:11px;color:#cbd5e1;">Запас сил (Stamina): <b>${(d.rig_ml?.crew_bio||{}).stamina_pct||100}%</b> · ЧСС: <b>${(d.rig_ml?.crew_bio||{}).hr_pct||75}% max</b><br>Доступно поворотов в темпе: <b>${(d.rig_ml?.crew_bio||{}).tacks_available||6}</b><br><span style="color:#38bdf8;">${(d.rig_ml?.crew_bio||{}).advice||""}</span></div></div>

            </div>

            <div style="display:grid;grid-template-columns:1.1fr 1fr;gap:12px;">

                <div style="display:flex;flex-direction:column;gap:10px;">

                    <div style="background:#0f172a;border:1px solid #1e293b;border-radius:9px;padding:10px;"><div style="display:flex;justify-content:space-between;margin-bottom:6px;"><b style="color:#38bdf8;">🎬 Плеер гонки</b><span id="pa-replay-info" style="font-size:11.5px;color:#cbd5e1;"></span></div><canvas id="pa-replay-canvas" width="540" height="200" style="width:100%;background:#020617;border-radius:6px;"></canvas><div style="display:flex;gap:8px;margin-top:7px;"><button id="pa-play-btn" class="btn btn-primary btn-sm">▶ Play</button><select id="pa-speed-sel" class="dark-input"><option value="1">1x</option><option value="2" selected>2x</option><option value="5">5x</option></select><input id="pa-slider" type="range" min="0" max="${Math.max(0,(d.points||[]).length-1)}" value="${Math.max(0,(d.points||[]).length-1)}" style="flex:1;"></div></div>

                    <div style="background:#0f172a;border:1px solid #1e293b;border-radius:9px;padding:10px;"><div style="font-weight:800;color:#38bdf8;margin-bottom:6px;">🧠 Умное толкование (${d.sail_number})</div>${insHtml}</div>

                </div>

                <div style="background:#0f172a;border:1px solid #1e293b;border-radius:9px;padding:10px;"><div style="font-weight:800;color:#38bdf8;margin-bottom:8px;">🔄 Таблица маневров (Tack & Gybe)</div><table style="width:100%;border-collapse:collapse;font-size:11.5px;text-align:left;"><thead><tr style="color:#94a3b8;border-bottom:1px solid #334155;"><th>#</th><th>Маневр</th><th>Loss/Gain</th><th>Время</th><th>Min BS</th><th>Выход</th></tr></thead><tbody>${tackRows || '<tr><td colspan="6" style="padding:8px;color:#64748b;">Ожидание поворотов...</td></tr>'}</tbody></table></div>

            </div>`;

        const slider = document.getElementById("pa-slider"), btn = document.getElementById("pa-play-btn");

        slider.oninput = () => drawReplayFrame(Number(slider.value));

        btn.onclick = () => {

            if (playTimer) { clearInterval(playTimer); playTimer = null; btn.textContent = "▶ Play"; }

            else {

                if (Number(slider.value) >= Number(slider.max)) slider.value = 0;

                btn.textContent = "⏸ Pause";

                playTimer = setInterval(() => {

                    let next = Number(slider.value) + Number(document.getElementById("pa-speed-sel").value || 2);

                    if (next >= Number(slider.max)) { next = Number(slider.max); clearInterval(playTimer); playTimer = null; btn.textContent = "▶ Play"; }

                    slider.value = next; drawReplayFrame(next);

                }, 120);

            }

        };

        drawReplayFrame(Math.max(0, (d.points || []).length - 1));

    }



    function drawReplayFrame(idx) {

        const c = document.getElementById("pa-replay-canvas");

        if (!c || !curData || !(curData.points || []).length) return;

        const ctx = c.getContext("2d"), w = c.width, h = c.height;

        ctx.clearRect(0, 0, w, h);

        const pts = curData.points, cmp = curData.compare_points || [], marks = curData.marks || {};

        const all = pts.concat(cmp, Object.values(marks).filter(m => m && m.lat));

        const lats = all.map(p => Number(p.lat)), lons = all.map(p => Number(p.lon));

        const minLat = Math.min(...lats) - 0.0002, maxLat = Math.max(...lats) + 0.0002;

        const minLon = Math.min(...lons) - 0.0003, maxLon = Math.max(...lons) + 0.0003;

        const toXY = (la, lo) => [20 + ((lo - minLon) / Math.max(1e-6, maxLon - minLon)) * (w - 40), h - 20 - ((la - minLat) / Math.max(1e-6, maxLat - minLat)) * (h - 40)];

        const ln = (a, b, col, dash) => { if (!a?.lat || !b?.lat) return; const [x1, y1] = toXY(Number(a.lat), Number(a.lon)), [x2, y2] = toXY(Number(b.lat), Number(b.lon)); ctx.save(); ctx.strokeStyle = col; ctx.lineWidth = 1.8; ctx.setLineDash(dash || []); ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke(); ctx.restore(); };
        ln(marks.start_pin, marks.rc_boat, "#00f5d4", []);
        ln(marks.finish_pin, marks.finish_rc, "#e2e8f0", [5, 4]);
        ln(marks.mark_1, marks.mark_2, "#38bdf8", [4, 5]);
        Object.entries(marks).forEach(([k, m]) => { if (m && m.lat) { const [mx, my] = toXY(Number(m.lat), Number(m.lon)); ctx.fillStyle = k.includes("finish") ? "#a855f7" : "#f59e0b"; ctx.beginPath(); ctx.arc(mx, my, 4.5, 0, Math.PI * 2); ctx.fill(); ctx.fillStyle = "#cbd5e1"; ctx.font = "9px sans-serif"; ctx.fillText(m.name || k, mx + 6, my + 3); } });

        const drawPath = (arr, upTo, col) => {

            if (!arr.length) return;

            ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.beginPath();

            for (let i = 0; i <= Math.min(upTo, arr.length - 1); i++) { const [x, y] = toXY(arr[i].lat, arr[i].lon); i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y); }

            ctx.stroke();

            const cur = arr[Math.min(upTo, arr.length - 1)], [bx, by] = toXY(cur.lat, cur.lon);

            ctx.fillStyle = col; ctx.beginPath(); ctx.arc(bx, by, 5, 0, Math.PI * 2); ctx.fill();

        };

        drawPath(cmp, idx, "#a855f7"); drawPath(pts, idx, "#22c55e");

        const p = pts[Math.min(idx, pts.length - 1)], info = document.getElementById("pa-replay-info");

        let distAcc = 0;
        for (let i = 1; i <= Math.min(idx, pts.length - 1); i++) distAcc += Math.hypot((pts[i].lat - pts[i - 1].lat) * 111132, (pts[i].lon - pts[i - 1].lon) * 111320 * Math.cos(pts[i].lat * Math.PI / 180));
        if (info && p) info.textContent = `Кадр ${idx}/${pts.length - 1} · Дист.: ${Math.round(distAcc)} м · SOG: ${p.sog} уз · COG: ${p.cog}° · TWA: ${p.twa}°`;

    }



    function exportCoachReport() {

        if (!curData) return;

        const d = curData, insHtml = (d.insights || []).map(i => `<div style="border-left:4px solid #0284c7;padding:8px 12px;margin:8px 0;background:#f8fafc;"><b>${i.title}</b><br>${i.text}</div>`).join("");

        const html = `<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><title>Отчёт тренера — ${d.sail_number}</title><style>body{font-family:Arial,sans-serif;max-width:850px;margin:24px auto;color:#0f172a;line-height:1.5}</style></head><body><h1>Про-отчёт тренера (H5000 / Expedition / PaRUS)</h1><p><b>Яхта:</b> ${d.sail_number} (${d.boat_class}) · <b>Средняя скорость:</b> ${d.avg_sog} уз (${d.eff_pct}% VPP)</p>${insHtml}<script>window.print();</script></body></html>`;

        const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([html], { type: "text/html;charset=utf-8" })); a.download = `Pro_Coach_Report_${d.sail_number.replace(/\s+/g, "_")}.html`; a.click();

    }

})();

