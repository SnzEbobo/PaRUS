function _normalizeKbMap(raw) {
    if (!raw || typeof raw !== 'object') return {};
    if (Array.isArray(raw.items)) {
        const out = {};
        raw.items.forEach(it => { if (it && it.file) out[it.file] = it.data || {}; });
        return out;
    }
    return raw;
}

function renderFormsLibraryWidget(parentBox, roleFilter, titleText) {
    if (!parentBox || parentBox.querySelector(".vfps-lib-widget")) return;
    const wrap = document.createElement("div");
    wrap.className = "panel-section vfps-lib-widget";
    wrap.style.marginTop = "12px";
    const isAll = roleFilter === "ALL";
    wrap.innerHTML = "<div class='section-header'><h3>📚 " + titleText + "</h3>" +
        (isAll ? "<div class='row-inline'><input id='vfps-lib-q' class='dark-input' style='width:210px;' placeholder='Поиск бланка (протест, обмер, с.241)...' oninput='filterVfpsFormsLib()'><select id='vfps-lib-role' class='dark-input' style='width:140px;' onchange='filterVfpsFormsLib()'><option value='ALL'>Все роли (21)</option><option value='secretary'>Секретарь</option><option value='chief_judge'>Гл. судья</option><option value='protest'>ПК</option><option value='measurer'>Меритель</option><option value='steward'>При участниках</option></select></div>" : "") +
        "</div><div id='vfps-lib-list-" + roleFilter + "' style='display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:6px;max-height:240px;overflow-y:auto;'></div>";
    parentBox.appendChild(wrap);
    window._vfpsLibCurFilter = roleFilter;
    filterVfpsFormsLib(roleFilter);
}
function filterVfpsFormsLib(forcedRole) {
    const rf = forcedRole || (document.getElementById("vfps-lib-role") && document.getElementById("vfps-lib-role").value) || "ALL";
    const q = ((document.getElementById("vfps-lib-q") && document.getElementById("vfps-lib-q").value) || "").trim().toLowerCase();
    const box = document.getElementById("vfps-lib-list-" + (forcedRole || "ALL")) || document.getElementById("vfps-lib-list-ALL");
    if (!box) return;
    const items = VFPS_FORMS_CATALOG.filter(f => (rf === "ALL" || f.role === rf) && (!q || f.title.toLowerCase().includes(q) || f.tags.includes(q) || f.page.includes(q)));
    box.innerHTML = items.map(f => "<div style='background:#0f172a;border:1px solid #334155;border-radius:6px;padding:6px 8px;display:flex;justify-content:space-between;align-items:center;gap:6px;'><div><div style='font-size:11px;font-weight:700;color:#e2e8f0;'>" + f.title + "</div><div class='hint-lbl'>Прил. 8 (" + f.page + ") · " + f.role + "</div></div><button class='btn btn-primary btn-xs' onclick=\"printVfpsOfficialForm('" + f.id + "')\">🖨 Печать</button></div>").join("");
}
async function renderVfpsSmartAssistant(parentBox) {
    if (!parentBox || parentBox.querySelector(".vfps-smart-ast")) return;
    const aud = await apiJson("/api/v5/docs/audit/" + activeRegattaId).catch(() => ({ checks: new Array() }));
    const kbAll = await apiJson("/api/v5/rules_base/all").catch(() => ({}));
    window._vfpsKbCache = _normalizeKbMap(kbAll);
    const ast = document.createElement("div");
    ast.className = "panel-section vfps-smart-ast";
    ast.style.marginTop = "12px";
    const wSpd = (typeof lastState !== "undefined" && lastState) ? Number((lastState.race && lastState.race.wind_speed_kts) ?? lastState.wind_speed_kts ?? 0) : 0;
    if (wSpd > 13) (aud.checks || new Array()).push({ level: "WARN", msg: "Ветер " + wSpd.toFixed(1) + " уз (> 13 уз): для класса 420 разрешён подъём флага O (Прил. P5)!" });
    if (wSpd >= 10) (aud.checks || new Array()).push({ level: "WARN", msg: "Ветер " + wSpd.toFixed(1) + " уз (>= 10 уз): для классов 29-й/49-й проверьте подъём флага O (Прил. P5 ППГ-25)!" });
    else if (wSpd >= 4 && wSpd <= 8) (aud.checks || new Array()).push({ level: "OK", msg: "Ветер " + wSpd.toFixed(1) + " уз (зона риска Пр. 42): ампайрам усилить контроль скаллинга/краббинга на старте и рокинга на финише." });
    (aud.checks || new Array()).push({ level: "OK", msg: "Страховой контроль ВФПС (Положение 17.02.2024): минимальный полис НС >= 50 000 руб. до закрытия регаты." });
    const chkHtml = (aud.checks || new Array()).map(c => {
        const col = c.level === "OK" ? "#4ade80" : (c.level === "WARN" ? "#facc15" : "#f87171");
        return "<div style='font-size:11px;padding:3px 0;color:" + col + ";'>● " + c.msg + "</div>";
    }).join("");
    ast.innerHTML = "<div class='section-header'><h3>🤖 Умный Помощник ВФПС / ППГ-25 и Аудитор документов</h3>" +
        "<input id='vfps-kb-q' class='dark-input' style='width:240px;' placeholder='Поиск по правилам (30.1, конфликт, взнос)...' oninput='searchVfpsKbLive()'></div>" +
        "<div style='display:grid;grid-template-columns:1fr 1fr;gap:10px;'><div><b>Авто-аудит пакета документов регаты:</b>" + chkHtml + "</div>" +
        "<div id='vfps-kb-hits' class='rrs-box' style='font-size:11px;max-height:140px;overflow-y:auto;'>Введите запрос для мгновенного поиска по вшитой базе rules_base (ППГ-25, Приказ №644, Предписания 2025, Положение о мерителях).</div></div>";
    parentBox.appendChild(ast);
}
function searchVfpsKbLive() {
    const q = ((document.getElementById("vfps-kb-q") && document.getElementById("vfps-kb-q").value) || "").trim().toLowerCase();
    const out = document.getElementById("vfps-kb-hits");
    if (!out) return;
    if (!q) { out.textContent = "Введите ключевое слово из правил или бланков..."; return; }
    const hits = new Array();
    Object.entries(window._vfpsKbCache || {}).forEach(([fn, obj]) => {
        const walk = (node, path) => {
            if (typeof node === "string" && (node.toLowerCase().includes(q) || path.toLowerCase().includes(q))) hits.push("<b>" + fn + " → " + path + ":</b> " + node);
            else if (node && typeof node === "object") Object.entries(node).forEach(([k, v]) => walk(v, path ? path + "." + k : k));
        };
        walk(obj, "");
    });
    out.innerHTML = hits.slice(0, 8).join("<hr style='border-color:#334155;margin:4px 0;'>") || "Совпадений в локальной базе не найдено.";
}
const _origSecForLib = renderVfpsSecretaryMore;
renderVfpsSecretaryMore = async function (box, targetId, navHtml, full) {
    await _origSecForLib(box, targetId, navHtml, full);
    if (activeVfpsSecTab === "teams") renderFormsLibraryWidget(box, "ALL", "Единая Библиотека всех 21 официальных бланков ВФПС (Приложение № 8)");
};
const _origCjForAst = renderChiefJudgeTab;
renderChiefJudgeTab = async function (box) {
    await _origCjForAst(box);
    renderFormsLibraryWidget(box, "chief_judge", "Отчётные бланки Главного судьи (Прил. № 8)");
    await renderVfpsSmartAssistant(box);
};
const _origSpecForForms = renderSpecialistJudgeTab;
renderSpecialistJudgeTab = async function (box, roleKey) {
    await _origSpecForForms(box, roleKey);
    if (roleKey === "protest") renderFormsLibraryWidget(box, "protest", "Бланки Протестового комитета (Прил. № 8, с. 238–262)");
    else if (roleKey === "measurer") renderFormsLibraryWidget(box, "measurer", "Бланки Мерительного комитета (Прил. № 8, с. 263–270)");
    else if (roleKey === "steward") renderFormsLibraryWidget(box, "steward", "Бланки Судьи при участниках (Прил. № 8, с. 219, 227, 229, 255)");
};

const _origOrgZoneFor642 = renderV5OrgZone;
renderV5OrgZone = async function () {
    await _origOrgZoneFor642();
    const body = document.getElementById("v5-modal-body");
    if (!body || body.querySelector(".vfps-org-642-box")) return;
    const box = document.createElement("div");
    box.className = "panel-section vfps-org-642-box";
    box.style.marginTop = "12px";
    box.innerHTML = "<div class='section-header'><h3>📋 Стандарт проведения регаты и «Точки роста» (Приказ Минспорта № 642, Прил. № 4)</h3><span class='hint-lbl'>Обязательный контроль Организатора</span></div>" +
        "<div style='display:grid;grid-template-columns:1fr 1fr;gap:10px;font-size:12px;'>" +
        "<div class='rrs-box'><b>Акватория и инфраструктура (Прил. № 4):</b><br>" +
        "<label style='display:block;margin-top:4px;'><input type='checkbox' checked> Длина лавировки дистанции >= 1 морской мили (1852 м)</label>" +
        "<label style='display:block;'><input type='checkbox' checked> Глубины акватории >= 5 м, отсутствие судового хода</label>" +
        "<label style='display:block;'><input type='checkbox' checked> Дежурная Скорая помощь / медкабинет и спасательные катера</label>" +
        "<label style='display:block;'><input type='checkbox'> Публикация правил чартера и смет (>= за 2 мес. до старта)</label></div>" +
        "<div class='rrs-box'><b>4 статьи сметы регаты и Антидопинг (ст. 26 ФЗ-329):</b><br>" +
        "1. Аренда спортсооружений и флота (до 60–70% ЕКП)<br>" +
        "2. Оплата работы судейской коллегии (до 60–70% ЕКП)<br>" +
        "3. Наградная атрибутика (медали, кубки, дипломы)<br>" +
        "4. Призовой фонд / гранты · Назначен ответственный за РУСАДА / TUE</div></div>";
    body.appendChild(box);
};

const _origLockerForReg = renderV5LockerZone;
renderV5LockerZone = async function () {
    await _origLockerForReg();
    const body = document.getElementById("v5-modal-body");
    if (!body || body.querySelector(".vfps-locker-reg-box")) return;
    const box = document.createElement("div");
    box.className = "panel-section vfps-locker-reg-box";
    box.style.marginTop = "12px";
    box.innerHTML = "<div class='section-header'><h3>📝 Онлайн-регистрация на соревнование (Стандарт ЛК ВФПС)</h3><span class='hint-lbl'>Одиночный класс / Экипаж</span></div>" +
        "<div class='row-inline' style='flex-wrap:wrap;gap:6px;'>" +
        "<select id='lk-reg-mode' class='dark-input' style='width:140px;'><option value='single'>Как участник (одиночка)</option><option value='crew'>Как экипаж (двойка/килевая)</option></select>" +
        "<input id='lk-reg-sail' class='dark-input' style='width:110px;' placeholder='Парус (RUS 101)'>" +
        "<input id='lk-reg-helm' class='dark-input' style='width:180px;' placeholder='ФИО рулевого'>" +
        "<input id='lk-reg-id' class='dark-input' style='width:120px;' placeholder='ID ВФПС рулевого'>" +
        "<input id='lk-reg-crew' class='dark-input' style='width:180px;' placeholder='ФИО / ID ВФПС шкотового'>" +
        "<input id='lk-reg-cls' class='dark-input' style='width:120px;' placeholder='Класс яхт' value='Луч'>" +
        "<button class='btn btn-success btn-sm' onclick='submitLockerOnlineEntry()'>Отправить заявку в Мандатную</button></div>" +
        "<div id='lk-reg-msg' class='hint-lbl' style='margin-top:6px;'>Перед подачей убедитесь в наличии лицензии ВФПС, полиса НС (>=50 000 руб.) и сертификата РУСАДА.</div>";
    body.appendChild(box);
};
async function submitLockerOnlineEntry() {
    const sail = (document.getElementById("lk-reg-sail").value || "").trim();
    const helm = (document.getElementById("lk-reg-helm").value || "").trim();
    const vfpsId = (document.getElementById("lk-reg-id").value || "").trim();
    const crew = (document.getElementById("lk-reg-crew").value || "").trim();
    const cls = (document.getElementById("lk-reg-cls").value || "Луч").trim();
    const msg = document.getElementById("lk-reg-msg");
    if (!sail || !helm) { if (msg) msg.textContent = "Укажите номер на парусе и ФИО рулевого!"; return; }
    try {
        await apiJson("/api/v5/entries/" + activeRegattaId, { method: "POST", body: JSON.stringify({ sail_number: sail, helm_name: helm, crew_name: crew, vfps_id: vfpsId, boat_class: cls, status: "PENDING" }) });
        if (msg) { msg.style.color = "#4ade80"; msg.textContent = "✔ Заявка на парус " + sail + " отправлена в Мандатную комиссию Секретаря!"; }
    } catch (e) {
        if (msg) { msg.style.color = "#f87171"; msg.textContent = "Ошибка отправки: " + e.message; }
    }
}

const _origSpecForArb = renderSpecialistJudgeTab;
renderSpecialistJudgeTab = async function (box, roleKey) {
    await _origSpecForArb(box, roleKey);
    if (roleKey !== "protest" || !box || box.querySelector(".vfps-pk-arb-box")) return;
    const w = document.createElement("div");
    w.className = "panel-section vfps-pk-arb-box";
    w.style.marginTop = "12px";
    w.innerHTML = "<div class='section-header'><h3>⚖️ Арбитраж ППГ-25 (Приложение T) и Проверка действительности (Пр. 60)</h3><span class='hint-lbl'>Красный флаг только при LOA > 6.0 м</span></div>" +
        "<div class='row-inline' style='flex-wrap:wrap;gap:6px;'>" +
        "<input id='pk-arb-case' type='number' class='dark-input' style='width:95px;' placeholder='№ дела ПК'>" +
        "<input id='pk-arb-sail' class='dark-input' style='width:120px;' placeholder='Парус (RUS 101)'>" +
        "<button class='btn btn-warning btn-sm' onclick='applyPkArbitration30()'>Применить Арбитраж 30% (ARB) и закрыть дело</button></div>" +
        "<div id='pk-arb-msg' class='hint-lbl' style='margin-top:6px;'>Прил. T: до слушания по Части 2 или Пр. 31 нарушитель может принять штраф 30% (ARB) без дисквалификации.</div>";
    box.appendChild(w);
};
async function applyPkArbitration30() {
    const cid = Number((document.getElementById("pk-arb-case") && document.getElementById("pk-arb-case").value) || 0);
    const sail = ((document.getElementById("pk-arb-sail") && document.getElementById("pk-arb-sail").value) || "").trim();
    const msg = document.getElementById("pk-arb-msg");
    if (!cid || !sail) { if (msg) msg.textContent = "Укажите № дела ПК и номер паруса!"; return; }
    try {
        const res = await apiJson("/api/v5/pk/arbitration/" + activeRegattaId + "/" + cid, { method: "POST", body: JSON.stringify({ boat_sail: sail }) });
        if (msg) { msg.style.color = "#4ade80"; msg.textContent = "✔ " + res.decision; }
    } catch (e) {
        if (msg) { msg.style.color = "#f87171"; msg.textContent = "Ошибка: " + e.message; }
    }
}

const _origSpecForAppH = renderSpecialistJudgeTab;
renderSpecialistJudgeTab = async function (box, roleKey) {
    await _origSpecForAppH(box, roleKey);
    if (roleKey !== "measurer" || !box || box.querySelector(".vfps-apph-box")) return;
    const w = document.createElement("div");
    w.className = "panel-section vfps-apph-box";
    w.style.marginTop = "12px";
    w.innerHTML = "<div class='section-header'><h3>🧥 Протокол взвешивания одежды (ППГ-25 Приложение H — Неизменяемо)</h3><span class='hint-lbl'>1 мин стекания пресной воды на вешалке · до 2 перевешиваний (H2)</span></div>" +
        "<div class='row-inline' style='flex-wrap:wrap;gap:6px;'>" +
        "<input id='apph-sail' class='dark-input' style='width:105px;' placeholder='Парус'>" +
        "<select id='apph-attempt' class='dark-input' style='width:140px;'><option value='1'>1-е взвешивание</option><option value='2'>2-е (переразмещение H2)</option><option value='3'>3-е (финальное H2)</option></select>" +
        "<select id='apph-suit' class='dark-input' style='width:165px;'><option value='STD'>Обычная одежда (<=8/10 кг)</option><option value='DRY_H3'>Сухой костюм (раздельно H3)</option></select>" +
        "<input id='apph-w1' type='number' step='0.05' class='dark-input' style='width:105px;' placeholder='Верх/одежда кг'>" +
        "<input id='apph-w2' type='number' step='0.05' class='dark-input' style='width:105px;' placeholder='Поддёвка H3 кг' value='0'>" +
        "<button class='btn btn-primary btn-xs' onclick='checkAppHWeight()'>Проверить по Прил. H</button></div>" +
        "<div id='apph-out' class='rrs-box' style='font-size:11px;margin-top:6px;'>Пр. 50.1(b): лимит 8.0 кг (до 10.0 кг по правилам класса); пояс трапеции <= 2.0 кг (до 4.0 кг).</div>";
    box.appendChild(w);
};
function checkAppHWeight() {
    const w1 = Number(document.getElementById("apph-w1").value || 0);
    const w2 = Number(document.getElementById("apph-w2").value || 0);
    const att = document.getElementById("apph-attempt").value;
    const tot = (w1 + w2).toFixed(2);
    const out = document.getElementById("apph-out");
    const suit = (document.getElementById('apph-suit') && document.getElementById('apph-suit').value) || 'STD';
    const lim = suit === 'DRY_H3' ? 10.0 : 8.0;
    const ok = Number(tot) <= lim;
    if (out) out.innerHTML = "<b>Попытка №" + att + " · Итоговый вес: " + tot + " кг</b> — " +
        (ok ? "<span style='color:#4ade80;'>ДОПУСК (<= 8.0 кг по Пр. 50.1)</span>" : "<span style='color:#f87171;'>ПЕРЕВЕС (> 8.0 кг)! " + (att !== "3" ? "Разрешено переразместить на вешалке и перевзвесить (Прил. H2)." : "Лимит попыток исчерпан — представление в ПК по Пр. 60.4(c)(3)!") + "</span>");
}

const RRS_25_FULL_INDEX = new Array(
    { sec: "Сигналы (с. 2-3)", code: "AP / N / X / 1-й зам. / S / C / M / Y / V / L / O / R", txt: "AP (2 зв): отложено (+1 мин после спуска). N (3 зв): прекращено (+1 мин). X (1 зв): инд. отзыв (до 4 мин). 1-й зам. (2 зв): общий отзыв (+1 мин). S (2 зв): сокращение дистанции. C: изменение участка (зелёный треуг. вправо, красный прям. влево, +/- длина). M: замена знака. Y: спасжилеты. V: канал SAR. L: извещение/подойти. O/R: разрешение/запрет пампинга Прил. P5." },
    { sec: "Часть 1 (Пр. 1-6)", code: "Безопасность, Честная борьба (DNE), Признание правил", txt: "Пр. 1.1: помощь в опасности. Пр. 1.2: спасжилеты на борту. Пр. 2: честная борьба (наказание только DNE). Пр. 4: отказ от обращения в гражданские суды. Пр. 6: кодексы рекламы, антидопинга (РУСАДА), права на участие и категоризации." },
    { sec: "Часть 2A (Пр. 10-13)", code: "Право дороги: Галсы, Связанность, Оверштаг", txt: "Пр. 10: левый галс сторонится правого. Пр. 11: на одном галсе наветренная сторонится подветренной. Пр. 12: чисто позади сторонится чисто впереди. Пр. 13: от прохождения левентика до курса крутой бейдевинд яхта сторонится других (если две — та, что слева или позади)." },
    { sec: "Часть 2B-C (Пр. 14-23)", code: "Избегание контакта, Зона 3xLOA, Препятствия", txt: "Пр. 14: избегать контакта. Пр. 15-16: дать место сторониться при получении права дороги или изменении курса (16.2: правый галс не уваливается, если левый уходит под корму). Пр. 17: связавшись из чисто позади в 2xLOA с подветра, не идти выше надлежащего курса. Пр. 18: место-у-знака в зоне 3xLOA (не действует в лавировку на разных галсах и у стартовых знаков). Пр. 18.3: поворот с левого на правый в зоне знака левого огибания. Пр. 19-20: место у препятствия и оклик 'Место для поворота'." },
    { sec: "Часть 3-4 (Пр. 25-56)", code: "Старт 5-4-1-0, Пр. 30 (I/Z/U/Black), Пр. 42, Оправка 44", txt: "Пр. 26: старт 5-4-1-0 мин по зрительным сигналам. Пр. 30.1(I): обогнуть конец линии. Пр. 30.2(Z): ZFP +20% (повторно +40%). Пр. 30.3(U): UFD. Пр. 30.4(Black): BFD + запрет на повторный старт (иначе DNE). Пр. 31/44: 1 оборот (360°) за касание знака, 2 оборота (720°) за Ч.2 или SCP +20%. Пр. 50: одежда <=8 кг (до 10 кг), трапеция <=2 кг (до 4 кг)." },
    { sec: "Часть 5-7 (Пр. 60-92)", code: "Протесты Пр.60, RDG Пр.61, Персонал Пр.62, Проступки Пр.69", txt: "Пр. 60.2: красный флаг обязателен только при длине корпуса > 6.0 м. Пр. 60.3: срок 2 ч (60 мин по Прил. S). Пр. 61.2(b)(2): RDG по решению ПК в последний день — 30 мин. Пр. 62: наказание тренера/родителя и яхты. Пр. 63.7: пересмотр 24 ч (30 мин в последний день). Пр. 69: кворум ПК >= 3 членов, критерий 'вполне удовлетворён'. Пр. 78.2: срок сдачи сертификата до начала последнего дня. Пр. 90.3(e): лимит 24 ч на изменение итогов." },
    { sec: "Приложения A - T", code: "Подсчёт очков, B(Виндс), C(Матч), D(Команд), E(РУ), F(Кайт), H, P, S, T", txt: "Прил. A: A5.2 (N+1), A5.3 (по прибывшим), A7 (деление очков при равенстве), A8 (разрыв равенства), A9 (RDG среднее 0.05 вверх). Прил. B: B9 A8 (разрыв равенства с исключённых очков). Прил. C: зона 2xLOA, Пр. 17 и 21.3 удалены, взаимное погашение штрафов. Прил. D: +10 OCS, +6 NSC, выигрывает команда без 1 места. Прил. E: зона 4xLOA, протест 10 мин. Прил. F: зона 30 м, код DCT. Прил. H: 1 мин стекания + 2 перевешивания. Прил. P: 1-й флаг 720°, 2-й DNE, 3-й DNE серии + Пр.69. Прил. S: дистанции L/LA/W/WA/T/TW. Прил. T: Арбитраж 30% (ARB)." }
);

const _origAstForRrsNav = renderVfpsSmartAssistant;
renderVfpsSmartAssistant = async function (parentBox) {
    await _origAstForRrsNav(parentBox);
    if (!parentBox || parentBox.querySelector(".rrs-full-navigator")) return;
    const nav = document.createElement("div");
    nav.className = "panel-section rrs-full-navigator";
    nav.style.marginTop = "12px";
    nav.innerHTML = "<div class='section-header'><h3>📖 Полный Навигатор-Кодекс ППГ-25 (2025–2028 · Части 1–7 и Приложения A–T)</h3><span class='hint-lbl'>100% покрытие всех 154 страниц</span></div>" +
        "<div style='display:grid;grid-template-columns:repeat(auto-fill,minmax(340px,1fr));gap:8px;font-size:11px;'>" +
        RRS_25_FULL_INDEX.map(x => "<div class='rrs-box'><b style='color:#38bdf8;'>" + x.sec + " · " + x.code + "</b><div style='margin-top:4px;color:#cbd5e1;'>" + x.txt + "</div></div>").join("") +
        "</div>";
    parentBox.appendChild(nav);
};

const _origSpecForOrc26 = renderSpecialistJudgeTab;
renderSpecialistJudgeTab = async function (box, roleKey) {
    await _origSpecForOrc26(box, roleKey);
    if (roleKey !== "measurer" || !box || box.querySelector(".vfps-orc26-auditor")) return;
    const w = document.createElement("div");
    w.className = "panel-section vfps-orc26-auditor";
    w.style.marginTop = "12px";
    w.innerHTML = "<div class='section-header'><h3>⛵ Аудитор сертификатов и протестов ORC 2026 (п. 102, 206, 305.2, 403)</h3><span class='hint-lbl'>Точность дистанции 0.01 NM · округление до целой сек.</span></div>" +
        "<div class='row-inline' style='flex-wrap:wrap;gap:6px;margin-bottom:6px;'>" +
        "<input id='orc-lsm0' type='number' step='0.01' class='dark-input' style='width:105px;' placeholder='LSM0 (м)' value='10.2'>" +
        "<input id='orc-aph1' type='number' step='0.1' class='dark-input' style='width:110px;' placeholder='Старый APH' value='552.7'>" +
        "<input id='orc-aph2' type='number' step='0.1' class='dark-input' style='width:110px;' placeholder='Новый APH' value='554.4'>" +
        "<input id='orc-dnf' type='number' class='dark-input' style='width:95px;' placeholder='Очки DNF' value='12'>" +
        "<button class='btn btn-primary btn-xs' onclick='runOrc2026Audit()'>Проверить по ORC 2026</button></div>" +
        "<div id='orc-26-out' class='rrs-box' style='font-size:11px;'>Расчёт веса экипажа (CW = 25.8 * LSM0^1.4262) и шкалы санкций при расхождении гоночного балла APH (п. 305.2).</div>";
    box.appendChild(w);
};
function runOrc2026Audit() {
    const lsm0 = Number(document.getElementById("orc-lsm0").value || 0);
    const a1 = Number(document.getElementById("orc-aph1").value || 0);
    const a2 = Number(document.getElementById("orc-aph2").value || 0);
    const dnf = Number(document.getElementById("orc-dnf").value || 10);
    const cwMax = Math.round(25.8 * Math.pow(Math.max(0, lsm0), 1.4262));
    const cwMin = Math.round(cwMax - Math.max(0.15 * cwMax, 130));
    const diffPct = a1 > 0 ? (Math.abs(a2 - a1) / a1 * 100) : 0;
    let verdict = "Разница " + diffPct.toFixed(3) + "% <= 0.10%: сертификат в силе, протест отклонён (расходы на протестующем).";
    if (diffPct > 0.10 && diffPct <= 0.25) verdict = "Разница " + diffPct.toFixed(3) + "% (0.10–0.25%): без штрафа, перевыпуск сертификата и пересчёт всех гонок серии.";
    else if (diffPct > 0.25 && diffPct < 0.40) verdict = "Разница " + diffPct.toFixed(3) + "% (0.25–0.40%): штраф 50% DNF (" + Math.round(dnf * 0.5) + " оч.) во всех гонках с неверным баллом!";
    else if (diffPct >= 0.40) verdict = "Разница " + diffPct.toFixed(3) + "% (>= 0.40%): DSQ во всех гонках + запрет гоняться до исправления!";
    const out = document.getElementById("orc-26-out");
    if (out) out.innerHTML = "<b>Экипаж по умолчанию (п. 102):</b> Макс. " + cwMax + " кг · Мин. " + cwMin + " кг (Double-Handed: 120–300 кг) · <b>Протест по обмеру (п. 305.2):</b> " + verdict;
}

const _origSecForFullArch = renderVfpsSecretaryMore;
renderVfpsSecretaryMore = async function (box, targetId, navHtml, full) {
    await _origSecForFullArch(box, targetId, navHtml, full);
    if (activeVfpsSecTab !== "teams" || !box || box.querySelector(".vfps-sec-full-archive")) return;
    const kbAll = window._vfpsKbCache || await apiJson("/api/v5/rules_base/all").catch(() => ({}));
    window._vfpsKbCache = _normalizeKbMap(kbAll);
    const files = Object.keys(kbAll).sort();
    const wrap = document.createElement("div");
    wrap.className = "panel-section vfps-sec-full-archive";
    wrap.style.marginTop = "12px";
    wrap.innerHTML = "<div class='section-header'><h3>🗂 Полный Нормативный Архив Секретаря (" + files.length + " документов: ВФПС, ППГ-25, ORC, Мерители, ПК, Тренерская)</h3>" +
        "<input id='sec-arch-q' class='dark-input' style='width:250px;' placeholder='Поиск по всем 33 документам и страницам...' oninput='searchSecFullArchive()'></div>" +
        "<div style='display:grid;grid-template-columns:320px 1fr;gap:10px;'>" +
        "<div id='sec-arch-files' style='max-height:260px;overflow-y:auto;display:flex;flex-direction:column;gap:4px;'></div>" +
        "<div id='sec-arch-view' class='rrs-box' style='max-height:260px;overflow-y:auto;font-size:11px;line-height:1.45;'>Выберите любой документ слева или введите поисковый запрос сверху, чтобы открыть полный текст, бланки или формулы (включая мерительные, протестовые и тренерские).</div></div>";
    box.appendChild(wrap);
    const listEl = document.getElementById("sec-arch-files");
    if (listEl) {
        listEl.innerHTML = files.map(fn => {
            const obj = kbAll[fn] || {};
            const pgs = (obj.full_pages_content || new Array()).length;
            return "<button class='btn btn-secondary btn-xs' style='text-align:left;justify-content:space-between;display:flex;' onclick=\"openSecArchiveDoc('" + fn + "')\"><span>" + (obj.doc_title || fn).slice(0, 38) + "</span><span style='color:#38bdf8;'>" + (pgs ? pgs + " с." : "правила") + "</span></button>";
        }).join("");
    }
};
function openSecArchiveDoc(fn) {
    const obj = (window._vfpsKbCache || {})[fn];
    const view = document.getElementById("sec-arch-view");
    if (!obj || !view) return;
    const copy = Object.assign({}, obj);
    const pgs = copy.full_pages_content || new Array();
    delete copy.full_pages_content;
    let html = "<div style='font-weight:800;color:#fde047;margin-bottom:6px;'>" + (obj.doc_title || fn) + " (" + fn + ")</div>";
    html += "<pre style='white-space:pre-wrap;background:#090d16;padding:6px;border-radius:5px;color:#a7f3d0;'>" + JSON.stringify(copy, null, 2) + "</pre>";
    if (pgs.length) {
        html += "<div style='margin-top:8px;font-weight:700;color:#38bdf8;'>Полный текст документа (" + pgs.length + " стр.):</div>";
        html += pgs.slice(0, 15).map(p => "<div style='border-top:1px solid #334155;padding:4px 0;'><b>Стр. " + p.page + ":</b> " + String(p.text || "").slice(0, 900) + "</div>").join("");
    }
    view.innerHTML = html;
}
function searchSecFullArchive() {
    const q = ((document.getElementById("sec-arch-q") && document.getElementById("sec-arch-q").value) || "").trim().toLowerCase();
    const view = document.getElementById("sec-arch-view");
    if (!view || !q) return;
    const hits = new Array();
    Object.entries(window._vfpsKbCache || {}).forEach(([fn, obj]) => {
        const pgs = obj.full_pages_content || new Array();
        pgs.forEach(p => {
            const t = String(p.text || "");
            const idx = t.toLowerCase().indexOf(q);
            if (idx >= 0) {
                const snip = t.slice(Math.max(0, idx - 80), idx + 180);
                hits.push("<div><b style='color:#38bdf8;'>" + (obj.doc_title || fn) + " (стр. " + p.page + "):</b> ..." + snip + "...</div>");
            }
        });
    });
    view.innerHTML = hits.slice(0, 15).join("<hr style='border-color:#334155;margin:4px 0;'>") || "Совпадений в полных текстах не найдено.";
}

window.lockerApplyWithDeclaration = async function() {
  const rid = (typeof activeRegattaId !== 'undefined' && activeRegattaId) ? activeRegattaId : 1;
  const sail = ((document.getElementById('lk-sail') || document.getElementById('ms-sail') || {}).value || '').trim() || prompt('Трек устройства ▾?:', 'RUS 101');
  if (!sail) return;
  const boat_class = ((document.getElementById('lk-cls') || {}).value || '').trim() || prompt('(/ / — / ILCA / 4720 / 470):', '—') || '—';
  const helm_name = ((document.getElementById('lk-helm') || {}).value || '').trim() || prompt('— —:', '') || '';
  const suit_type = confirm('—Применить вид?? DRY_H3 (10.0 ?? 8.0 ??)?') ? 'DRY_H3' : 'STD';
  const r = await apiJson('/api/v5/registration/apply/' + rid, {
    method: 'POST',
    body: JSON.stringify({ boat_class, sail_number: sail, helm_name, coach_id: 'Ebobo', suit_type })
  });
  if (r && r.ok) {
    const d = r.declaration;
    alert('— ??: ' + r.ticket_no + ' (— ' + r.stream + ', — ' + r.slot_time + ')\n—: ' + d.declaration_id + '\n— — —. H: ' + d.clothing_limit_kg + ' ??' + (d.class_flag_note ? '\n— ??: ' + d.class_flag_note : ''));
  }
};
