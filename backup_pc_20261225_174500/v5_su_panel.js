async function runStartProc(sec) {
    const flg = (document.getElementById("st-flag-sel") && document.getElementById("st-flag-sel").value) || "P";
    sendRaceCmd("START_TIMER", { seconds: sec, prep_flag: flg });
    await logAndSendSignal("Предупр. + Флаг " + flg, "Старт. процедура " + Math.round(sec / 60) + " мин", "");
}
async function logAndSendSignal(flg, snd, cmd) {
    if (cmd) sendRaceCmd(cmd);
    const rc = (lastState && lastState.race) || {};
    const wInfo = Math.round(rc.wind_dir_deg || 180) + "° / " + (rc.wind_speed_kts || 8.5) + " уз";
    await apiJson("/api/v5/gk/signals/" + activeRegattaId, { method: "POST", body: JSON.stringify({ race_num: rc.race_number || 1, flag_code: flg, sound_info: snd, wind_info: wInfo }) });
}
function exonerateStartOcs(idx) {
    window._liveStartOcs.splice(idx, 1);
    const sub = document.getElementById("v5-judge-subbody");
    if (sub) renderSpecialistJudgeTab(sub, "start_judge");
}
const _origRenderSpecialist = renderSpecialistJudgeTab;
renderSpecialistJudgeTab = async function (box, roleKey) {
    if (roleKey === "start_judge") {
        const offData = await apiJson("/api/regattas/" + activeRegattaId + "/office_full").catch(() => ({ races: new Array() }));
        const raceOpts = (offData.races || new Array()).map(r => "<option value='" + r.id + "'>" + r.name + "</option>").join("") || "<option value='1'>Гонка 1</option>";
        const mk = (lastState && lastState.marks) || {};
        const boats = Object.values((lastState && lastState.boats) || {});
        let lineInfo = "Стартовая линия не выставлена на карте";
        if (mk.rc_boat && mk.start_pin) {
            const lenM = haversineM(mk.start_pin.lat, mk.start_pin.lon, mk.rc_boat.lat, mk.rc_boat.lon);
            const normM = Math.round(Math.max(1, boats.length) * 3.2 * 1.3);
            const m1Brg = mk.mark_1 ? Math.round(bearingDeg(mk.rc_boat.lat, mk.rc_boat.lon, mk.mark_1.lat, mk.mark_1.lon)) + "°" : "-";
            lineInfo = "Длина линии: <b>" + Math.round(lenM) + " м</b> (Норма для " + boats.length + " яхт: ~" + normM + " м) · Пеленг на Знак 1 (Пр.27.1): <b>" + m1Brg + "</b>";
        }
        window._liveStartOcs = window._liveStartOcs || new Array();
        boats.forEach(b => {
            const s = (b.sail_number || "").toUpperCase();
            if (b.auto_ocs_flag && s && !window._liveStartOcs.some(x => x.sail === s)) window._liveStartOcs.push({ sail: s, code: b.auto_ocs_flag, note: "Авто-контроль линии" });
        });
        const ocsRows = window._liveStartOcs.map((r, i) => "<tr><td><b>" + r.sail + "</b></td><td><b style='color:#ef4444;'>" + r.code + "</b></td><td>" + r.note + "</td><td><button class='btn btn-success btn-xs' onclick='exonerateStartOcs(" + i + ")'>✔ Оправдалась (Пр.29.1)</button></td></tr>").join("");
        box.innerHTML = "<div class='panel-section'><h3>🚩 Пульт Стартового судна ГК и Протокол №2 (ППГ Пр. 26, 27, 29, 30)</h3>" +
            "<div class='rrs-box' style='margin-bottom:8px;font-size:12px;'>" + lineInfo + "</div>" +
            "<div class='row-inline' style='margin-bottom:8px;flex-wrap:wrap;gap:6px;'>" +
            "<select id='st-race-sel' class='dark-input' style='width:110px;'>" + raceOpts + "</select>" +
            "<select id='st-flag-sel' class='dark-input' style='width:145px;'><option value='P'>Флаг P (Базовый)</option><option value='I'>Флаг I (Пр. 30.1)</option><option value='Z'>Флаг Z (20% Пр. 30.2)</option><option value='U'>Флаг U (Пр. 30.3)</option><option value='BLACK'>Чёрный флаг (Пр. 30.4)</option></select>" +
            "<button class='btn btn-success btn-sm' onclick=\"runStartProc(300)\">▶ Старт 5 мин (5-4-1-0)</button>" +
            "<button class='btn btn-primary btn-sm' onclick=\"runStartProc(180)\">▶ Старт 3 мин</button>" +
            "<button class='btn btn-warning btn-sm' onclick=\"logAndSendSignal('X','1 звук · Индив. отзыв','INDIVIDUAL_RECALL')\">🚩 Флаг X (Отзыв)</button>" +
            "<button class='btn btn-danger btn-sm' onclick=\"logAndSendSignal('1-й заменитель','2 звука · Общий отзыв','GENERAL_RECALL')\">⚠️ Общий отзыв</button></div>" +
            "<div class='row-inline' style='margin-bottom:8px;flex-wrap:wrap;gap:6px;'>" +
            "<input id='st-ocs-sail' class='dark-input' style='width:110px;' placeholder='Парус наруш.'>" +
            "<select id='st-ocs-code' class='dark-input' style='width:110px;'><option>OCS</option><option>ZFP</option><option>UFD</option><option>BFD</option></select>" +
            "<button class='btn btn-danger btn-xs' id='st-add-ocs-btn'>+ Внести заступ</button>" +
            "<button class='btn btn-primary btn-sm' id='st-send-sec-btn'>✅ Передать в Протокол №2 Секретаря</button></div>" +
            "<table class='sr-table'><thead><tr><th>Парус №</th><th>Код Пр.30</th><th>Примечание</th><th>Действие</th></tr></thead><tbody>" + (ocsRows || "<tr><td colspan='4' class='hint-lbl'>Нарушений стартовой линии не зафиксировано (Чистый старт).</td></tr>") + "</tbody></table></div>";
        document.getElementById("st-add-ocs-btn").onclick = function () {
            const s = document.getElementById("st-ocs-sail").value.trim().toUpperCase();
            if (!s) return;
            window._liveStartOcs.push({ sail: s, code: document.getElementById("st-ocs-code").value, note: "Фиксация ст. судьи" });
            renderSpecialistJudgeTab(box, "start_judge");
        };
        document.getElementById("st-send-sec-btn").onclick = async function () {
            const rid = Number(document.getElementById("st-race-sel").value || 1);
            const rows = (window._liveStartOcs || new Array()).map((r, i) => ({ row_order: i + 1, sail_number: r.sail, penalty_code: r.code, note: r.note }));
            await apiJson("/api/races/" + rid + "/protocols", { method: "POST", body: JSON.stringify({ protocol_type: "START", rows: rows }) });
            alert("Стартовый протокол №2 (" + rows.length + " наруш.) передан Секретарю!");
        };
        return;
    }
    return _origRenderSpecialist(box, roleKey);
};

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


const _prevRenderSpec3 = renderSpecialistJudgeTab;
renderSpecialistJudgeTab = async function (box, roleKey) {
    await _prevRenderSpec3(box, roleKey);
    if (roleKey === "finish_judge") {
        const sendBtn = document.getElementById("fn-send-sec-btn");
        if (sendBtn && sendBtn.parentElement && !document.getElementById("fn-pull-mob-btn")) {
            const b1 = document.createElement("button");
            b1.id = "fn-pull-mob-btn";
            b1.className = "btn btn-warning btn-sm";
            b1.textContent = "📥 С планшета финиша";
            b1.onclick = pullMobileFinishTaps;
            const b2 = document.createElement("button");
            b2.id = "fn-chk-str-btn";
            b2.className = "btn btn-secondary btn-sm";
            b2.textContent = "🧵 Проверка Пр. 28 (NSC)";
            b2.onclick = verifyFinishStringRule;
            sendBtn.parentElement.appendChild(b1);
            sendBtn.parentElement.appendChild(b2);
        }
    }
};

async function pullMobileFinishTaps() {
    const res = await apiJson("/api/v5/finish/mobile_taps").catch(() => ({ taps: new Array() }));
    const taps = (res.taps || new Array()).reverse();
    if (!taps.length) return alert("Новых отсечек с планшета финишного судьи пока нет.");
    window._liveFinRows = window._liveFinRows || new Array();
    let added = 0;
    taps.forEach(t => {
        const s = (t.sail_number || "").toUpperCase();
        if (s && !window._liveFinRows.some(x => x.sail === s)) {
            window._liveFinRows.push({ sail: s, boat_class: "Оптимист", clock: t.note || "00:00:00", et: "Планшет", code: "" });
            added++;
        }
    });
    renderFinishRows();
    alert("Загружено с планшета финиша: " + added + " яхт!");
}

async function verifyFinishStringRule() {
    const rows = window._liveFinRows || new Array();
    const boats = Object.values((lastState && lastState.boats) || {});
    let warnCnt = 0;
    for (let i = 0; i < rows.length; i++) {
        const b = boats.find(x => (x.sail_number || "").toUpperCase() === rows[i].sail);
        const pts = (b && boatTrails[b.client_id]) ? boatTrails[b.client_id].map(p => ({ lat: p[0], lon: p[1] })) : new Array();
        if (pts.length >= 2) {
            const chk = await apiJson("/api/tracks/verify_string/" + encodeURIComponent(b.client_id), { method: "POST", body: JSON.stringify({ points: pts, sequence: ["mark_1", "mark_2"] }) }).catch(() => ({ valid: true }));
            if (!chk.valid && chk.code === "NSC") { rows[i].code = "NSC"; warnCnt++; }
        }
    }
    renderFinishRows();
    alert(warnCnt ? ("Обнаружено нарушений Пр. 28 (NSC): " + warnCnt) : "Все финишировавшие яхты прошли знаки по Правилу верёвочки чисто!");
}



const _origRenderJudgeZoneForSteward = renderV5JudgeZone;
renderV5JudgeZone = async function () {
    await _origRenderJudgeZoneForSteward();
    const sub = document.getElementById("v5-judge-subbody");
    if (!sub || !sub.previousElementSibling) return;
    const bar = sub.previousElementSibling;
    if (!document.getElementById("btn-role-steward")) {
        const b = document.createElement("button");
        b.id = "btn-role-steward";
        b.className = "btn btn-sm " + (activeJudgeRoleTab === "steward" ? "btn-primary" : "btn-secondary");
        b.textContent = "🧑‍⚖️ Судья при участниках";
        b.onclick = function () { activeJudgeRoleTab = "steward"; renderV5JudgeZone(); };
        bar.insertBefore(b, bar.lastElementChild);
    }
    if (activeJudgeRoleTab === "steward") await renderStewardRoleTab(sub);
};
async function renderStewardRoleTab(box) {
    const sw = await apiJson("/api/v5/steward/swaps/" + activeRegattaId + "?boats_count=5").catch(() => ({ heats: new Array(), total_crews: 0 }));
    const heats = sw.heats || new Array();
    const cards = heats.map(h => {
        const rows = (h.assignments || new Array()).map(a => "<tr><td><b>Корпус №" + a.boat_num + "</b></td><td><b>" + a.sail_number + "</b></td><td>" + a.helm_name + "</td><td><input type='checkbox' checked> На воде</td></tr>").join("");
        return "<div class='panel-section' style='margin-bottom:8px;'><h4>" + h.stage + "</h4><table class='sr-table'><thead><tr><th>Лодка</th><th>Парус экипажа</th><th>Рулевой</th><th>Посадка</th></tr></thead><tbody>" + rows + "</tbody></table></div>";
    }).join("");
    box.innerHTML = "<div class='panel-section'><div class='section-header'><h3>🧑‍⚖️ Судья при участниках · Лист пересадок (Экипажей: " + (sw.total_crews || 0) + " на 5 лодках)</h3>" +
        "<button class='btn btn-primary btn-xs' onclick='publishSwapsToLocker()'>📢 Вывесить лист пересадок в Раздевалку</button></div>" +
        (cards || "<span class='hint-lbl'>Добавьте участников в класс «Луч» у Секретаря для расчёта пересадок.</span>") + "</div>";
}
async function publishSwapsToLocker() {
    await apiJson("/api/v5/notices/" + activeRegattaId, { method: "POST", body: JSON.stringify({ title: "Лист пересадок экипажей (Класс Луч)", body_text: "Опубликовано расписание 2 квалификационных кругов и финалов (Золотой 1–6 / Серебряный 7–11) на 5 корпусах." }) });
    alert("Лист пересадок опубликован на Доске объявлений и в Раздевалке!");
}
const _origCjArchiveHook = renderChiefJudgeTab;
renderChiefJudgeTab = async function (box) {
    await _origCjArchiveHook(box);
    const bar = document.createElement("div");
    bar.className = "panel-section";
    bar.style.marginTop = "12px";
    bar.innerHTML = "<div class='section-header'><h3>📦 Завершение регаты и Выгрузка итогового пакета документов ВФПС на сервер</h3>" +
        "<button class='btn btn-danger btn-sm' onclick='archiveAndCloseCurrentRegatta()'>📁 Завершить регату и сформировать пакет в папку</button></div>" +
        "<div id='cj-arch-res' class='hint-lbl'>Сохраняет все протоколы (.docx, .html, .csv), журнал сигналов ГК, отчёты ПК и МК в папку regatta_archives/ на сервере.</div>";
    box.appendChild(bar);
};
async function archiveAndCloseCurrentRegatta() {
    const res = await apiJson("/api/v5/regattas/archive_close/" + activeRegattaId, { method: "POST" });
    const out = document.getElementById("cj-arch-res");
    if (out) out.innerHTML = "<b style='color:#4ade80;'>✔ Регата завершена! Пакет документов сохранён в:</b> <code>" + res.archive_folder + "</code><br>Файлы: " + (res.files || new Array()).join(", ");
}

window.exportTelegramDigestUI = async function() {
  const rid = (typeof activeRegattaId !== 'undefined' && activeRegattaId) ? activeRegattaId : 1;
  const cid = ((document.getElementById('su-coach-filter') || {}).value || 'ALL').trim() || 'ALL';
  const res = await apiJson('/api/v5/vault/telegram_digest/' + rid, { method: 'POST', body: JSON.stringify({ coach_id: cid }) });
  if (res && res.text) {
    if (navigator.clipboard) { navigator.clipboard.writeText(res.text).catch(() => {}); }
    alert('— ? Infinix:\n' + res.vault_path + '\n\n' + res.text);
  }
};
window.flushOfflineWaterQueue = async function() {
  const rid = (typeof activeRegattaId !== 'undefined' && activeRegattaId) ? activeRegattaId : 1;
  const q = JSON.parse(localStorage.getItem('parus_water_offline_q') || '[]');
  if (!q.length) return alert('—-Трек устройства ▾?? —.');
  const res = await apiJson('/api/v5/offline/sync_queue/' + rid, { method: 'POST', body: JSON.stringify({ events: q }) });
  if (res && res.ok) {
    localStorage.setItem('parus_water_offline_q', '[]');
    alert('Трек устройства ▾— ? —: ' + res.applied);
  }
};

window._suRid = function() {
  return (typeof activeRegattaId !== 'undefined' && activeRegattaId) ? activeRegattaId : 1;
};
window.suTeamRaceLive = async function() {
  const fmt = prompt('— D (4x4 — 3x3):', '4x4') || '4x4';
  const defOrder = fmt.trim() === '3x3' ? 'Y,Y,B,Y,B,B' : 'Y,B,B,Y,Y,B,B,Y';
  const raw = prompt('Трек устройства ▾— — — —:', defOrder);
  if (!raw) return;
  const finish_teams = raw.split(',').map(x => x.trim().toUpperCase()).filter(Boolean);
  const r = await apiJson('/api/v5/team_race/live_finish/' + window._suRid(), {
    method: 'POST',
    body: JSON.stringify({ format: fmt.trim(), team_a: 'Y', team_b: 'B', finish_teams, save: true })
  });
  alert('—. D (' + r.format + '): Y=' + r.scores.Y + ' / B=' + r.scores.B + '\n—: ' + r.winner + '\n—: ' + r.mathematically_irreversible);
};
window.suValidateFormat = async function() {
  const crews = Number(prompt('— / —:', '80') || 80);
  const rounds = Number(prompt('/ — ? —:', '2') || 2);
  const zones = Number(prompt('— (—):', '2') || 2);
  const r = await apiJson('/api/v5/match/validate_format', {
    method: 'POST',
    body: JSON.stringify({ crews, rounds, zones, matches_per_zone_day: 24, crew_size: 2, max_days: 2 })
  });
  alert('—: ' + r.blocked + ' | —: ' + r.matches_total + ' | — —: ' + r.estimated_days + '\n—: ' + r.recommended_format.groups + ' ??. ?? ' + r.recommended_format.crews_per_group);
};
window.suQrCheckin = async function() {
  const hull_qr = prompt('QR / Трек устройства ▾? —:', 'QR-470-07');
  if (!hull_qr) return;
  const inspection_status = prompt('— (OK / CRACK / TORN_SHEET / BROKEN_GEAR):', 'OK') || 'OK';
  const inspection_note = prompt('?Применить вид—:', '') || '';
  const r = await apiJson('/api/v5/match/qr_checkin/' + window._suRid(), {
    method: 'POST',
    body: JSON.stringify({ flight_no: 1, hull_qr, boat_class: '470', inspection_status, inspection_note, umpire_id: 'UMP-1' })
  });
  window._lastFlightRecId = r.flight_record_id;
  alert('— #' + r.flight_record_id + ': ' + r.hull_qr + ' [' + r.inspection_status + ']');
};
window.suUmpireHandoff = async function() {
  const fid = Number(prompt('ID — —:', String(window._lastFlightRecId || 1)) || 1);
  const next_umpire_id = prompt('Трек устройства ▾— (ID):', 'UMP-2');
  if (!next_umpire_id) return;
  const r = await apiJson('/api/v5/match/umpire_handoff/' + window._suRid() + '/' + fid, {
    method: 'POST',
    body: JSON.stringify({ next_umpire_id })
  });
  alert('Трек устройства ▾—: — #' + r.flight_record_id + ' -> ' + r.umpire_id);
};
window.suCheckDrift = async function() {
  const lat = Number(prompt('??Применить вид— M1:', '56.089720') || 56.089720);
  const lon = Number(prompt('??Применить вид— M1:', '60.730222') || 60.730222);
  const r = await apiJson('/api/v5/course/check_drift/' + window._suRid(), {
    method: 'POST',
    body: JSON.stringify({ mark_code: 'mark_1', lat, lon, threshold_m: 15.0, note: 'Трек устройства ▾? ??' })
  });
  alert('— ' + r.mark_code + ': ' + r.drift_m + ' ? (— ' + r.drift_bearing_deg + '?)\n— >15 ?: ' + r.alert_over_15m);
};
window.suBuildRrs62 = async function() {
  const hull_qr = prompt('QR (— — — — —):', '') || '';
  const r = await apiJson('/api/v5/pk/rrs62_card/' + window._suRid(), {
    method: 'POST',
    body: JSON.stringify({ hull_qr })
  });
  alert(r.rule + '\n—/— —: ' + r.mark_replace_events.length + '\nТрек устройства ▾—: ' + r.changeover_damage_events.length);
};

/* <div id='su-ops6-bar' style='display:flex;flex-wrap:wrap;gap:5px;align-items:center;margin-top:6px;padding:6px;background:#070c16;border:1px solid #334155;border-radius:3px;'><button class='btn btn-primary btn-xs' onclick='window.suTeamRaceLive()'>Прил. D 4x4/3x3</button><button class='btn btn-warning btn-xs' onclick='window.suValidateFormat()'>Применить вид—</button><button class='btn btn-success btn-xs' onclick='window.suQrCheckin()'>QR-приёмка</button><button class='btn btn-secondary btn-xs' onclick='window.suUmpireHandoff()'>Трек устройства ▾—</button><button class='btn btn-danger btn-xs' onclick='window.suCheckDrift()'>Дрейф буя &gt;15м</button><button class='btn btn-primary btn-xs' onclick='window.suBuildRrs62()'>Карточка RRS 62</button></div> */
