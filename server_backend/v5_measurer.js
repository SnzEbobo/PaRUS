const CLASS_MEAS_SPECS = {
    "Оптимист": { hull_kg: 35.0, cloth_kg: 8.0, sail_m2: 3.30, tanks: "3 баллона по 45 л, буксир ≥ 8 м" },
    "Луч": { hull_kg: 60.0, cloth_kg: 9.0, sail_m2: 7.06, tanks: "Герметичный корпус, ограничитель мачты" },
    "Кадет": { hull_kg: 54.0, cloth_kg: 8.0, sail_m2: 5.20, tanks: "Отсеки плавучести, марки Black Bands" },
    "420": { hull_kg: 80.0, cloth_kg: 9.0, sail_m2: 10.20, tanks: "Отсеки плавучести, трапеции, марки" },
    "ILCA 4": { hull_kg: 58.0, cloth_kg: 8.0, sail_m2: 4.70, tanks: "Герметичность корпуса, резинка шверта" },
    "ILCA 6": { hull_kg: 58.0, cloth_kg: 9.0, sail_m2: 5.76, tanks: "Герметичность корпуса, резинка шверта" },
    "ILCA 7": { hull_kg: 59.0, cloth_kg: 9.0, sail_m2: 7.06, tanks: "Герметичность корпуса, резинка шверта" },
    "29er": { hull_kg: 90.0, cloth_kg: 9.0, sail_m2: 12.50, tanks: "Самоотливной кокпит, трапеции" },
    "Финн": { hull_kg: 110.0, cloth_kg: 10.0, sail_m2: 10.60, tanks: "Отсеки плавучести, корректоры веса" },
    "470": { hull_kg: 120.0, cloth_kg: 9.0, sail_m2: 12.70, tanks: "Отсеки плавучести, марки Black Bands" },
    "SB20": { hull_kg: 635.0, cloth_kg: 10.0, sail_m2: 27.00, tanks: "Сертификат класса, аварийный комплект" },
    "MX700": { hull_kg: 815.0, cloth_kg: 10.0, sail_m2: 21.00, tanks: "Сертификат класса, якорь, спас. круг" }
};
function updateMeasSpecBanner() {
    const cls = (document.getElementById("ms-cls") && document.getElementById("ms-cls").value) || "Оптимист";
    const wt = Number((document.getElementById("ms-wt") && document.getElementById("ms-wt").value) || 0);
    const sp = CLASS_MEAS_SPECS[cls] || CLASS_MEAS_SPECS["Оптимист"];
    const box = document.getElementById("ms-spec-banner");
    if (!box) return;
    const over = wt > sp.cloth_kg;
    box.innerHTML = "<b>Норматив класса «" + cls + "»:</b> Мин. вес корпуса <b>" + sp.hull_kg + " кг</b> · Макс. вес одежды <b>" + sp.cloth_kg + " кг</b> · Парус <b>" + sp.sail_m2 + " м²</b> · " + sp.tanks +
        (over ? "<div style='color:#f87171;font-weight:800;margin-top:4px;'>⚠️ ПРЕВЫШЕНИЕ ВЕСА ОДЕЖДЫ НА +" + (wt - sp.cloth_kg).toFixed(1) + " КГ (Пр. 43.1b ППГ)!</div>" : "");
}
function onMeasSailInput() {
    const sail = (document.getElementById("ms-sail") && document.getElementById("ms-sail").value.trim().toUpperCase()) || "";
    const found = (window._measEntries || new Array()).find(e => (e.sail_number || "").toUpperCase() === sail);
    if (found && found.boat_class && document.getElementById("ms-cls")) {
        document.getElementById("ms-cls").value = found.boat_class;
        updateMeasSpecBanner();
    }
}

const _prevSpecBeforeMeas = renderSpecialistJudgeTab;
renderSpecialistJudgeTab = async function (box, roleKey) {
    if (roleKey !== "measurer") return _prevSpecBeforeMeas(box, roleKey);
    const fData = await apiJson("/api/v5/measurer/full/" + activeRegattaId).catch(() => ({ measurements: new Array(), replacements: new Array(), entries: new Array() }));
    window._measList = fData.measurements || new Array();
    window._measEntries = fData.entries || new Array();
    const reps = fData.replacements || new Array();
    const clsOpts = Object.keys(CLASS_MEAS_SPECS).map(k => "<option>" + k + "</option>").join("");
    const mRows = window._measList.map((m, idx) => {
        const stCol = m.status === "PASSED" ? "#4ade80" : "#ef4444";
        return "<tr><td><b>" + (m.sail_number || "-") + "</b><br><span class='hint-lbl'>" + m.boat_class + "</span></td><td>" + (m.stage_type || "Первичный") + "</td><td>Серт: " + (m.cert_number || "-") + "<br>Штамп: <b>" + (m.measurer_stamp || "-") + "</b></td><td>" + m.clothing_weight_kg + " кг</td><td><b style='color:" + stCol + ";'>" + m.status + "</b><br><span class='hint-lbl'>" + (m.notes || "") + "</span></td><td><button class='btn btn-secondary btn-xs' onclick='printMeasDeclaration(" + idx + ")'>🖨 Декларация</button></td></tr>";
    }).join("");
    const rRows = reps.map(r => "<tr><td><b>" + r.sail_number + "</b> (" + r.boat_class + ")</td><td>" + r.item_type + ": " + r.reason_text + "</td><td>" + (r.status === "PENDING" ? "<input id='rep-st-" + r.id + "' class='dark-input' style='width:80px;padding:2px;' placeholder='Штамп'> <button class='btn btn-success btn-xs' onclick='decideMeasRep(" + r.id + ",\"APPROVED\")'>✔</button> <button class='btn btn-danger btn-xs' onclick='decideMeasRep(" + r.id + ",\"REJECTED\")'>✕</button>" : ("<b>" + r.status + "</b> №" + (r.new_stamp || "-"))) + "</td></tr>").join("");
    box.innerHTML = "<div style='display:grid;grid-template-columns:1.45fr 1fr;gap:12px;'>" +
        "<div class='panel-section'><div class='section-header'><h3>📏 Мерительный комитет ВФПС (ППГ Пр. 78 / Прил. 4)</h3><button class='btn btn-secondary btn-xs' onclick='printMeasSummaryReport()'>📄 Отчёт Председателя МК</button></div>" +
        "<div id='ms-spec-banner' class='rrs-box' style='margin-bottom:8px;font-size:11px;'></div>" +
        "<div class='row-inline' style='margin-bottom:6px;flex-wrap:wrap;gap:5px;'>" +
        "<input data-ms-sail='1' id='ms-sail' class='dark-input' style='width:105px;' placeholder='Парус' oninput='onMeasSailInput()'>" +
        "<select id='ms-cls' class='dark-input' style='width:110px;' onchange='updateMeasSpecBanner()'>" + clsOpts + "</select>" +
        "<select id='ms-stage' class='dark-input' style='width:155px;'><option>Первичный (берег)</option><option>Послефинишный (пирс)</option><option>Контроль на воде</option></select>" +
        "<input id='ms-cert' class='dark-input' style='width:105px;' placeholder='№ Свид-ва'>" +
        "<input id='ms-stmp' class='dark-input' style='width:105px;' placeholder='№ Штампа'>" +
        "<input id='ms-wt' class='dark-input' style='width:95px;' type='number' step='0.1' placeholder='Одежда кг' oninput='updateMeasSpecBanner()'></div>" +
        "<div class='row-inline' style='margin-bottom:8px;flex-wrap:wrap;gap:8px;font-size:11px;'>" +
        "<label class='mini-chk'><input type='checkbox' id='ms-h' checked>Корпус</label>" +
        "<label class='mini-chk'><input type='checkbox' id='ms-r' checked>Рангоут/марки</label>" +
        "<label class='mini-chk'><input type='checkbox' id='ms-s' checked>Паруса App.G</label>" +
        "<label class='mini-chk'><input type='checkbox' id='ms-f' checked>Плавучесть</label>" +
        "<label class='mini-chk'><input type='checkbox' id='ms-a' checked>Авар.снабж.</label>" +
        "<label class='mini-chk'><input type='checkbox' id='ms-e' checked>Электроника</label>" +
        "<button class='btn btn-success btn-sm' id='ms-save-ok'>✔ Допущен (в Мандатную)</button>" +
        "<button class='btn btn-danger btn-sm' id='ms-save-fail'>⚠ Нарушение (в ПК Пр.78)</button></div>" +
        "<div style='max-height:240px;overflow-y:auto;'><table class='sr-table'><thead><tr><th>Яхта</th><th>Стадия</th><th>Документы</th><th>Одежда</th><th>Вердикт</th><th>Бланк</th></tr></thead><tbody>" + (mRows || "<tr><td colspan='6' class='hint-lbl'>Записей обмера пока нет.</td></tr>") + "</tbody></table></div></div>" +
        "<div class='panel-section'><h3>🔄 Реестр замен и ремонтов оборудования (п. 6.3 Прил. 4)</h3><div style='max-height:340px;overflow-y:auto;'><table class='sr-table'><thead><tr><th>Яхта</th><th>Узел и причина</th><th>Решение МК</th></tr></thead><tbody>" + (rRows || "<tr><td colspan='3' class='hint-lbl'>Заявок на замену оборудования нет.</td></tr>") + "</tbody></table></div></div></div>";
    updateMeasSpecBanner();
    const doSave = async function (st) {
        const sail = document.getElementById("ms-sail").value.trim().toUpperCase();
        if (!sail) return alert("Укажите номер паруса!");
        const bcls = document.getElementById("ms-cls").value, wt = Number(document.getElementById("ms-wt").value || 0);
        const bad = new Array();
        if (!document.getElementById("ms-h").checked) bad.push("Корпус");
        if (!document.getElementById("ms-r").checked) bad.push("Рангоут");
        if (!document.getElementById("ms-s").checked) bad.push("Паруса");
        if (!document.getElementById("ms-f").checked) bad.push("Плавучесть");
        if (!document.getElementById("ms-a").checked) bad.push("Авар.снабж");
        if (!document.getElementById("ms-e").checked) bad.push("Электроника");
        const sp = CLASS_MEAS_SPECS[bcls];
        if (sp && wt > sp.cloth_kg) bad.push("Вес одежды " + wt + "кг>" + sp.cloth_kg + "кг");
        await apiJson("/api/v5/measurer/save/" + activeRegattaId, { method: "POST", body: JSON.stringify({ sail_number: sail, boat_class: bcls, stage_type: document.getElementById("ms-stage").value, cert_number: document.getElementById("ms-cert").value, measurer_stamp: document.getElementById("ms-stmp").value, measurer_name: v5AuthSession.user ? v5AuthSession.user.full_name : "Меритель ВФПС", clothing_weight_kg: wt, hull_ok: document.getElementById("ms-h").checked, rig_ok: document.getElementById("ms-r").checked, sails_ok: document.getElementById("ms-s").checked, safety_ok: document.getElementById("ms-f").checked, electronics_ok: document.getElementById("ms-e").checked, status: st, notes: bad.join(", ") }) });
        renderSpecialistJudgeTab(box, "measurer");
    };
    document.getElementById("ms-save-ok").onclick = function () { doSave("PASSED"); };
    document.getElementById("ms-save-fail").onclick = function () { doSave("FAILED"); };
};

async function decideMeasRep(id, st) {
    const inp = document.getElementById("rep-st-" + id);
    await apiJson("/api/v5/measurer/replacements/" + id, { method: "PATCH", body: JSON.stringify({ status: st, new_stamp: inp ? inp.value : "" }) });
    const sub = document.getElementById("v5-judge-subbody");
    if (sub) renderSpecialistJudgeTab(sub, "measurer");
}
function printMeasDeclaration(idx) {
    const m = (window._measList || new Array())[idx];
    if (!m) return;
    const w = window.open("", "_blank", "width=780,height=650"), doc = w.document;
    doc.body.style.cssText = "font-family:Times New Roman,serif;padding:28px;color:#000;";
    const add = function (t, s, c) { const e = doc.createElement(t); e.textContent = s; if (c) e.style.cssText = c; doc.body.appendChild(e); };
    add("h3", "МЕРИТЕЛЬНАЯ ДЕКЛАРАЦИЯ И АКТ ОБМЕРА ВФПС", "text-align:center;border-bottom:2px solid #000;padding-bottom:6px;");
    add("p", "Парус №: " + m.sail_number + " | Класс: " + m.boat_class + " | Стадия: " + (m.stage_type || "Первичный"));
    add("p", "Мерительное свидетельство №: " + (m.cert_number || "-") + " | Штамп регаты №: " + (m.measurer_stamp || "-"));
    add("p", "Вес мокрой одежды: " + m.clothing_weight_kg + " кг | Заключение: " + m.status + " (" + (m.notes || "Соответствует правилам класса") + ")");
    add("p", "Меритель ______________________ / " + (m.measurer_name || "") + " /     Капитан (Рулевой) ______________________", "margin-top:30px;");
    w.print();
}
function printMeasSummaryReport() {
    const list = window._measList || new Array(), w = window.open("", "_blank", "width=800,height=650"), doc = w.document;
    doc.body.style.cssText = "font-family:Times New Roman,serif;padding:28px;color:#000;";
    const h = doc.createElement("h3"); h.textContent = "ОТЧЁТ ПРЕДСЕДАТЕЛЯ МЕРИТЕЛЬНОГО КОМИТЕТА ВФПС (Проверено яхт: " + list.length + ")"; doc.body.appendChild(h);
    list.forEach(m => { const p = doc.createElement("p"); p.textContent = m.sail_number + " (" + m.boat_class + ") | Штамп: " + (m.measurer_stamp || "-") + " | Одежда: " + m.clothing_weight_kg + " кг -> " + m.status; doc.body.appendChild(p); });
    w.print();
}
const _origRenderLocker = renderV5LockerZone;
renderV5LockerZone = async function () {
    await _origRenderLocker();
    const body = document.getElementById("v5-modal-body");
    if (!body) return;
    const sec = document.createElement("div");
    sec.className = "panel-section";
    sec.style.marginTop = "12px";
    sec.innerHTML = "<h3>🔧 Заявка в Мерительный комитет на замену/ремонт оборудования (Пр. 78)</h3><div class='row-inline' style='flex-wrap:wrap;gap:6px;'><input id='lk-rep-sail' class='dark-input' style='width:110px;' placeholder='Парус'><select id='lk-rep-item' class='dark-input' style='width:140px;'><option>Грот</option><option>Стаксель</option><option>Спинакер</option><option>Мачта / Гик</option><option>Шверт / Перо руля</option></select><input id='lk-rep-rsn' class='dark-input' style='width:240px;' placeholder='Причина замены (разрыв, поломка)'><button class='btn btn-warning btn-sm' id='lk-rep-btn'>Отправить Мерителю</button></div>";
    body.appendChild(sec);
    document.getElementById("lk-rep-btn").onclick = async function () {
        const s = document.getElementById("lk-rep-sail").value.trim().toUpperCase();
        if (!s) return alert("Укажите номер паруса!");
        await apiJson("/api/v5/measurer/replacements/" + activeRegattaId, { method: "POST", body: JSON.stringify({ sail_number: s, item_type: document.getElementById("lk-rep-item").value, reason_text: document.getElementById("lk-rep-rsn").value }) });
        alert("Заявка на замену оборудования отправлена в Мерительный комитет!");
    };
};

window.msCallNextTicket = async function() {
  const rid = (typeof activeRegattaId !== 'undefined' && activeRegattaId) ? activeRegattaId : 1;
  const stream = (document.getElementById('ms-q-stream') || {}).value || 'A';
  const res = await apiJson('/api/v5/measurer/queue/' + rid + '/call_next', {
    method: 'POST',
    body: JSON.stringify({ stream })
  });
  const info = document.getElementById('ms-q-current');
  if (!res || !res.called) {
    if (info) info.textContent = '— ' + stream + ': Трек устройства ▾?';
    return;
  }
  const c = res.called;
  const sailEl = document.getElementById('ms-sail');
  const clsEl = document.getElementById('ms-cls');
  if (sailEl) sailEl.value = c.sail_number || '';
  if (clsEl && c.boat_class) clsEl.value = c.boat_class;
  if (info) info.textContent = c.ticket_no + ' (' + c.slot_time + ') ? ' + c.sail_number + ' ? ' + c.declaration_id + (c.class_flag_note ? ' [' + c.class_flag_note + ']' : '');
};
