function _renderSkillCell(sk) {
  const s = sk || { races: 0, tactics: 0.25, speed: 0.25, start: 0.25, boat_handling: 0.25 };
  const row = (lbl, val, col) => {
    const pct = Math.max(0, Math.min(100, Math.round(Number(val || 0) * 100)));
    return `<div style="display:grid;grid-template-columns:56px 1fr 30px;gap:4px;align-items:center;font-size:10.5px;line-height:1.25;"><span style="color:#94a3b8;">${lbl}</span><div style="height:4px;background:#0f172a;border:1px solid #334155;"><div style="width:${pct}%;height:100%;background:${col};"></div></div><span style="text-align:right;font-variant-numeric:tabular-nums;color:#e2e8f0;">${pct}%</span></div>`;
  };
  const avg = Math.round(((Number(s.tactics||0)+Number(s.speed||0)+Number(s.start||0)+Number(s.boat_handling||0))/4)*100);
  return `<div style="min-width:155px;" title="— —: ${avg}% ? —: ${s.races || 0}">${row('—', s.tactics, '#38bdf8')}${row('—', s.speed, '#4ade80')}${row('—', s.start, '#fbbf24')}${row('—.', s.boat_handling, '#a78bfa')}<div style="font-size:10px;color:#64748b;margin-top:2px;">—: ${avg}% ? —: ${s.races || 0}</div></div>`;
}
window._lastEvoData = null;
window._printAthleteEvolution = function () {
    const r = window._lastEvoData;
    if (!r) return;
    const rows = (r.points || []).map(pt => `<tr><td>${pt.ts}</td><td>${pt.vmg}</td><td>${pt.heel}°</td><td>${pt.verdict}</td><td>${pt.smart}</td></tr>`).join("");
    const html = `<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><title>Отчёт эволюции ${r.sail_number}</title><style>body{font-family:Arial,sans-serif;margin:24px;color:#0f172a}table{border-collapse:collapse;width:100%;font-size:12px}th,td{border:1px solid #334155;padding:5px 7px;text-align:left}th{background:#f1f5f9}</style></head><body><h2>Отчёт эволюции спортсмена: ${r.sail_number} (тренер ${r.coach})</h2><p><b>Период:</b> ${r.date_from || "начало"} — ${r.date_to || "текущая дата"} · <b>Срезов:</b> ${r.count || 0} · <b>ΔVMG:</b> ${r.delta_vmg_period || 0} уз · <b>ΔКрен:</b> ${r.delta_heel_period || 0}°</p><p><b>Официальные финиши и коды ППГ-25:</b> ${(r.official_results || []).join(', ') || 'нет записей'}</p><table><thead><tr><th>Дата / Гонка</th><th>VMG (уз)</th><th>Крен</th><th>Оценка</th><th>Умное толкование</th></tr></thead><tbody>${rows}</tbody></table><script>window.print();</script></body></html>`;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([html], { type: "text/html;charset=utf-8" }));
    a.download = `Evolution_${String(r.sail_number || "RUS").replace(/\s+/g, "_")}.html`;
    a.click();
};

function buildEvolutionSvg(pts) {
    if (!pts || pts.length < 2) return "";
    const w = 660, h = 115;
    const maxV = Math.max(3.5, ...pts.map(x => Number(x.vmg || 0)));
    const maxH = Math.max(18.0, ...pts.map(x => Number(x.heel || 0)));
    const vLine = pts.map((p, i) => `${(34 + (i / (pts.length - 1)) * (w - 50)).toFixed(1)},${(h - 20 - (Number(p.vmg || 0) / maxV) * (h - 36)).toFixed(1)}`).join(" ");
    const hLine = pts.map((p, i) => `${(34 + (i / (pts.length - 1)) * (w - 50)).toFixed(1)},${(h - 20 - (Number(p.heel || 0) / maxH) * (h - 36)).toFixed(1)}`).join(" ");
    return `<svg width="100%" viewBox="0 0 ${w} ${h}" style="background:#020617;border:1px solid #1e293b;border-radius:8px;margin:6px 0;"><line x1="34" y1="${h - 20}" x2="${w - 16}" y2="${h - 20}" stroke="#334155"/><polyline fill="none" stroke="#4ade80" stroke-width="2.2" points="${vLine}"/><polyline fill="none" stroke="#f59e0b" stroke-width="2" stroke-dasharray="4,3" points="${hLine}"/><text x="38" y="13" fill="#4ade80" font-size="10">━━ VMG (уз)</text><text x="128" y="13" fill="#f59e0b" font-size="10">┅┅ Крен (°)</text></svg>`;
}
window._openAthleteEvolution = async function (coachNick, sail, allTime) {
    const box = document.getElementById("tr-evo-panel");
    if (!box) return;
    if (allTime) {
        const df = document.getElementById("tr-evo-from"), dt = document.getElementById("tr-evo-to");
        if (df) df.value = "";
        if (dt) dt.value = "";
    }
    const fVal = document.getElementById("tr-evo-from")?.value || "";
    const tVal = document.getElementById("tr-evo-to")?.value || "";
    const url = `/api/v5/trener_docs/athlete_evolution?coach=${encodeURIComponent(coachNick || "Ebobo")}&sail=${encodeURIComponent(sail)}&date_from=${encodeURIComponent(fVal)}&date_to=${encodeURIComponent(tVal)}`;
    const r = await (await fetch(url)).json();
    window._lastEvoData = r;
    const rows = (r.points || []).map(pt => `<div style="padding:3px 6px;border-bottom:1px solid #1e293b;"><b>${pt.ts}</b> · VMG: <b style="color:#4ade80;">${pt.vmg} уз</b> · Крен: <b style="color:#fde047;">${pt.heel}°</b> · ${pt.verdict}<div style="color:#93c5fd;font-size:10.5px;">${pt.smart}</div></div>`).join("");
    box.innerHTML = `<div class="rrs-box" style="margin-top:8px;border-left:3px solid #38bdf8;"><div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:6px;"><b>📊 Эволюция: ${r.sail_number || sail}</b><span style="color:#94a3b8;">Срезов: ${r.count || 0} · ΔVMG: ${Number(r.delta_vmg_period || 0) >= 0 ? "+" : ""}${Number(r.delta_vmg_period || 0)} уз · ΔКрен: ${Number(r.delta_heel_period || 0) >= 0 ? "+" : ""}${Number(r.delta_heel_period || 0)}°</span><input id="tr-evo-from" type="date" class="dark-input" style="font-size:10.5px;" value="${fVal}"><input id="tr-evo-to" type="date" class="dark-input" style="font-size:10.5px;" value="${tVal}"><button class="btn btn-primary btn-xs" onclick="window._openAthleteEvolution('${coachNick || "Ebobo"}','${r.sail_number}',false)">По датам</button><button class="btn btn-dark btn-xs" onclick="window._openAthleteEvolution('${coachNick || "Ebobo"}','${r.sail_number}',true)">Весь период</button><button class="btn btn-green btn-xs" onclick="window._printAthleteEvolution()">🖨 Отчёт (.html)</button></div>${buildEvolutionSvg(r.points || [])}<div style="max-height:150px;overflow-y:auto;">${rows || "Нет срезов за выбранный период."}</div></div>`;
};

function buildHeelCurveSvg(list) {
    const withPts = (list || []).filter(c => Array.isArray(c.heel_series) && c.heel_series.length > 1);
    if (!withPts.length) return "";
    const cols = ["#22c55e", "#38bdf8", "#f59e0b", "#ec4899", "#a855f7"];
    const w = 680, h = 110, maxH = 18.0;
    const lines = withPts.map((c, idx) => {
        const arr = c.heel_series;
        const pts = arr.map((v, i) => `${(32 + (i / Math.max(1, arr.length - 1)) * (w - 48)).toFixed(1)},${(h - 18 - (Math.min(maxH, Number(v || 0)) / maxH) * (h - 34)).toFixed(1)}`).join(" ");
        return `<polyline fill="none" stroke="${cols[idx % cols.length]}" stroke-width="2" points="${pts}"/><text x="${36 + idx * 95}" y="12" fill="${cols[idx % cols.length]}" font-size="10">━ ${c.sail_number}</text>`;
    }).join("");
    return `<svg width="100%" viewBox="0 0 ${w} ${h}" style="background:#020617;border:1px solid #1e293b;border-radius:8px;margin-bottom:8px;"><line x1="32" y1="${h - 18}" x2="${w - 16}" y2="${h - 18}" stroke="#334155"/>${lines}</svg>`;
}

function buildCompareSvg(list) {
    if (!list || !list.length) return "";
    const w = 680, rowH = 38, h = 34 + list.length * rowH;
    const maxV = Math.max(5.5, ...list.map(x => Number(x.avg_sog_kts || 0)));
    const maxH = Math.max(22.0, ...list.map(x => Number(x.avg_heel_deg || 0)));
    const bars = list.map((c, i) => {
        const y = 26 + i * rowH;
        const vw = Math.round((Number(c.avg_sog_kts || 0) / maxV) * 230);
        const hw = Math.round((Number(c.avg_heel_deg || 0) / maxH) * 230);
        return `<text x="6" y="${y + 16}" fill="#f8fafc" font-size="11" font-weight="bold">${c.sail_number}</text>` +
            `<rect x="86" y="${y + 4}" width="${vw}" height="10" rx="3" fill="#22c55e"/><text x="${92 + vw}" y="${y + 13}" fill="#86efac" font-size="10">${c.avg_sog_kts} уз</text>` +
            `<rect x="86" y="${y + 18}" width="${hw}" height="10" rx="3" fill="#f59e0b"/><text x="${92 + hw}" y="${y + 27}" fill="#fde68a" font-size="10">${c.avg_heel_deg}°</text>`;
    }).join("");
    return `<svg width="100%" viewBox="0 0 ${w} ${h}" style="background:#020617;border:1px solid #1e293b;border-radius:8px;margin-bottom:8px;"><text x="86" y="15" fill="#86efac" font-size="10">■ Ср. скорость (SOG, уз)</text><text x="270" y="15" fill="#fde68a" font-size="10">■ Ср. крен (°)</text>${bars}</svg>`;
}

(function () {
    function injectCabinetBtn() { return;
        const tabs = document.getElementById("v5-modal-tabs");
        if (!tabs || !tabs.textContent.includes("ТРЕНЕРСКАЯ") || document.getElementById("ct-cab")) return;
        const b = document.createElement("button");
        b.id = "ct-cab"; b.className = "btn btn-green btn-sm"; b.textContent = "🗂 Кабинет Тренера";
        b.onclick = () => window.openTrenerCabinet(window._activeCoachNick || "Ebobo");
        tabs.appendChild(b);
    }
    window.openTrenerCabinet = async function (coachNick) {
        const body = document.getElementById("v5-modal-body");
        if (!body) return;
        const data = await (await fetch("/api/v5/trener_docs/roster?coach=" + encodeURIComponent(coachNick || "Ebobo"))).json();
        const rows = (data.athletes || []).map(a => `<tr><td><input type="checkbox" class="tr-cmp-chk" value="${a.sail_number}" ${["RUS 101","RUS 102"].includes(a.sail_number) ? "checked" : ""}></td><td><b>${a.sail_number}</b></td><td title="${(data.stats_map && data.stats_map[a.sail_number]) || 'Нет завершённых гонок'}" style="cursor:help;text-decoration:underline dotted #38bdf8;">${a.full_name}</td><td>${a.boat_class || 'Оптимист'}</td><td>${a.group}</td><td>${a.age} лет</td><td><b>${a.weight_kg} кг</b></td><td>${_renderSkillCell(data.skills_map && data.skills_map[a.sail_number])}</td><td style='font-size:11px;color:#cbd5e1;'>${a.hull_no || '?'} ? ${a.sail_set || '—'} ? ${a.mast_rake_cm || 279} ?? ? —: ${a.sprit_tension || '—'}${a.rig_notes ? ' ? <span style="color:#fbbf24;">' + a.rig_notes + '</span>' : ''}</td><td>${a.team} (${a.city}, ${a.region})</td></tr>`).join("");
        body.innerHTML = `<div class="panel-section"><h3>🗂 Кабинет Тренера: ${data.coach?.nick || "Ebobo"} · ${data.coach?.team || "Неутомимые"} (г. ${data.coach?.city || "Далекий"}, ${data.coach?.region || "УРФО"})</h3><div style="font-size:11px;color:#94a3b8;margin-bottom:8px;">Папка хранения: <code>${data.dir}</code></div><div style="margin-bottom:8px;display:flex;gap:8px;"><button class="btn btn-primary btn-sm" id="tr-cmp-run">📊 Сравнить выбранных (1 / 2+ яхт)</button> <select id="tr-plan-mode" class="dark-input" style="font-size:12px;"><option value="auto">Авто-подбор по метрикам</option><option value="gusts">Порывы ±15% и откренивание</option><option value="tacks">Оверштаг и Tack Loss</option><option value="vmg">VMG и заходы ветра</option></select> <button class="btn btn-green btn-sm" id="tr-plan-run">📝 Сформировать план тренировки</button> <button class="btn btn-dark btn-sm" id="tr-plan-export">🖨 Экспорт плана (.html / печать)</button></div><div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:8px 0;padding:8px;background:#020617;border:1px solid #1e293b;border-radius:8px;">
                <input id="tr-edit-sail" class="dark-input" value="RUS 101" style="width:92px;font-size:11px;" placeholder="Парус">
                <input id="tr-edit-name" class="dark-input" value="Гонщик-101" style="width:125px;font-size:11px;" placeholder="Спортсмен">
                <input id="tr-edit-group" class="dark-input" value="ГНП-1" style="width:82px;font-size:11px;" placeholder="Группа">
                <input id="tr-edit-age" type="number" class="dark-input" value="9" style="width:62px;font-size:11px;" placeholder="Возраст">
                <input id="tr-edit-wt" type="number" step="0.1" class="dark-input" value="20.0" style="width:70px;font-size:11px;" placeholder="Вес кг">
                <input id="tr-edit-hull" class="dark-input" value="HULL-101" style="width:88px;font-size:11px;" placeholder="— ?"> <select id="tr-edit-sailset" class="dark-input" style="width:118px;font-size:11px;"><option value="—">—: —</option><option value="—">—: —</option></select> <input id="tr-edit-rake" type="number" step="0.5" class="dark-input" value="279" style="width:68px;font-size:11px;" placeholder="— ??"> <input id="tr-edit-sprit" class="dark-input" value="—" style="width:92px;font-size:11px;" placeholder="—"> <input id="tr-edit-rignote" class="dark-input" value="" style="width:170px;font-size:11px;" placeholder="(—, —, —)"> <button class="btn btn-green btn-xs" id="tr-edit-save">💾 Сохранить карточку</button><button class="btn btn-blue btn-xs" id="tr-lvl-up">⬆ Ур.+1</button><button class="btn btn-dark btn-xs" id="tr-lvl-reset">↺ Сброс Ур.1</button>
            </div><table class="sr-table"><thead><tr><th>Выбор</th><th>Парус</th><th>Спортсмен</th><th>Класс</th><th>Группа</th><th>Возраст</th><th>Вес</th><th>Команда</th></tr></thead><tbody>${rows}</tbody></table><div id="tr-cmp-out" style="margin-top:10px;"></div><div id="tr-plans-hist" style="margin-top:8px;font-size:11px;"></div><div id="tr-jrn-box" style="margin-top:12px;padding-top:10px;border-top:1px solid #1e293b;"><div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:6px;"><b style="color:#4ade80;font-size:12px;">📈 Журнал эффективности разборов и «Умное толкование» (Ebobo)</b><input id="tr-jrn-note" class="dark-input" placeholder="Пометка тренера к серии гонок..." style="font-size:11px;min-width:210px;"><select id="tr-jrn-cls" class="dark-input" style="font-size:11px;"><option value="ALL">Все классы</option><option value="Оптимист">Оптимист</option><option value="Луч">Луч</option></select><button class="btn btn-green btn-xs" id="tr-jrn-save">📌 Зафиксировать срез</button><button class="btn btn-blue btn-xs" id="tr-grp-print">🖨 Сводный отчёт группы (.html)</button></div><div id="tr-jrn-list" style="max-height:200px;overflow-y:auto;font-size:11px;"></div><div id="tr-evo-panel"></div></div><div id="tr-kb-box" style="margin-top:12px;padding-top:10px;border-top:1px solid #1e293b;">
                <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:6px;">
                    <b style="color:#38bdf8;font-size:12px;">📚 База знаний (Documents · Спецификации · SailingRaces)</b>
                    <input id="tr-kb-q" class="dark-input" placeholder="Поиск по названию или теме..." style="font-size:11px;min-width:190px;">
                    <select id="tr-kb-cat" class="dark-input" style="font-size:11px;"><option value="all">Все разделы</option><option value="docs_pdf">Documents (PDF/DOC/XLSX)</option><option value="specs">Спецификации и ESP32</option><option value="sailing_races">Бланки SailingRaces</option></select>
                    <button class="btn btn-dark btn-xs" id="tr-kb-find">Найти</button><button class="btn btn-blue btn-xs" id="tr-rb-btn">Справочники rules_base (JSON)</button>
                </div>
                <div id="tr-kb-list" style="max-height:170px;overflow-y:auto;font-size:11px;"></div>
            </div></div>`;
        window._lastTrenerPlan = null;
        document.getElementById("tr-plan-export").onclick = () => {
            const p = window._lastTrenerPlan;
            if (!p) { alert("Сначала нажмите «Сформировать план тренировки»"); return; }
            const html = `<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><title>План ${p.coach}</title><style>body{font-family:Arial,sans-serif;max-width:820px;margin:24px auto;color:#0f172a;line-height:1.5}</style></head><body><h2>План тренировки — ${p.coach} (${p.created_at})</h2><p><b>Яхты:</b> ${(p.sails || []).join(", ")} · <b>Ветер:</b> ${p.rig?.tws_live || 12} уз</p><p><b>North Sails 2026:</b> рейк мачты 277–283 см (гладкая 277/279/281, волна 278/280/282, толчея 279–280/281–282/283); сезинги (мм): слабый 3-2-2-2-1-1-2-3, средний 0-2-2-2-3-3-2-1, сильный 0-2-2-2-4-4-2-0, гик 3–5 мм.</p><ul>${(p.per_boat || []).map(x => `<li>${x}</li>`).join("")}</ul><script>window.print();</script></body></html>`;
            const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([html], { type: "text/html;charset=utf-8" })); a.download = `Trener_Plan_${Date.now()}.html`; a.click();
        };
        document.getElementById("tr-plan-run").onclick = async () => {
            const sails = Array.from(document.querySelectorAll(".tr-cmp-chk:checked")).map(x => x.value);
            const r = await (await fetch("/api/v5/trener_docs/plan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ coach: coachNick || "Ebobo", sails, mode: document.getElementById('tr-plan-mode')?.value || 'auto' }) })).json();
            window._lastTrenerPlan = r.plan;
            document.getElementById("tr-cmp-out").innerHTML = `<div class="rrs-box" style="border-left:3px solid #22c55e;"><b>План сохранён (${r.file}) · ${r.plan.sails.join(", ")}</b><br>Рангоут: шпринт — ${r.plan.rig?.sprit || '-'} · оттяжка — ${r.plan.rig?.vang || '-'}<br>North Sails 2026: рейк <b>277–283 см</b> (гладкая: ${r.plan.rig?.north_sails_2026?.mast_rake_cm?.light_flat || 277}/${r.plan.rig?.north_sails_2026?.mast_rake_cm?.medium_flat || 279}/${r.plan.rig?.north_sails_2026?.mast_rake_cm?.strong_flat || 281} см) · сезинги сверху вниз: <b>${r.plan.rig?.north_sails_2026?.sail_ties_mm_top_down?.medium || '0-2-2-2-3-3-2-1'} мм</b> (гик ${r.plan.rig?.north_sails_2026?.sail_ties_mm_top_down?.boom_mm || '3-5'} мм)<br>${(r.plan.per_boat || []).join('<br>')}</div>`;
        };
        const loadKb = async () => {
            const q = encodeURIComponent(document.getElementById("tr-kb-q")?.value || "");
            const cat = encodeURIComponent(document.getElementById("tr-kb-cat")?.value || "all");
            const r = await (await fetch(`/api/v5/trener_docs/kb_search?q=${q}&category=${cat}`)).json();
            document.getElementById("tr-kb-list").innerHTML = `<div style="color:#94a3b8;margin-bottom:4px;">Найдено источников: <b>${r.total || 0}</b></div>` + (r.items || []).map(x => `<div style="padding:4px 6px;border-bottom:1px solid #1e293b;"><b style="color:#e2e8f0;">${x.source}</b> <span style="color:#64748b;">(${x.size_kb} КБ)</span>${x.headings.length ? `<div style="color:#93c5fd;">${x.headings.slice(0, 2).join(" · ")}</div>` : ""}</div>`).join("");
        };
        document.getElementById("tr-kb-find").onclick = loadKb;
        loadKb();
        const loadJournal = async () => {
            const box = document.getElementById("tr-jrn-list");
            if (!box) return;
            const j = await (await fetch(`/api/v5/trener_docs/debrief_journal?coach=${encodeURIComponent(coachNick || "Ebobo")}&boat_class=${encodeURIComponent(document.getElementById('tr-jrn-cls')?.value || 'ALL')}`)).json();
            const trRows = (j.trends || []).map(t => `<div style="padding:5px 7px;border-bottom:1px solid #1e293b;cursor:pointer;" title="Нажмите для просмотра эволюции и прогресса по датам" onclick="window._openAthleteEvolution('${coachNick || "Ebobo"}','${t.sail_number}',false)"><b style="color:#38bdf8;text-decoration:underline;">${t.sail_number}</b> (${t.athlete}) · <b style="color:#a78bfa;">Ур.${t.level || 1} (${t.xp || 0} XP)</b> · План: <code>${t.plan_file || 'auto'}</code> · Гонок: ${t.races} · ΔVMG: <b style="color:${t.delta_vmg >= 0 ? "#4ade80" : "#f87171"};">${t.delta_vmg >= 0 ? "+" : ""}${t.delta_vmg} уз</b> · <b style="color:#fde047;">${t.verdict}</b><div style="color:#93c5fd;">🧠 ${t.smart_interpretation}</div></div>`).join("");
            box.innerHTML = `<div style="color:#94a3b8;margin-bottom:4px;">Записей в журнале: <b>${j.entries_count || 0}</b> · Файл: <code>${j.journal_file || ""}</code></div>` + (trRows || "Накопление данных гонок...");
        };
        document.getElementById("tr-jrn-save").onclick = async () => {
            await fetch("/api/v5/trener_docs/debrief_journal", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ coach: coachNick || "Ebobo", note: document.getElementById("tr-jrn-note")?.value || "" }) });
            loadJournal();
        };
        document.getElementById('tr-jrn-cls').onchange = loadJournal;
        document.getElementById('tr-grp-print').onclick = async () => {
            const cls = document.getElementById('tr-jrn-cls')?.value || 'ALL';
            const j = await (await fetch(`/api/v5/trener_docs/debrief_journal?coach=${encodeURIComponent(coachNick || 'Ebobo')}&boat_class=${encodeURIComponent(cls)}`)).json();
            const rows = (j.trends || []).map((t, i) => `<tr><td>${i + 1}</td><td><b>${t.sail_number}</b></td><td>${t.athlete}</td><td>${t.boat_class || 'Оптимист'}</td><td>${t.races}</td><td>${t.vmg_last} уз (${t.delta_vmg >= 0 ? '+' : ''}${t.delta_vmg})</td><td>${t.heel_last}°</td><td>${t.verdict}</td><td>${t.smart_interpretation}</td></tr>`).join('');
            const html = `<!DOCTYPE html><html lang='ru'><head><meta charset='utf-8'><title>Сводный отчёт ${coachNick || 'Ebobo'}</title><style>body{font-family:Arial,sans-serif;margin:20px;color:#0f172a}table{border-collapse:collapse;width:100%;font-size:11.5px}th,td{border:1px solid #334155;padding:4px 6px}th{background:#f1f5f9}</style></head><body><h2>Сводный отчёт группы тренера ${coachNick || 'Ebobo'} (класс: ${cls})</h2><table><thead><tr><th>№</th><th>Парус</th><th>Спортсмен</th><th>Класс</th><th>Гонок</th><th>VMG (Δ)</th><th>Крен</th><th>Оценка</th><th>Умное толкование</th></tr></thead><tbody>${rows}</tbody></table><script>window.print();</script></body></html>`;
            const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([html], { type: 'text/html;charset=utf-8' })); a.download = `Group_Report_${coachNick || 'Ebobo'}_${Date.now()}.html`; a.click();
        };
        loadJournal();
        const loadSavedPlans = async () => {
            const box = document.getElementById("tr-plans-hist");
            if (!box) return;
            const r = await (await fetch(`/api/v5/trener_docs/plans?coach=${encodeURIComponent(coachNick || "Ebobo")}`)).json();
            window._savedPlansMap = {};
            (r.plans || []).forEach(it => { window._savedPlansMap[it.file] = it.plan; });
            box.innerHTML = (r.plans || []).length ? `<div style="color:#94a3b8;margin-bottom:4px;">Сохранённые планы (<b>${r.plans.length}</b>):</div>` + r.plans.map(it => `<button class="btn btn-dark btn-xs" style="margin:2px 4px 2px 0;" onclick="const p=window._savedPlansMap['${it.file}'];if(p){window._lastTrenerPlan=p;document.getElementById('tr-cmp-out').innerHTML='<div class=rrs-box><b>План ${it.file} ('+(p.created_at||'')+')</b><br>'+(p.per_boat||[]).join('<br>')+'</div>';}">📄 ${it.file}</button>`).join("") : "";
        };
        loadSavedPlans();
        document.getElementById("tr-rb-btn").onclick = async () => {
            const q = encodeURIComponent(document.getElementById("tr-kb-q")?.value || "");
            const r = await (await fetch(`/api/v5/trener_docs/rules_base?q=${q}`)).json();
            document.getElementById("tr-kb-list").innerHTML = `<div style="color:#38bdf8;margin-bottom:4px;">Справочников rules_base: <b>${r.count || 0}</b></div>` + (r.items || []).map(x => `<div style="padding:4px 6px;border-bottom:1px solid #1e293b;"><b style="color:#f8fafc;">${x.file}</b> <span style="color:#64748b;">(${x.size_kb} КБ)</span><div style="color:#93c5fd;">${x.title} · [${x.keys}]</div></div>`).join("");
        };
        const chgLvl = async (op) => {
            const sail = document.getElementById("tr-edit-sail")?.value || "RUS 101";
            await fetch("/api/v5/trener_docs/athlete_level", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ coach: coachNick || "Ebobo", sail_number: sail, op }) });
            loadJournal();
        };
        document.getElementById("tr-lvl-up").onclick = () => chgLvl("up");
        document.getElementById("tr-lvl-reset").onclick = () => chgLvl("reset");
        document.getElementById("tr-edit-save").onclick = async () => {
            const body = { coach: coachNick || "Ebobo", sail_number: document.getElementById("tr-edit-sail").value, full_name: document.getElementById("tr-edit-name").value, boat_class: (document.getElementById("tr-edit-cls") && document.getElementById("tr-edit-cls").value) || "—", group: document.getElementById("tr-edit-group").value, age: Number(document.getElementById("tr-edit-age").value || 10), weight_kg: Number(document.getElementById("tr-edit-wt").value || 30), hull_no: (document.getElementById("tr-edit-hull") || {}).value || "", sail_set: (document.getElementById("tr-edit-sailset") || {}).value || "—", mast_rake_cm: Number((document.getElementById("tr-edit-rake") || {}).value || 279), sprit_tension: (document.getElementById("tr-edit-sprit") || {}).value || "—", rig_notes: (document.getElementById("tr-edit-rignote") || {}).value || "" };
            await fetch("/api/v5/trener_docs/athlete", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
            window.openTrenerCabinet(coachNick || "Ebobo");
        };
        document.getElementById("tr-cmp-run").onclick = async () => {
            const sails = Array.from(document.querySelectorAll(".tr-cmp-chk:checked")).map(x => x.value).join(",");
            const cmp = await (await fetch(`/api/v5/trener_docs/compare?coach=${encodeURIComponent(coachNick || "Ebobo")}&sails=${encodeURIComponent(sails || "RUS 101")}`)).json();
            document.getElementById("tr-cmp-out").innerHTML = buildCompareSvg(cmp.comparison || []) + buildHeelCurveSvg(cmp.comparison || []) + (cmp.comparison || []).map(c => `<div class="rrs-box" style="margin-bottom:6px;"><b>${c.sail_number}</b> · Гонок: ${c.races} · Ср. SOG: <b>${c.avg_sog_kts} уз</b> · Ср. крен: <b>${c.avg_heel_deg}°</b><br><div style="color:#a7f3d0;font-size:11px;">${c.phases ? `${c.phases.start_60s} · ${c.phases.upwind} · ${c.phases.rounding_3loa}` : ""}</div><span style="color:#38bdf8;">${c.advice}</span></div>`).join("");
        };
    };
    setInterval(() => {
        injectCabinetBtn();

    }, 500);
})();


window.renderH5000CoachWorkbench = async function (hostEl) {
  if (!hostEl) return;
  var box = document.getElementById("tc-h5000-workbench");
  if (!box) {
    box = document.createElement("div");
    box.id = "tc-h5000-workbench";
    box.style.cssText = "margin:8px 0;padding:10px;background:#070c16;border:1px solid #38bdf8;border-radius:6px;font-size:12px;color:#e5edf5;";
    hostEl.prepend(box);
  }
  box.textContent = "Загрузка H5000-аналитики (20 каналов + перекос линии + дрейф)...";
  try {
    var r = await fetch("/api/v5/coach/group_debrief");
    var data = await r.json();
    var rows = Array.isArray(data) ? data : (data.logs || data.rows || data.items || []);
    var bySail = {};
    rows.forEach(function (row) {
      if (row && row.sail_number && !bySail[row.sail_number]) bySail[row.sail_number] = row;
    });
    var sails = Object.keys(bySail).sort();
    var trs = sails.map(function (s) {
      var d = bySail[s];
      var heel = Number(d.avg_heel || 0);
      var hStd = Number(d.heel_std || 0);
      var lw = Number(d.leeway_deg != null ? d.leeway_deg : (d.leeway || 0));
      var loss = Number(d.avg_tack_loss_m || 0);
      var bias = Number(d.bias_deg || 0);
      var sf = Number(d.start_frac != null ? d.start_frac : 0.5);
      var hCol = (heel >= 8 && heel <= 12 && hStd <= 2.5) ? "#4ade80" : (heel > 12.5 ? "#f87171" : "#fbbf24");
      return "<tr>" +
        "<td style='padding:4px 6px;border-bottom:1px solid #1e293b;'><b>" + s + "</b></td>" +
        "<td style='padding:4px 6px;border-bottom:1px solid #1e293b;'>" + Number(d.avg_sog || 0).toFixed(2) + " / <b>" + Number(d.avg_vmg || 0).toFixed(2) + "</b></td>" +
        "<td style='padding:4px 6px;border-bottom:1px solid #1e293b;color:" + hCol + ";'>" + heel.toFixed(1) + "° (±" + hStd.toFixed(2) + ")</td>" +
        "<td style='padding:4px 6px;border-bottom:1px solid #1e293b;'>" + Number(d.tws || 0).toFixed(1) + " уз / " + Number(d.twa || 0).toFixed(0) + "°</td>" +
        "<td style='padding:4px 6px;border-bottom:1px solid #1e293b;'>" + lw.toFixed(1) + "°</td>" +
        "<td style='padding:4px 6px;border-bottom:1px solid #1e293b;'>-" + loss.toFixed(2) + " м</td>" +
        "<td style='padding:4px 6px;border-bottom:1px solid #1e293b;'>" + bias.toFixed(1) + "° / " + sf.toFixed(2) + "</td>" +
        "</tr>";
    }).join("");
    box.innerHTML =
      "<div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;gap:8px;flex-wrap:wrap;'>" +
      "<b>Кабинет Тренера H5000 (Ebobo · " + sails.length + " лодок)</b>" +
      "<div style='display:flex;gap:6px;'>" +
      "<button type='button' class='btn btn-xs btn-success' onclick='window.openCoachDebriefCabinet && window.openCoachDebriefCabinet()'>Графики и Лист А4</button>" +
      "<button type='button' class='btn btn-xs btn-secondary' onclick='window.renderH5000CoachWorkbench(this.closest(\"#tc-h5000-workbench\").parentElement)'>Обновить</button>" +
      "</div></div>" +
      "<div style='overflow-x:auto;'><table style='width:100%;border-collapse:collapse;font-size:11.5px;'>" +
      "<tr style='color:#94a3b8;text-align:left;'><th>Парус</th><th>SOG / VMG</th><th>Крен (±σ)</th><th>TWS / TWA</th><th>Дрейф</th><th>Поворот</th><th>Bias / Старт</th></tr>" +
      (trs || "<tr><td colspan='7'>Нет строк в group_debrief</td></tr>") +
      "</table></div>";
  } catch (e) {
    box.textContent = "Ошибка H5000-сводки: " + e.message;
  }
};
(function () {
  var origOpen = window.openTrenerCabinet;
  if (typeof origOpen === "function" && !origOpen._h5000Wrapped) {
    var wrapped = function () {
      var res = origOpen.apply(this, arguments);
      setTimeout(function () {
        var host = document.getElementById("v5-modal-body") || document.querySelector("[id*='trener']");
        if (host) window.renderH5000CoachWorkbench(host);
      }, 350);
      return res;
    };
    wrapped._h5000Wrapped = true;
    window.openTrenerCabinet = wrapped;
  }
})();
