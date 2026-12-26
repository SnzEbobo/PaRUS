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
            body.innerHTML = `<div class="panel-section"><div style="display:flex;justify-content:space-between;margin-bottom:8px;"><h3>⚡ Профиль симуляции, флота и правил ППГ-25</h3><span id="sim-st-lbl" style="color:${d.running ? "#22c55e" : "#94a3b8"};font-weight:700;">${d.running ? "● АКТИВЕН: " + d.active : "○ ОСТАНОВЛЕН"}</span></div><div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:10px;"><label>Профиль<br><select id="sim-prof-sel" class="dark-input">${pOpts}</select></label><label>Класс яхт<br><select id="sc-cls" class="dark-input">${cOpts}</select></label><label>Яхт в классе<br><input id="sc-cnt" type="number" min="2" max="30" class="dark-input" value="${c.boats_count || 10}"></label><label>Гонок в серии<br><input id="sc-rcnt" type="number" min="1" max="15" class="dark-input" value="${c.races_count || 5}"></label><label>Флаг ППГ-25<br><select id="sc-flg" class="dark-input">${fOpts}</select></label><label>Возраст от<br><input id="sc-amin" type="number" min="7" max="75" class="dark-input" value="${c.age_min || 9}"></label><label>Возраст до<br><input id="sc-amax" type="number" min="8" max="80" class="dark-input" value="${c.age_max || 14}"></label><label>Тренер<br><select id="sc-coach" class="dark-input">${tOpts}</select></label></div><div style="display:flex;gap:14px;align-items:center;margin-bottom:10px;font-size:12px;"><label style="flex:1;">Порывы ветра: <b id="sc-gust-l">15%</b><input id="sc-gust" type="range" min="0" max="40" step="1" value="15" style="width:100%;" oninput="document.getElementById('sc-gust-l').textContent=this.value+'%';window._saveWindCfg()"></label><label style="flex:1;">Амплитуда заходов: <b id="sc-shift-l">6.5°</b><input id="sc-shift" type="range" min="0" max="25" step="0.5" value="6.5" style="width:100%;" oninput="document.getElementById('sc-shift-l').textContent=this.value+'°';window._saveWindCfg()"></label></div><button class="btn btn-green btn-sm" onclick="window._simAction('START')">▶ Сохранить и запустить</button> <button class="btn btn-red btn-sm" onclick="window._simAction('STOP')">⏹ Стоп</button></div>`;
        };
        document.getElementById("sl-t-17").onclick = () => { if (window.openSlesarkaGaugesBench) window.openSlesarkaGaugesBench(); };
        document.getElementById("sl-t-pins").onclick = async () => { const d = await (await fetch("/api/v5/slesarka/pins")).json(); body.innerHTML = "<table class='sr-table'><thead><tr><th>Роль</th><th>ФИО</th><th>Категория</th></tr></thead><tbody>" + (d.personal_pins || []).map(p => `<tr><td>${p.role}</td><td>${p.full_name}</td><td>${p.judge_category || "-"}</td></tr>`).join("") + "</tbody></table>"; };
        document.getElementById("sl-t-db").onclick = async () => { const d = await (await fetch("/api/v5/slesarka/backups")).json(); body.innerHTML = "<div class='panel-section'><h3>Снимки БД</h3>" + ((d.backups || []).map(b => `<div>${b.name} (${b.size_kb} КБ)</div>`).join("") || "Нет снимков") + "</div>"; };
        document.getElementById("sl-t-smoke").onclick = async () => { const eps = ["/api/race/state", "/api/v5/docs/audit/1", "/api/v5/sim/profiles", "/api/v5/sim/config", "/api/v5/trener_docs/roster?coach=Ebobo", "/api/v5/trener_docs/plans?coach=Ebobo", "/api/v5/trener_docs/rules_base"]; const out = []; for (const ep of eps) { try { const r = await fetch(ep); out.push(`<tr><td>${ep}</td><td style="color:${r.ok ? "#4ade80" : "#f87171"};font-weight:700;">${r.status}</td></tr>`); } catch (e) { out.push(`<tr><td>${ep}</td><td style="color:#f87171;">ERR</td></tr>`); } } body.innerHTML = `<div class="panel-section"><h3>🩺 Автопроверка</h3><table class="sr-table"><thead><tr><th>Маршрут</th><th>Статус</th></tr></thead><tbody>${out.join("")}</tbody></table></div>`; };
        document.getElementById("sl-t-sim").click(); setTimeout(() => { if (window._tunRefresh) window._tunRefresh(); }, 220); setTimeout(() => { const wc = (window.lastState && window.lastState.race && window.lastState.race.wind_config) || {}; const g = wc.gust_pct ?? 15, sh = wc.shift_deg ?? 6.5; const ge = document.getElementById("sc-gust"), se = document.getElementById("sc-shift"); if (ge) { ge.value = g; document.getElementById("sc-gust-l").textContent = g + "%"; } if (se) { se.value = sh; document.getElementById("sc-shift-l").textContent = sh + "°"; } }, 180);
    };
})();
