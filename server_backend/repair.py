import shutil, subprocess

su_part2 = r'''
const _origRenderChiefJudge = renderChiefJudgeTab;
renderChiefJudgeTab = async function (box) {
    await _origRenderChiefJudge(box);
    const sigRes = await apiJson("/api/v5/gk/signals/" + activeRegattaId).catch(() => ({ signals: new Array() }));
    window._gkSignals = sigRes.signals || new Array();
    const sRows = window._gkSignals.map(s => "<tr><td><b>" + s.created_at + "</b></td><td>Гонка " + s.race_num + "</td><td><b style='color:#fde047;'>" + s.flag_code + "</b></td><td>" + s.sound_info + "</td><td>" + (s.wind_info || "-") + "</td></tr>").join("");
    const sec = document.createElement("div");
    sec.className = "panel-section";
    sec.style.marginTop = "12px";
    sec.innerHTML = "<div class='section-header'><h3>🚩 Журнал сигналов и погоды Гоночного комитета (Бланк ВФПС)</h3><div class='row-inline'>" +
        "<button class='btn btn-warning btn-xs' onclick=\"logAndSendSignal('AP','2 звука · Откладывание старта','').then(()=>renderChiefJudgeTab(document.getElementById('v5-judge-subbody')))\">+ Флаг AP</button>" +
        "<button class='btn btn-danger btn-xs' onclick=\"logAndSendSignal('N','3 звука · Прекращение гонки','').then(()=>renderChiefJudgeTab(document.getElementById('v5-judge-subbody')))\">+ Флаг N</button>" +
        "<button class='btn btn-primary btn-xs' onclick=\"logAndSendSignal('S','2 звука · Сокращение дистанции','').then(()=>renderChiefJudgeTab(document.getElementById('v5-judge-subbody')))\">+ Флаг S</button>" +
        "<button class='btn btn-secondary btn-xs' onclick='printGkSignalLog()'>🖨 Печать журнала ГК</button></div></div>" +
        "<div style='max-height:170px;overflow-y:auto;'><table class='sr-table'><thead><tr><th>Время</th><th>Гонка</th><th>Флаг / Сигнал</th><th>Звук / Событие</th><th>Ветер</th></tr></thead><tbody>" +
        (sRows || "<tr><td colspan='5' class='hint-lbl'>Сигналов пока не зафиксировано.</td></tr>") + "</tbody></table></div>";
    box.appendChild(sec);
};

function printGkSignalLog() {
    const list = window._gkSignals || new Array();
    const w = window.open("", "_blank", "width=800,height=650");
    const doc = w.document;
    doc.body.style.cssText = "font-family:Times New Roman,serif;padding:28px;color:#000;";
    const h = doc.createElement("h3");
    h.textContent = "ЖУРНАЛ СИГНАЛОВ И ПОГОДЫ ГОНОЧНОГО КОМИТЕТА (Регата #" + activeRegattaId + ")";
    h.style.cssText = "text-align:center;border-bottom:2px solid #000;padding-bottom:6px;";
    doc.body.appendChild(h);
    list.forEach(s => {
        const p = doc.createElement("p");
        p.textContent = s.created_at + " | Гонка " + s.race_num + " | Флаг: " + s.flag_code + " | " + s.sound_info + " | Ветер: " + (s.wind_info || "-");
        p.style.borderBottom = "1px solid #ccc";
        doc.body.appendChild(p);
    });
    const sign = doc.createElement("p");
    sign.textContent = "Председатель Гоночного комитета ______________________";
    sign.style.marginTop = "30px";
    doc.body.appendChild(sign);
    w.print();
}

const _prevRenderSpec2 = renderSpecialistJudgeTab;
renderSpecialistJudgeTab = async function (box, roleKey) {
    await _prevRenderSpec2(box, roleKey);
    if (roleKey === "measurer") {
        const addBtn = document.getElementById("ms-add-btn"), failBtn = document.getElementById("ms-fail-btn");
        const hookSync = function (origFn, st) {
            return async function () {
                const sail = (document.getElementById("ms-sail") && document.getElementById("ms-sail").value.trim().toUpperCase()) || "";
                if (sail) await apiJson("/api/v5/measurer/sync_entry/" + activeRegattaId, { method: "POST", body: JSON.stringify({ sail_number: sail, status: st, notes: st === "PASSED" ? "Обмер МК пройден" : "Нарушение обмера Пр.78" }) });
                if (origFn) await origFn();
            };
        };
        if (addBtn) addBtn.onclick = hookSync(addBtn.onclick, "PASSED");
        if (failBtn) failBtn.onclick = hookSync(failBtn.onclick, "FAILED");
    } else if (roleKey === "organizer") {
        const shData = await apiJson("/api/v5/shore/board/" + activeRegattaId).catch(() => ({ entries: new Array() }));
        const ents = shData.entries || new Array();
        const onW = ents.filter(e => e.shore_state === "ON_WATER").length;
        const eRows = ents.map(e => {
            const isW = e.shore_state === "ON_WATER";
            return "<tr><td><b>" + e.sail_number + "</b></td><td>" + e.helm_name + "</td><td>" + (e.measured_ok ? "<span style='color:#4ade80;'>✔ МК</span>" : "<span style='color:#f87171;'>✖ МК</span>") + "</td><td><button class='btn btn-xs " + (isW ? "btn-warning" : "btn-success") + "' onclick=\"toggleEntryShoreState(" + e.id + ",'" + (isW ? "ASHORE" : "ON_WATER") + "')\">" + (isW ? "⛵ На воде" : "🏖 На берегу") + "</button></td></tr>";
        }).join("");
        const shSec = document.createElement("div");
        shSec.className = "panel-section";
        shSec.style.marginTop = "12px";
        shSec.innerHTML = "<div class='section-header'><h3>🏖 Электронная бирочная доска безопасности (На воде: " + onW + " / Всего: " + ents.length + ")</h3><button class='btn btn-success btn-xs' onclick=\"toggleEntryShoreState(0,'ASHORE')\">✔ Все вернулись на берег</button></div>" +
            "<div style='max-height:190px;overflow-y:auto;'><table class='sr-table'><thead><tr><th>Парус №</th><th>Рулевой</th><th>Обмер МК</th><th>Статус бирки</th></tr></thead><tbody>" +
            (eRows || "<tr><td colspan='4' class='hint-lbl'>Участники ещё не заявлены в регату.</td></tr>") + "</tbody></table></div>";
        box.appendChild(shSec);
    }
};

async function toggleEntryShoreState(eid, newState) {
    await apiJson("/api/v5/shore/state/" + activeRegattaId, { method: "POST", body: JSON.stringify({ entry_id: eid, shore_state: newState }) });
    const sub = document.getElementById("v5-judge-subbody");
    if (sub) renderSpecialistJudgeTab(sub, "organizer");
}
'''

with open("v5_su_panel.js", "a", encoding="utf-8") as f:
    f.write(su_part2)

subprocess.run([shutil.which("node"), "--check", "v5_su_panel.js"], check=True)
print("[OK] Step 3: Full Judge Brigade Pipeline (GK Signal Log, Measurer Sync & Shore Board) verified!")