(function () {
    function ensureModalFrame() {
        const ov = document.getElementById("v5-modal-overlay");
        if (ov && !ov.classList.contains("hidden")) {
            ov.style.display = "flex";
            const card = ov.querySelector(".modal-card");
            if (card) { card.style.display = "flex"; card.style.minHeight = "480px"; }
        }
    }
    async function renderSimPanel(target) {
        const d = await (await fetch("/api/v5/sim/profiles")).json();
        const opts = (d.profiles || ["Simulation_1", "ORIGINAL"]).map(p => `<option value="${p}" ${p === d.active ? "selected" : ""}>${p}</option>`).join("");
        target.innerHTML = `<div style="background:#0f172a;border:1px solid #38bdf8;border-radius:8px;padding:14px;">
            <div style="display:flex;justify-content:space-between;margin-bottom:10px;"><b style="color:#38bdf8;">⚡ 8. СИМУЛЯТОР (SIMULATION)</b><span id="sim-st-lbl" style="color:${d.running ? "#22c55e" : "#94a3b8"};">${d.running ? "● АКТИВЕН: " + d.active : "○ ОСТАНОВЛЕН"}</span></div>
            <div style="display:flex;gap:8px;align-items:center;"><select id="sim-prof-sel" class="dark-input">${opts}</select><button class="btn btn-green btn-sm" onclick="window._simAction('START')">▶ Запустить</button><button class="btn btn-red btn-sm" onclick="window._simAction('STOP')">⏹ Стоп</button></div></div>`;
    }
    window._simAction = async function (action) {
        const prof = document.getElementById("sim-prof-sel")?.value || "Simulation_1";
        const r = await (await fetch("/api/v5/sim/select_and_run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ profile: prof, action }) })).json();
        const lbl = document.getElementById("sim-st-lbl"); if (lbl) lbl.textContent = r.running ? "● АКТИВЕН: " + r.active : "○ ОСТАНОВЛЕН";
    };
    setInterval(ensureModalFrame, 250);
    const origSlesarka = window.openSlesarka;
    window.openSlesarka = function () {
        if (typeof origSlesarka === "function") origSlesarka();
        setTimeout(() => {
            const tabs = document.getElementById("v5-modal-tabs"), body = document.getElementById("v5-modal-body");
            if (tabs && body && !document.getElementById("tab-sim-8")) {
                const b = document.createElement("button"); b.id = "tab-sim-8"; b.className = "btn btn-blue btn-sm"; b.textContent = "⚡ 8. Симулятор";
                b.onclick = () => renderSimPanel(body); tabs.appendChild(b);
            }
        }, 120);
    };
})();

(function () {
    setInterval(() => {
        const wm = document.getElementById("v5-workspace-modal");
        if (wm && !wm.classList.contains("hidden")) {
            const body = wm.querySelector("#v5-ws-body, .modal-body, [id*='body']");
            const firstBtn = wm.querySelector("button");
            if (body && body.innerText.trim().length < 5 && firstBtn) firstBtn.click();
        }
    }, 300);
})();


window.openSlesarka = function () {
    const ov = document.getElementById("v5-modal-overlay");
    const tabs = document.getElementById("v5-modal-tabs");
    const body = document.getElementById("v5-modal-body");
    if (!ov || !tabs || !body) return;
    ov.classList.remove("hidden");
    ov.style.display = "flex";
    tabs.innerHTML = '<strong style="color:#f59e0b;margin-right:8px;">🔧 СЛЕСАРКА</strong>' +
        '<button class="btn btn-blue btn-sm" id="sl-t-sim">⚡ Симулятор</button>' +
        '<button class="btn btn-dark btn-sm" id="sl-t-17">📟 17 приборов</button>' +
        '<button class="btn btn-dark btn-sm" id="sl-t-pins">⚙️ Состав бригады</button>' +
        '<button class="btn btn-dark btn-sm" id="sl-t-db">🗄️ БД и Бэкапы</button>';
    document.getElementById("sl-t-sim").onclick = async () => {
        const d = await (await fetch("/api/v5/sim/profiles")).json();
        const opts = (d.profiles || ["Simulation_1"]).map(p => `<option value="${p}" ${p === d.active ? "selected" : ""}>${p}</option>`).join("");
        body.innerHTML = `<div class="panel-section"><h3>⚡ Симулятор регат</h3><select id="sim-prof-sel" class="dark-input">${opts}</select> <button class="btn btn-green btn-sm" onclick="window._simAction('START')">▶ Запустить</button> <button class="btn btn-red btn-sm" onclick="window._simAction('STOP')">⏹ Стоп</button></div>`;
    };
    document.getElementById("sl-t-17").onclick = () => { if (window.openSlesarkaGaugesBench) window.openSlesarkaGaugesBench(); };
    document.getElementById("sl-t-pins").onclick = async () => {
        const d = await (await fetch("/api/v5/slesarka/pins")).json();
        body.innerHTML = "<table class='sr-table'><thead><tr><th>Роль</th><th>ФИО</th><th>PIN</th></tr></thead><tbody>" + (d.personal_pins || []).map(p => `<tr><td>${p.role}</td><td>${p.full_name}</td><td>${p.pin_code}</td></tr>`).join("") + "</tbody></table>";
    };
    document.getElementById("sl-t-db").onclick = async () => {
        const d = await (await fetch("/api/v5/slesarka/backups")).json();
        body.innerHTML = "<div class='panel-section'><h3>Снимки БД</h3>" + ((d.backups || []).map(b => `<div>${b.name} (${b.size_kb} КБ)</div>`).join("") || "Нет снимков") + "</div>";
    };
    document.getElementById("sl-t-sim").click();
};


window.openSlesarka = function () {
    const ov = document.getElementById("v5-modal-overlay");
    const tabs = document.getElementById("v5-modal-tabs");
    const body = document.getElementById("v5-modal-body");
    if (!ov || !tabs || !body) return;
    ov.classList.remove("hidden");
    ov.style.display = "flex";
    tabs.innerHTML = '<strong style="color:#f59e0b;margin-right:8px;">🔧 СЛЕСАРКА</strong>' +
        '<button class="btn btn-blue btn-sm" id="sl-t-sim">⚡ Симулятор</button>' +
        '<button class="btn btn-dark btn-sm" id="sl-t-17">📟 17 приборов</button>' +
        '<button class="btn btn-dark btn-sm" id="sl-t-pins">⚙️ Состав бригады</button>' +
        '<button class="btn btn-dark btn-sm" id="sl-t-db">🗄️ БД и Бэкапы</button>';
    document.getElementById("sl-t-sim").onclick = async () => {
        const d = await (await fetch("/api/v5/sim/profiles")).json();
        const opts = (d.profiles || ["Simulation_1"]).map(p => `<option value="${p}" ${p === d.active ? "selected" : ""}>${p}</option>`).join("");
        body.innerHTML = `<div class="panel-section"><h3>⚡ Симулятор регат</h3><select id="sim-prof-sel" class="dark-input">${opts}</select> <button class="btn btn-green btn-sm" onclick="window._simAction('START')">▶ Запустить</button> <button class="btn btn-red btn-sm" onclick="window._simAction('STOP')">⏹ Стоп</button></div>`;
    };
    document.getElementById("sl-t-17").onclick = () => { if (window.openSlesarkaGaugesBench) window.openSlesarkaGaugesBench(); };
    document.getElementById("sl-t-pins").onclick = async () => {
        const d = await (await fetch("/api/v5/slesarka/pins")).json();
        body.innerHTML = "<table class='sr-table'><thead><tr><th>Роль</th><th>ФИО</th><th>PIN</th></tr></thead><tbody>" + (d.personal_pins || []).map(p => `<tr><td>${p.role}</td><td>${p.full_name}</td><td>${p.pin_code}</td></tr>`).join("") + "</tbody></table>";
    };
    document.getElementById("sl-t-db").onclick = async () => {
        const d = await (await fetch("/api/v5/slesarka/backups")).json();
        body.innerHTML = "<div class='panel-section'><h3>Снимки БД</h3>" + ((d.backups || []).map(b => `<div>${b.name} (${b.size_kb} КБ)</div>`).join("") || "Нет снимков") + "</div>";
    };
    document.getElementById("sl-t-sim").click();
};
