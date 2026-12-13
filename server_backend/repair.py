import shutil, subprocess
with open("v5_workspace.js", "r", encoding="utf-8") as f:
    js = f.read()
# 1. Онлайн-подача протеста спортсменом в Раздевалке
old_lk = '''        "<div class='panel-section'><h3>📢 Официальная доска объявлений регаты</h3>" + nHtml + "</div></div>";'''
new_lk = r'''        "<div style='display:flex;flex-direction:column;gap:10px;'>" +
        "<div class='panel-section'><h3>📢 Официальная доска объявлений регаты</h3>" + nHtml + "</div>" +
        "<div class='panel-section'><h3>⚖️ Подать протест / заявление на исправление (ППГ Пр. 61)</h3>" +
        "<div class='row-inline' style='margin-bottom:6px;flex-wrap:wrap;gap:6px;'>" +
        "<input id='lk-pr-my' class='dark-input' style='width:105px;' placeholder='Ваш парус'>" +
        "<input id='lk-pr-opp' class='dark-input' style='width:105px;' placeholder='Ответчик / ГК'>" +
        "<select id='lk-pr-rule' class='dark-input' style='width:140px;'><option>Пр. 10 (Галсы)</option><option>Пр. 11 (Связанные)</option><option>Пр. 18 (Зона знака)</option><option>Пр. 62 (RDG)</option></select></div>" +
        "<textarea id='lk-pr-desc' class='dark-input' rows='2' placeholder='Кратко опишите инцидент на воде...' style='margin-bottom:6px;'></textarea>" +
        "<button class='btn btn-danger btn-sm' id='lk-pr-send'>📨 Отправить в Протестовый комитет</button></div></div></div>";'''
assert old_lk in js, "Anchor renderV5LockerZone not found"
js = js.replace(old_lk, new_lk, 1)
old_lk_end = '''    document.getElementById("lk-search-btn").onclick = async function () {'''
new_lk_end = r'''    document.getElementById("lk-pr-send").onclick = async function () {
        const my = document.getElementById("lk-pr-my").value.trim().toUpperCase();
        if (!my) return alert("Укажите ваш номер паруса!");
        await apiJson("/api/regattas/" + activeRegattaId + "/protests", { method: "POST", body: JSON.stringify({ protestor_sail: my, protestee_sail: document.getElementById("lk-pr-opp").value.trim().toUpperCase(), rule_cited: document.getElementById("lk-pr-rule").value, incident_desc: document.getElementById("lk-pr-desc").value, decision: "Подан спортсменом (Ожидает слушания)" }) });
        alert("Протест от паруса " + my + " зарегистрирован в Протестовом комитете!");
        document.getElementById("lk-pr-desc").value = "";
    };
    document.getElementById("lk-search-btn").onclick = async function () {'''
assert old_lk_end in js, "Anchor lk-search-btn not found"
js = js.replace(old_lk_end, new_lk_end, 1)
# 2. Добавляем Инспектор БД SQLite и Бэкапы в Слесарку
sl_anchor = "<div class='slesarka-mini-efir' id='sl-miniefir-box'>"
assert sl_anchor in js, "Anchor sl-miniefir-box not found"
db_insp_ui = r'''<details class='panel-section' style='margin-top:12px;'><summary style='cursor:pointer;font-weight:800;color:#4ade80;font-size:13px;'>🗄️ ИНСПЕКТОР БАЗЫ ДАННЫХ SQLITE И БЭКАПЫ</summary><div style='margin-top:8px;'><div class='row-inline' style='margin-bottom:8px;'><select id='sl-db-tbl' class='dark-input' style='width:190px;'><option value='entries'>entries (Участники)</option><option value='regattas'>regattas (Регаты)</option><option value='races'>races (Гонки)</option><option value='race_protocols'>race_protocols (Протоколы)</option><option value='protest_forms'>protest_forms (Протесты ПК)</option><option value='measurements'>measurements (Обмер)</option><option value='access_pins'>access_pins (Паспорта)</option></select><button class='btn btn-primary btn-xs' onclick='inspectV5DbTable()'>Открыть таблицу</button><button class='btn btn-success btn-xs' onclick=\"apiJson('/api/v5/slesarka/backup',{method:'POST'}).then(()=>alert('Резервная копия БД создана!'))\">💾 Создать бэкап БД</button></div><div id='sl-db-view' style='overflow-x:auto;max-height:220px;font-size:11px;'></div></div></details>" + "<div class='slesarka-mini-efir' id='sl-miniefir-box'>'''
js = js.replace(sl_anchor, db_insp_ui, 1)
if "function inspectV5DbTable" not in js:
    js += r'''
async function inspectV5DbTable() {
    const tbl = document.getElementById("sl-db-tbl").value;
    const box = document.getElementById("sl-db-view");
    const res = await apiJson("/api/v5/slesarka/db/" + tbl);
    const rows = res.rows || new Array();
    if (!rows.length) { box.innerHTML = "<span class='hint-lbl'>Таблица пуста</span>"; return; }
    const cols = Object.keys(rows[0]).slice(0, 9);
    box.innerHTML = "<table class='sr-table'><thead><tr>" + cols.map(c => "<th>" + c + "</th>").join("") + "</tr></thead><tbody>" + rows.map(r => "<tr>" + cols.map(c => "<td>" + String(r[c] ?? "") + "</td>").join("") + "</tr>").join("") + "</tbody></table>";
}
'''
with open("v5_workspace.js", "w", encoding="utf-8") as f:
    f.write(js)
subprocess.run([shutil.which("node"), "--check", "v5_workspace.js"], check=True)
print("[OK] Step 5: Locker Protest Submission + Slesarka DB Inspector & Backup verified!")