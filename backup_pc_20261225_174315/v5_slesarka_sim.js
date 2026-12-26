(function () {
    window._tunRefresh = async function () {
        const d = await (await fetch("/api/v5/tunnel/status", { cache: "no-store" })).json();
        const el = document.getElementById("sl-tun-host");
        if (el) el.value = d.host || "";
        const st = document.getElementById("sl-tun-st");
        if (st) { st.style.color = d.running && d.host ? "#22c55e" : "#94a3b8"; st.textContent = d.running && d.host ? " " : " СТ"; }
    };
    window._tunStart = async function () {
        const st = document.getElementById("sl-tun-st");
        if (st) { st.style.color = "#fde047"; st.textContent = " УС..."; }
        await fetch("/api/v5/tunnel/start", { method: "POST" });
        window._tunRefresh();
    };
    window._tunCopy = async function () {
        const v = document.getElementById("sl-tun-host")?.value || "";
        if (!v) return;
        await navigator.clipboard.writeText(v);
        const btn = document.getElementById("sl-tun-copy-btn");
        if (btn) { btn.textContent = " Скопировано"; setTimeout(() => { btn.textContent = " опировать"; }, 1800); }
    };
    window._saveWindCfg = async function () {
        const g = Number(document.getElementById("sc-gust")?.value ?? 15);
        const sh = Number(document.getElementById("sc-shift")?.value ?? 6.5);
        await fetch("/api/race/command", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ action: "UPDATE_WIND_CONFIG", value: { gust_pct: g, shift_deg: sh } }) });
    };
    window._simAction = async function (action) {
        const prof = document.getElementById("sim-prof-sel")?.value || "Simulation_1";
        if (document.getElementById("sc-cls")) {
            await fetch("/api/v5/sim/config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ boat_class: document.getElementById("sc-cls").value, boats_count: Number(document.getElementById("sc-cnt").value || 10), races_count: Number(document.getElementById("sc-rcnt").value || 5), prep_flag: document.getElementById("sc-flg").value, age_min: Number(document.getElementById("sc-amin").value || 9), age_max: Number(document.getElementById("sc-amax").value || 14), coach: document.getElementById("sc-coach").value }) });
        }
        const r = await (await fetch("/api/v5/sim/select_and_run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ profile: prof, action }) })).json();
        const lbl = document.getElementById("sim-st-lbl");
        if (lbl) lbl.textContent = r.running ? `● АКТИВЕН: ${r.active}` : "○ ОСТАНОВЛЕН";
    };
    window.openSlesarka = function () {
        const ws = document.getElementById("v5-workspace-modal"); if (ws) ws.classList.add("hidden");
        const ov = document.getElementById("v5-modal-overlay"), tabs = document.getElementById("v5-modal-tabs"), body = document.getElementById("v5-modal-body");
        if (!ov || !tabs || !body) return;
        ov.classList.remove("hidden"); ov.style.display = "flex";
        tabs.innerHTML = '<strong style="color:#f59e0b;margin-right:8px;">🔧 СЛЕСАРКА</strong><button class="btn btn-blue btn-sm" id="sl-t-sim">⚡ Симулятор и Флот</button><button class="btn btn-dark btn-sm" id="sl-t-17">📟 17 приборов</button><button class="btn btn-dark btn-sm" id="sl-t-pins">⚙️ Состав бригады</button><button class="btn btn-dark btn-sm" id="sl-t-db">🗄️ БД и Бэкапы</button><button class="btn btn-green btn-sm" id="sl-t-smoke">🩺 Автопроверка вкладок</button>';
        document.getElementById("sl-t-sim").onclick = async () => {
            const [d, cf] = await Promise.all([fetch("/api/v5/sim/profiles", { cache: "no-store" }).then(r => r.json()), fetch("/api/v5/sim/config", { cache: "no-store" }).then(r => r.json())]);
            const c = cf.config || {};
            const pOpts = (d.profiles || ["Simulation_1"]).map(p => `<option value="${p}" ${p === d.active ? "selected" : ""}>${p}</option>`).join("");
            const cOpts = (cf.classes || ["Оптимист"]).map(x => `<option ${x === c.boat_class ? "selected" : ""}>${x}</option>`).join("");
            const fOpts = (cf.flags || ["P"]).map(x => `<option ${x === c.prep_flag ? "selected" : ""}>${x}</option>`).join("");
            const tOpts = (cf.coaches || ["Ebobo"]).map(x => `<option ${x === c.coach ? "selected" : ""}>${x}</option>`).join("");
            body.innerHTML = `<div class="panel-section"><div style="display:flex;justify-content:space-between;margin-bottom:8px;"><h3>⚡ Профиль симуляции, флота и правил ППГ-25</h3><span id="sim-st-lbl" style="color:${d.running ? "#22c55e" : "#94a3b8"};font-weight:700;">${d.running ? "● АКТИВЕН: " + d.active : "○ ОСТАНОВЛЕН"}</span></div><div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:10px;"><label>Профиль<br><select id="sim-prof-sel" class="dark-input">${pOpts}</select></label><label>Класс яхт<br><select id="sc-cls" class="dark-input">${cOpts}</select></label><label>Яхт в классе<br><input id="sc-cnt" type="number" min="2" max="30" class="dark-input" value="${c.boats_count || 10}"></label><label>Гонок в серии<br><input id="sc-rcnt" type="number" min="1" max="15" class="dark-input" value="${c.races_count || 5}"></label><label>Флаг ППГ-25<br><select id="sc-flg" class="dark-input">${fOpts}</select></label><label>Возраст от<br><input id="sc-amin" type="number" min="7" max="75" class="dark-input" value="${c.age_min || 9}"></label><label>Возраст до<br><input id="sc-amax" type="number" min="8" max="80" class="dark-input" value="${c.age_max || 14}"></label><label>Тренер<br><select id="sc-coach" class="dark-input">${tOpts}</select></label></div><div style="display:flex;gap:14px;align-items:center;margin-bottom:10px;font-size:12px;"><label style="flex:1;">Порывы ветра: <b id="sc-gust-l">15%</b><input id="sc-gust" type="range" min="0" max="40" step="1" value="15" style="width:100%;" oninput="document.getElementById('sc-gust-l').textContent=this.value+'%';window._saveWindCfg()"></label><label style="flex:1;">Амплитуда заходов: <b id="sc-shift-l">6.5°</b><input id="sc-shift" type="range" min="0" max="25" step="0.5" value="6.5" style="width:100%;" oninput="document.getElementById('sc-shift-l').textContent=this.value+'°';window._saveWindCfg()"></label></div><div id='sl-ui-theme-box' style='display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:10px;padding:8px;background:#090d16;border:1px solid #1e293b;border-radius:3px;'><span style='font-size:12px;'>Применить вид:</span><select id='sl-ui-preset' class='dark-input' style='max-width:170px;'><option value='sharp'>Резкий прибор (500/600)</option><option value='bold'>Крупный палубный (700)</option><option value='compact'>Компактный (11px)</option></select><input id='sl-ui-size' type='number' min='10' max='16' value='12' class='dark-input' style='width:58px;' title='px'><select id='sl-ui-wt' class='dark-input' style='width:78px;' title='—'><option value='500'>500</option><option value='600' selected>600</option><option value='700'>700</option></select><input id='sl-ui-rad' type='number' min='0' max='10' value='3' class='dark-input' style='width:54px;' title='px'><button class='btn btn-primary btn-xs' onclick='window._applySlTheme()'>Применить вид</button></div><div style='display:flex;gap:6px;align-items:center;margin-bottom:10px;padding:8px;background:#090d16;border:1px solid #1e293b;border-radius:6px;'><span style='font-size:12px;'>Tailscale Infinix:</span><input id='sl-tun-host' class='dark-input' style='max-width:210px;' readonly placeholder='100.77.86.38:8000'><span id='sl-tun-st' style='font-size:11px;font-weight:700;'>?</span><button class='btn btn-primary btn-xs' onclick='window._tunStart()'>Обновить</button><button id='sl-tun-copy-btn' class='btn btn-secondary btn-xs' onclick='window._tunCopy()'>Копировать</button></div><button class="btn btn-green btn-sm" onclick="window._simAction('START')">▶ Сохранить и запустить</button> <button class="btn btn-red btn-sm" onclick="window._simAction('STOP')">⏹ Стоп</button></div>`;
        };
        document.getElementById("sl-t-17").onclick = () => { if (window.openSlesarkaGaugesBench) window.openSlesarkaGaugesBench(); };
        document.getElementById("sl-t-pins").onclick = async () => { const d = await (await fetch("/api/v5/slesarka/pins")).json(); body.innerHTML = "<table class='sr-table'><thead><tr><th>Роль</th><th>ФИО</th><th>Категория</th></tr></thead><tbody>" + (d.personal_pins || []).map(p => `<tr><td>${p.role}</td><td>${p.full_name}</td><td>${p.judge_category || "-"}</td></tr>`).join("") + "</tbody></table>"; };
        document.getElementById("sl-t-db").onclick = async () => { const d = await (await fetch("/api/v5/slesarka/backups")).json(); body.innerHTML = "<div class='panel-section'><h3>Снимки БД</h3>" + ((d.backups || []).map(b => `<div>${b.name} (${b.size_kb} КБ)</div>`).join("") || "Нет снимков") + "</div>"; };
        document.getElementById("sl-t-smoke").onclick = async () => { const eps = ["/api/race/state", "/api/v5/docs/audit/1", "/api/v5/sim/profiles", "/api/v5/sim/config", "/api/v5/trener_docs/roster?coach=Ebobo", "/api/v5/trener_docs/plans?coach=Ebobo", "/api/v5/trener_docs/rules_base"]; const out = []; for (const ep of eps) { try { const r = await fetch(ep); out.push(`<tr><td>${ep}</td><td style="color:${r.ok ? "#4ade80" : "#f87171"};font-weight:700;">${r.status}</td></tr>`); } catch (e) { out.push(`<tr><td>${ep}</td><td style="color:#f87171;">ERR</td></tr>`); } } body.innerHTML = `<div class="panel-section"><h3>🩺 Автопроверка</h3><table class="sr-table"><thead><tr><th>Маршрут</th><th>Статус</th></tr></thead><tbody>${out.join("")}</tbody></table></div>`; };
        document.getElementById("sl-t-sim").click(); setTimeout(() => { if (window._tunRefresh) window._tunRefresh(); }, 220); setTimeout(() => { const wc = (window.lastState && window.lastState.race && window.lastState.race.wind_config) || {}; const g = wc.gust_pct ?? 15, sh = wc.shift_deg ?? 6.5; const ge = document.getElementById("sc-gust"), se = document.getElementById("sc-shift"); if (ge) { ge.value = g; document.getElementById("sc-gust-l").textContent = g + "%"; } if (se) { se.value = sh; document.getElementById("sc-shift-l").textContent = sh + "°"; } }, 180);
    };
})();

window.openSlesarkaConsole5 = async function(sec) {
  const active = sec || window._slSec || 'pulse';
  window._slSec = active;
  const body = document.getElementById('v5-modal-body');
  if (!body) return;
  const nav = [
    ['pulse', '1. — ? —'],
    ['theme', '2. — ? —'],
    ['roles', '3. — ? —'],
    ['storage', '4. — ? —'],
    ['diag', '5. — ? —'],
  ].map(([k, lbl]) => `<button class="btn btn-xs ${active === k ? 'btn-primary' : 'btn-secondary'}" style="width:100%;text-align:left;margin-bottom:4px;" onclick="window.openSlesarkaConsole5('${k}')">${lbl}</button>`).join('');
  body.innerHTML = `<div style="display:grid;grid-template-columns:190px 1fr;gap:10px;align-items:start;"><div style="background:#070c16;border:1px solid #334155;border-radius:3px;padding:8px;"><div style="font-size:11px;font-weight:600;color:#7dd3fc;margin-bottom:6px;">Трек устройства ▾—</div>${nav}</div><div id="sl5-pane" style="background:#090f1b;border:1px solid #334155;border-radius:3px;padding:10px;">—...</div></div>`;
  const pane = document.getElementById('sl5-pane');
  if (active === 'pulse') {
    const t0 = performance.now();
    const h = await apiJson('/api/v5/slesarka/health');
    const ping = Math.round(performance.now() - t0);
    const nodes = (h.nodes || []).map(n => `<div style="padding:4px 6px;border-bottom:1px solid #1e293b;display:flex;justify-content:space-between;"><span>${n.name}</span><code>${n.ip}</code></div>`).join('');
    pane.innerHTML = `<h4 style="margin:0 0 8px 0;">1. — — ? Tailscale</h4><div style="margin-bottom:8px;">RTT API: <b>${ping} ??</b> ? PID: <code>${JSON.stringify(h.pids || {})}</code></div>${nodes}<div style="margin-top:8px;display:flex;gap:6px;"><button class="btn btn-primary btn-xs" onclick="navigator.clipboard&&navigator.clipboard.writeText('http://100.77.86.'+'38:8000')">?Применить вид?? Infinix</button><button class="btn btn-secondary btn-xs" onclick="window.openSlesarkaConsole5('pulse')">Трек устройства ▾?</button></div>`;
  } else if (active === 'theme') {
    const cur = (await apiJson('/api/v5/slesarka/ui_theme')).theme || {};
    pane.innerHTML = `<h4 style="margin:0 0 8px 0;">2. — ? (— — — — —)</h4><div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;"><select id="sl5-preset" class="dark-input"><option value="sharp">Резкий прибор (500/600)</option><option value="sun">Трек устройства ▾?? (700)</option><option value="night">— (500)</option></select><input id="sl5-sz" type="number" min="10" max="16" value="${cur.btnSize || 12}" class="dark-input" style="width:60px;"><select id="sl5-wt" class="dark-input" style="width:72px;"><option value="500">500</option><option value="600" selected>600</option><option value="700">700</option></select><input id="sl5-rad" type="number" min="0" max="10" value="${cur.radius || 3}" class="dark-input" style="width:56px;"><button class="btn btn-success btn-xs" onclick="window._sl5SaveTheme()">Применить вид — —</button></div>`;
    window._sl5SaveTheme = async () => {
      const pr = document.getElementById('sl5-preset').value;
      const cfg = { preset: pr, btnSize: Number(document.getElementById('sl5-sz').value || 12), btnWeight: Number(document.getElementById('sl5-wt').value || 600), radius: Number(document.getElementById('sl5-rad').value || 3), padY: pr === 'sun' ? 6 : 4, padX: pr === 'sun' ? 12 : 9, shadow: pr === 'sun' };
      if (window.applyParusTheme) window.applyParusTheme(cfg);
      await apiJson('/api/v5/slesarka/ui_theme', { method: 'POST', body: JSON.stringify(cfg) });
      alert('— — ?? — — — —.');
    };
  } else if (active === 'roles') {
    const pins = (await apiJson('/api/v5/slesarka/pins')).pins || [];
    pane.innerHTML = `<h4 style="margin:0 0 8px 0;">3. — ? (PIN-— —)</h4>` + pins.map(p => `<div style="padding:4px 6px;border-bottom:1px solid #1e293b;display:flex;justify-content:space-between;"><span>${p.role || ''} ? ${p.full_name || ''}</span><code>${p.pin || ''}</code></div>`).join('');
  } else if (active === 'storage') {
    const h = await apiJson('/api/v5/slesarka/health');
    pane.innerHTML = `<h4 style="margin:0 0 8px 0;">4. — ? Infinix</h4><div style="margin-bottom:8px;">— ?? —: <b>${h.disk_free_gb} / ${h.disk_total_gb} ??</b> ? parus.db: <b>${h.db_mb} ??</b> ? WAL: <b>${h.wal_mb} ??</b> ? parus_docs_vault: <b>${h.vault_mb} ??</b></div><div style="display:flex;gap:6px;"><button class="btn btn-success btn-xs" onclick="apiJson('/api/v5/slesarka/backup',{method:'POST'}).then(()=>alert('— ?? —'))">Трек устройства ▾?? ??</button><button class="btn btn-warning btn-xs" onclick="apiJson('/api/v5/slesarka/clean_logs',{method:'POST'}).then(r=>alert('— Применить вид—: '+r.removed))">.bak/.tmp</button><a class="btn btn-primary btn-xs" href="/api/v5/tracks/download" download>Скачать tracks CSV</a><button class="btn btn-danger btn-xs" onclick="(function(){const fn=prompt('— —Применить вид— — — .db ?? backups:');if(!fn)return;apiJson('/api/v5/slesarka/backups/restore',{method:'POST',body:JSON.stringify({name:fn.trim()})}).then(()=>alert('— —'));})()">— ?? (? —)</button></div>`;
  } else {
    const lg = await apiJson('/api/v5/slesarka/logs_tail?target=server&lines=35');
    const au = (await apiJson('/api/v5/slesarka/audit_log')).items || [];
    pane.innerHTML = `<h4 style="margin:0 0 6px 0;">5. — ? — —</h4><pre style="background:#050911;padding:6px;border:1px solid #1e293b;max-height:190px;overflow:auto;font-size:11px;white-space:pre-wrap;">${(lg.lines || []).join('\n') || '— —'}</pre><div style="margin-top:6px;font-size:11px;color:#94a3b8;">Применить видaudit_log: ${au.length}</div>`;
  }
};
if(location.search.includes('safe=1')){if(window.applyParusTheme)window.applyParusTheme({btnSize:12,btnWeight:600,radius:3,padY:4,padX:9,shadow:false});}else{fetch('/api/v5/slesarka/ui_theme').then(r=>r.json()).then(d=>{if(d&&d.theme&&window.applyParusTheme){const t=d.theme;t.btnSize=Math.max(10,Math.min(16,Number(t.btnSize||12)));t.btnWeight=Math.max(400,Math.min(800,Number(t.btnWeight||600)));t.radius=Math.max(0,Math.min(10,Number(t.radius||3)));window.applyParusTheme(t);}}).catch(()=>{});}

window.refreshInfinixHealth = async function() {
  let box = document.getElementById('sl-infinix-monitor');
  if (!box) {
    const anchor = document.getElementById('sl-ui-theme-box') || document.getElementById('v5-modal-body');
    if (!anchor) return;
    box = document.createElement('div');
    box.id = 'sl-infinix-monitor';
    box.style.cssText = 'margin:8px 0;padding:8px 10px;background:#070c16;border:1px solid #38bdf8;border-radius:4px;font-size:12px;color:#e5edf5;';
    anchor.parentNode.insertBefore(box, anchor.nextSibling);
  }
  const t0 = performance.now();
  try {
    const r = await fetch('/api/v5/infinix/health');
    const d = await r.json();
    const rtt = Math.round(performance.now() - t0);
    const warn = (d.python_procs_count !== 2 || d.disk_free_gb < 2.0) ? '#f87171' : '#4ade80';
    box.innerHTML = `<div style='display:flex;flex-wrap:wrap;gap:10px;align-items:center;'>` +
      `<b style='color:${warn};'>Infinix (${d.ts})</b>` +
      `<span>иск свободно: <b>${d.disk_free_gb} / ${d.disk_total_gb} </b> (${d.disk_used_pct}%)</span>` +
      `<span>RAM: <b>${d.ram_avail_mb} / ${d.ram_total_mb} </b></span>` +
      `<span>Load: <b>${(d.load_1_5_15 || []).join(' / ')}</b></span>` +
      `<span>: <b>${d.db_size_mb} </b></span>` +
      `<span>роцессов Python: <b style='color:${warn};'>${d.python_procs_count}</b> (норма: 2)</span>` +
      `<span>RTT: <b>${rtt} мс</b></span>` +
      `<button type='button' class='btn btn-xs btn-warning' onclick='window.dedupeInfinixProcs && window.dedupeInfinixProcs()'>Сбросить дубли</button>` +
      `</div>`;
  } catch (e) {
    box.textContent = 'ет ответа от Infinix: ' + e.message;
  }
};
setInterval(() => { if (document.getElementById('sl-infinix-monitor')) window.refreshInfinixHealth(); }, 5000);

window.ensureInfinixMonitor = function() {
  const anchor = document.getElementById('sl-tun-host') || document.getElementById('sl-ui-theme-box') || document.getElementById('v5-modal-body');
  if (!anchor) return;
  let box = document.getElementById('sl-infinix-monitor');
  if (!box) {
    box = document.createElement('div');
    box.id = 'sl-infinix-monitor';
    box.style.cssText = 'margin:8px 0;padding:8px 10px;background:#070c16;border:1px solid #38bdf8;border-radius:4px;font-size:12px;color:#e5edf5;';
    box.textContent = '???????? ?????????? Infinix...';
    anchor.parentNode.insertBefore(box, anchor.nextSibling);
    if (window.refreshInfinixHealth) window.refreshInfinixHealth();
  }
};
setInterval(function() {
  if (document.getElementById('sl-ui-theme-box') || document.getElementById('sl-t-sim')) {
    window.ensureInfinixMonitor();
  }
}, 1500);

window.dedupeInfinixProcs = async function() {
  try {
    await fetch('/api/v5/infinix/dedupe_procs', { method: 'POST' });
    if (window.refreshInfinixHealth) setTimeout(window.refreshInfinixHealth, 600);
  } catch (_) {}
};

window.ensurePlateCfgBox = function() {
  const host = document.getElementById('sl-infinix-monitor') || document.getElementById('v5-modal-body');
  if (!host || document.getElementById('sl-plate-cfg-box')) return;
  const c = window.getParusPlateCfg ? window.getParusPlateCfg() : { showSail: true, showSpd: true, showAng: true, showDist: false, fontPx: 11, bg: '#070e1c', bd: '#38bdf8', fg: '#f8fafc' };
  const d = document.createElement('div');
  d.id = 'sl-plate-cfg-box';
  d.style.cssText = 'margin:8px 0;padding:8px 10px;background:#090d16;border:1px solid #334155;border-radius:4px;font-size:12px;display:flex;flex-wrap:wrap;gap:8px;align-items:center;';
  d.innerHTML = '<b>Плашка яхты:</b>' +
    `<label><input type='checkbox' id='pl-sail' ${c.showSail ? 'checked' : ''}> Парус</label>` +
    `<label><input type='checkbox' id='pl-spd' ${c.showSpd ? 'checked' : ''}> Скорость</label>` +
    `<label><input type='checkbox' id='pl-ang' ${c.showAng ? 'checked' : ''}> Угол</label>` +
    `<label><input type='checkbox' id='pl-dist' ${c.showDist ? 'checked' : ''}> Дистанция</label>` +
    `<label>Шрифт <input id='pl-font' type='number' min='8' max='18' value='${c.fontPx}' style='width:48px;'></label>` +
    `<label>Фон <input id='pl-bg' type='color' value='${c.bg}'></label>` +
    `<label>Рамка <input id='pl-bd' type='color' value='${c.bd}'></label>` +
    `<label>Текст <input id='pl-fg' type='color' value='${c.fg}'></label>` +
    `<button type='button' class='btn btn-xs btn-primary' onclick='window.savePlateCfgFromSl()'>Применить плашку</button>`;
  host.parentNode.insertBefore(d, host.nextSibling);
};
window.savePlateCfgFromSl = function() {
  if (!window.applyParusPlateCfg) return;
  window.applyParusPlateCfg({
    showSail: document.getElementById('pl-sail').checked,
    showSpd: document.getElementById('pl-spd').checked,
    showAng: document.getElementById('pl-ang').checked,
    showDist: document.getElementById('pl-dist').checked,
    fontPx: Number(document.getElementById('pl-font').value) || 11,
    bg: document.getElementById('pl-bg').value,
    bd: document.getElementById('pl-bd').value,
    fg: document.getElementById('pl-fg').value,
  });
};
setInterval(() => { if (document.getElementById('sl-infinix-monitor')) window.ensurePlateCfgBox(); }, 1500);
