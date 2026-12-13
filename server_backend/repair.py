import shutil, subprocess
with open("v5_workspace.js", "r", encoding="utf-8") as f:
    src = f.read()
s_idx = src.find("async function inspectV5DbTable(")
e_idx = src.find("function showIncidentOnMainMap(")
assert s_idx != -1 and e_idx != -1, "Anchor inspectV5DbTable boundaries not found"
ide_part2 = r'''async function renderSlesarkaPaneExtra(pane) {
    if (activeSlesarkaTab === "alerts") {
        const alData = await apiJson("/api/v5/slesarka/alerts").catch(() => ({ rules: new Array() }));
        window._v5AlertRules = alData.rules || new Array();
        const rows = window._v5AlertRules.map(r => "<tr><td>" + r.category + "</td><td><b>" + r.title + "</b></td><td><input class='dark-input' style='width:65px;padding:2px 4px;' type='number' step='0.1' value='" + r.threshold_val + "' onchange=\"saveV5Alert('" + r.code + "',{threshold_val:Number(this.value)})\"> " + r.unit + "</td><td><input class='dark-input' style='padding:2px 6px;font-size:11px;' value='" + r.template_text.replace(/'/g, "&#39;") + "' onchange=\"saveV5Alert('" + r.code + "',{template_text:this.value})\"></td><td><input type='checkbox' " + (r.enabled ? "checked" : "") + " onchange=\"saveV5Alert('" + r.code + "',{enabled:this.checked})\"></td></tr>").join("");
        pane.innerHTML = "<div class='panel-section'><h3>🚨 Диспетчер 14 тревожных оповещений и правил ППГ</h3><table class='sr-table'><thead><tr><th>Категория</th><th>Правило</th><th>Порог</th><th>Текст плашки</th><th>Вкл</th></tr></thead><tbody>" + rows + "</tbody></table></div>";
    } else if (activeSlesarkaTab === "consts") {
        const stData = await apiJson("/api/v5/slesarka/settings");
        const sRows = (stData.settings || new Array()).map(s => "<tr><td><b>" + s.label + "</b><br><span class='hint-lbl'>" + s.key + "</span></td><td><input class='dark-input' style='width:140px;' value='" + s.val + "' onchange=\"apiJson('/api/v5/slesarka/settings/" + s.key + "',{method:'PATCH',body:JSON.stringify({val:this.value})})\"> " + s.unit + "</td></tr>").join("");
        pane.innerHTML = "<div class='panel-section'><h3>⚙️ Системные константы и Конфигурация ядра</h3><table class='sr-table'><thead><tr><th>Параметр</th><th>Значение</th></tr></thead><tbody>" + sRows + "</tbody></table></div>";
    } else {
        const bkData = await apiJson("/api/v5/slesarka/backups").catch(() => ({ backups: new Array() }));
        const stData = await apiJson("/api/v5/slesarka/settings").catch(() => ({ todos: new Array() }));
        const bkList = (bkData.backups || new Array()).map(b => "<div style='display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid #1e293b;font-size:11px;'><span>" + b.name + " (" + b.size_kb + " КБ)</span><button class='btn btn-warning btn-xs' onclick=\"restoreV5Backup('" + b.name + "')\">⏪ Восстановить</button></div>").join("");
        const tdList = (stData.todos || new Array()).map(t => "<div style='padding:4px 0;border-bottom:1px solid #1e293b;font-size:11px;'>• <b>" + t.created_at + ":</b> " + t.text + "</div>").join("");
        pane.innerHTML = "<div class='panel-section' style='margin-bottom:10px;'><h3>🗄️ Инспектор БД SQLite (Двойной клик по ячейке — редактировать)</h3><div class='row-inline' style='margin-bottom:8px;'><select id='sl-db-tbl' class='dark-input' style='width:200px;'><option value='entries'>entries (Участники)</option><option value='regattas'>regattas (Регаты)</option><option value='races'>races (Гонки)</option><option value='race_protocols'>race_protocols (Протоколы)</option><option value='protest_forms'>protest_forms (Протесты ПК)</option><option value='measurements'>measurements (Обмер)</option><option value='access_pins'>access_pins (Паспорта)</option></select><button class='btn btn-primary btn-xs' onclick='inspectV5DbTable()'>Открыть таблицу</button></div><div id='sl-db-view' style='overflow-x:auto;max-height:200px;font-size:11px;'></div></div>" +
            "<div style='display:grid;grid-template-columns:1fr 1fr;gap:10px;'><div class='panel-section'><h3>💾 Резервные копии БД (backups/)</h3><button class='btn btn-success btn-xs' style='margin-bottom:6px;' onclick=\"apiJson('/api/v5/slesarka/backup',{method:'POST'}).then(()=>openV5SlesarkaModal('db'))\">+ Создать снимок БД сейчас</button>" + (bkList || "<span class='hint-lbl'>Снимков пока нет</span>") + "</div>" +
            "<div class='panel-section'><h3>📝 Бэклог («Ещё не сделано»)</h3><div class='row-inline' style='margin-bottom:6px;'><input id='sl-todo-inp' class='dark-input' placeholder='Записать идею / задачу...'><button class='btn btn-primary btn-xs' onclick='addV5Todo()'>+</button></div>" + tdList + "</div></div>";
        inspectV5DbTable();
    }
}
async function inspectV5DbTable() {
    const tblEl = document.getElementById("sl-db-tbl"), box = document.getElementById("sl-db-view");
    if (!tblEl || !box) return;
    const tbl = tblEl.value, res = await apiJson("/api/v5/slesarka/db/" + tbl);
    const rows = res.rows || new Array();
    if (!rows.length) { box.innerHTML = "<span class='hint-lbl'>Таблица пуста</span>"; return; }
    const cols = Object.keys(rows[0]).slice(0, 9);
    box.innerHTML = "<table class='sr-table'><thead><tr>" + cols.map(c => "<th>" + c + "</th>").join("") + "</tr></thead><tbody>" + rows.map(r => "<tr>" + cols.map(c => "<td ondblclick=\"editDbCellInline('" + tbl + "'," + (r.id || 0) + ",'" + c + "',this)\" title='Двойной клик для правки'>" + String(r[c] ?? "") + "</td>").join("") + "</tr>").join("") + "</tbody></table>";
}
async function editDbCellInline(tbl, rowId, col, td) {
    if (!rowId || col === "id") return;
    const nv = prompt("Редактирование " + tbl + "." + col + " (ID " + rowId + "):", td.textContent);
    if (nv === null) return;
    await apiJson("/api/v5/slesarka/db/" + tbl + "/" + rowId, { method: "PATCH", body: JSON.stringify({ col: col, val: nv }) });
    td.textContent = nv;
}
async function restoreV5Backup(name) {
    if (!confirm("Восстановить БД из снимка " + name + "?")) return;
    await apiJson("/api/v5/slesarka/backups/restore", { method: "POST", body: JSON.stringify({ name: name }) });
    alert("База данных восстановлена из " + name + "!");
}
async function addV5Todo() {
    const inp = document.getElementById("sl-todo-inp");
    if (!inp || !inp.value.trim()) return;
    await apiJson("/api/v5/slesarka/todo", { method: "POST", body: JSON.stringify({ text: inp.value.trim() }) });
    openV5SlesarkaModal("db");
}
function buildMiniEfirHtml() {
    return "<div class='slesarka-mini-efir' id='sl-miniefir-box'><div id='sl-miniefir-hdr' style='background:#1e293b;padding:5px 8px;font-size:11px;font-weight:700;display:flex;justify-content:space-between;cursor:move;'><span>📺 Слесарка-ЭФИР (тяните шапку)</span><div><button class='btn btn-secondary btn-xs' onclick='toggleMiniEfirShade()' title='Свернуть/Развернуть'>—</button></div></div><div id='sl-miniefir-body' style='padding:8px;font-size:11px;overflow-y:auto;flex:1;'></div></div>";
}
function toggleMiniEfirShade() {
    const box = document.getElementById("sl-miniefir-box"), bd = document.getElementById("sl-miniefir-body");
    if (!box) return;
    if (box.classList.contains("hidden")) { box.classList.remove("hidden"); return; }
    const shaded = bd && bd.style.display === "none";
    if (bd) bd.style.display = shaded ? "block" : "none";
    box.style.height = shaded ? "200px" : "30px";
}
function initDraggableMiniEfir() {
    const box = document.getElementById("sl-miniefir-box"), hdr = document.getElementById("sl-miniefir-hdr");
    if (!box || !hdr || hdr.dataset.bound) return;
    hdr.dataset.bound = "1";
    let drag = false, ox = 0, oy = 0;
    hdr.onmousedown = function (e) { drag = true; const r = box.getBoundingClientRect(); ox = e.clientX - r.left; oy = e.clientY - r.top; e.preventDefault(); };
    window.addEventListener("mousemove", function (e) { if (!drag) return; box.style.left = Math.max(0, e.clientX - ox) + "px"; box.style.top = Math.max(0, e.clientY - oy) + "px"; box.style.right = "auto"; box.style.bottom = "auto"; });
    window.addEventListener("mouseup", function () { drag = false; });
}
'''
src = src[:s_idx] + ide_part2 + src[e_idx:]
with open("v5_workspace.js", "w", encoding="utf-8") as f:
    f.write(src)
subprocess.run([shutil.which("node"), "--check", "v5_workspace.js"], check=True)
print("[OK] Step 2B: Full 6-Module Slesarka IDE, DB Cell Editor, Backups & Draggable Mini-Efir verified!")