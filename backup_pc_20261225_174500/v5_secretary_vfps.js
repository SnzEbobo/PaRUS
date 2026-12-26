let activeVfpsSecTab = "params", activeVfpsClassId = 0, activeVfpsRaceId = 0;
const _origLoadOfficeInto = loadOfficeDataInto;
loadOfficeDataInto = async function (targetId) {
    const box = document.getElementById(targetId);
    if (!box) return _origLoadOfficeInto(targetId);
    const full = await apiJson("/api/regattas/" + activeRegattaId + "/full");
    const reg = full.regatta || {}, classes = full.classes || new Array(), entries = full.entries || new Array(), races = full.races || new Array();
    if (!activeVfpsClassId && classes.length) activeVfpsClassId = classes[0].id;
    if (!activeVfpsRaceId && races.length) activeVfpsRaceId = races[0].id;
    const clsOpts = classes.map(c => "<option value='" + c.id + "' " + (c.id === activeVfpsClassId ? "selected" : "") + ">" + c.name + "</option>").join("");
    const navHtml = "<div class='row-inline' style='margin-bottom:10px;flex-wrap:wrap;gap:6px;background:#090d16;padding:6px;border-radius:8px;'>" +
        [["params", "1. Паспорт и ЕКП"], ["entries", "2. Мандатная ВФПС"], ["protocols", "3. Гонки и 4 Протокола"], ["standings", "4. Протокол ВФПС (2-строч.)"], ["teams", "5. Командный и Бланки ВФПС"]].map(([k, l]) => "<button class='btn btn-xs " + (activeVfpsSecTab === k ? "btn-primary" : "btn-secondary") + "' onclick=\"activeVfpsSecTab='" + k + "';loadOfficeDataInto('" + targetId + "')\">" + l + "</button>").join("") +
        "<select class='dark-input' style='width:150px;margin-left:auto;' onchange=\"activeVfpsClassId=Number(this.value);loadOfficeDataInto('" + targetId + "')\">" + clsOpts + "</select></div>";
    if (activeVfpsSecTab === "params") {
        box.innerHTML = navHtml + "<div class='panel-section'><h3>⚙️ Паспорт соревнования и Реквизиты официального бланка ВФПС</h3>" +
            "<div style='display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:8px;'>" +
            "<div><span class='hint-lbl'>Полное наименование соревнования</span><input id='sc-rname' class='dark-input' value='" + (reg.name || "").replace(/'/g, "&#39;") + "'></div>" +
            "<div><span class='hint-lbl'>Номер в ЕКП Минспорта</span><input id='sc-ekp' class='dark-input' value='" + (reg.ekp_number || "") + "' placeholder='20000000210540088'></div>" +
            "<div><span class='hint-lbl'>Место проведения (Субъект РФ, город)</span><input id='sc-place' class='dark-input' value='" + (reg.place || "") + "'></div>" +
            "<div><span class='hint-lbl'>Сроки проведения</span><input id='sc-dates' class='dark-input' value='" + (reg.dates || "") + "'></div>" +
            "<div><span class='hint-lbl'>Главный судья (Председатель ГК)</span><input id='sc-cj' class='dark-input' value='" + (reg.chief_judge_name || "") + "'></div>" +
            "<div><span class='hint-lbl'>Главный секретарь</span><input id='sc-cs' class='dark-input' value='" + (reg.chief_secretary_name || "") + "'></div></div>" +
            "<div class='row-inline'><button class='btn btn-success btn-sm' id='sc-save-reg'>💾 Сохранить реквизиты бланка ВФПС</button><input id='sc-new-cls' class='dark-input' style='width:180px;' placeholder='Новый зачёт (Луч-радиал)'><button class='btn btn-primary btn-sm' id='sc-add-cls'>+ Класс</button></div></div>";
        document.getElementById("sc-save-reg").onclick = async function () {
            await apiJson("/api/v5/secretary/regatta/" + activeRegattaId, { method: "PATCH", body: JSON.stringify({ name: document.getElementById("sc-rname").value, ekp_number: document.getElementById("sc-ekp").value, place: document.getElementById("sc-place").value, dates: document.getElementById("sc-dates").value, chief_judge_name: document.getElementById("sc-cj").value, chief_secretary_name: document.getElementById("sc-cs").value }) });
            alert("Реквизиты официального бланка ВФПС сохранены!");
        };
        document.getElementById("sc-add-cls").onclick = async function () {
            const cn = document.getElementById("sc-new-cls").value.trim();
            if (!cn) return;
            await apiJson("/api/regattas/" + activeRegattaId + "/classes", { method: "POST", body: JSON.stringify({ name: cn }) });
            loadOfficeDataInto(targetId);
        };
    } else if (activeVfpsSecTab === "entries") {
        const cEnts = entries.filter(e => Number(e.class_id) === Number(activeVfpsClassId));
        const rows = cEnts.map((e, i) => "<tr><td>" + (i + 1) + "</td><td><b>" + e.sail_number + "</b></td><td><b>" + e.helm_name + "</b></td><td>" + (e.birth_date || e.birth_year || "-") + "</td><td>" + (e.rank_title || "б/р") + "</td><td>" + (e.coach_name || "-") + "<br><span class='hint-lbl'>" + (e.club_name || "") + "</span></td><td>" + (e.region_rf || e.city || "-") + "</td><td>" + (e.fleet || "Общий") + "</td><td>" + (e.status === "HOLD_MEAS" || e.measured_ok === 0 || e.measured_ok === false ? "<span style='color:#ef4444;font-weight:800;'>⛔ ЗАДЕРЖАН МК</span>" : "<span style='color:#4ade80;'>✔ ДОПУЩЕН МК</span>") + "</td><td><button class='btn btn-danger btn-xs' onclick=\"apiJson('/api/entries/" + e.id + "',{method:'DELETE'}).then(()=>loadOfficeDataInto('" + targetId + "'))\">✕</button></td></tr>").join("");
        box.innerHTML = navHtml + "<div class='panel-section'><div class='section-header'><h3>📝 Мандатная комиссия и Реестр участников (Участников: " + cEnts.length + ")</h3><button class='btn btn-primary btn-xs' onclick=\"apiJson('/api/regattas/" + activeRegattaId + "/distribute_fleets',{method:'POST',body:JSON.stringify({num_fleets:2})}).then(()=>loadOfficeDataInto('" + targetId + "'))\">🐍 На флоты «змейкой»</button></div>" +
            "<div class='row-inline' style='margin-bottom:8px;flex-wrap:wrap;gap:5px;'>" +
            "<input id='se-sail' class='dark-input' style='width:85px;' placeholder='Парус №'>" +
            "<input id='se-name' class='dark-input' style='width:185px;' placeholder='Фамилия Имя Отчество'>" +
            "<input id='se-bdate' class='dark-input' style='width:100px;' placeholder='24.09.2009'>" +
            "<select id='se-rank' class='dark-input' style='width:70px;'><option>б/р</option><option>3ю</option><option>2ю</option><option>1ю</option><option>3</option><option>2</option><option>1</option><option>КМС</option><option>МС</option></select>" +
            "<input id='se-coach' class='dark-input' style='width:140px;' placeholder='Тренер (Иванов И.И.)'>" +
            "<input id='se-club' class='dark-input' style='width:140px;' placeholder='Команда / СШОР'>" +
            "<input id='se-reg' class='dark-input' style='width:155px;' placeholder='Субъект РФ, город'>" +
            "<button class='btn btn-success btn-sm' id='se-add-btn'>+ Допустить</button></div>" +
            "<div style='max-height:290px;overflow-y:auto;'><table class='sr-table'><thead><tr><th>№</th><th>Парус</th><th>Участник</th><th>ДатаР</th><th>Рзр</th><th>Тренер / Команда</th><th>Субъект РФ</th><th>Флот</th><th>МК</th><th></th></tr></thead><tbody>" + rows + "</tbody></table></div></div>";
        document.getElementById("se-add-btn").onclick = async function () {
            const s = document.getElementById("se-sail").value.trim().toUpperCase(), fn = document.getElementById("se-name").value.trim();
            if (!s || !fn) return alert("Укажите номер паруса и ФИО участника!");
            await apiJson("/api/v5/secretary/entries/" + activeRegattaId, { method: "POST", body: JSON.stringify({ class_id: activeVfpsClassId, sail_number: s, helm_name: fn, birth_date: document.getElementById("se-bdate").value, rank_title: document.getElementById("se-rank").value, coach_name: document.getElementById("se-coach").value, club_name: document.getElementById("se-club").value, region_rf: document.getElementById("se-reg").value }) });
            loadOfficeDataInto(targetId);
        };
    } else {
        await renderVfpsSecretaryMore(box, targetId, navHtml, full);
    }
};

async function renderVfpsSecretaryMore(box, targetId, navHtml, full) {
    const races = full.races || new Array();
    if (activeVfpsSecTab === "protocols") {
        const rOpts = races.map(r => "<option value='" + r.id + "' " + (r.id === activeVfpsRaceId ? "selected" : "") + ">" + r.name + (r.is_medal_race ? " (Медальная ×2)" : "") + "</option>").join("");
        const pData = await apiJson("/api/races/" + activeVfpsRaceId + "/protocols").catch(() => ({ protocols: {} }));
        const eData = await apiJson("/api/races/" + activeVfpsRaceId + "/errors").catch(() => ({ errors: new Array() }));
        const pr = pData.protocols || {};
        const finTxt = (pr.FINISH || new Array()).map(x => x.sail_number + (x.finish_time ? " " + x.finish_time : "") + (x.penalty_code ? " " + x.penalty_code : "")).join("\n");
        const stTxt = (pr.START || new Array()).map(x => x.sail_number + (x.penalty_code ? " " + x.penalty_code : "")).join("\n");
        const pkTxt = (pr.PROTEST || new Array()).map(x => x.sail_number + (x.penalty_code ? " " + x.penalty_code : "")).join("\n");
        const curRace = races.find(r => r.id === activeVfpsRaceId) || {};
        box.innerHTML = navHtml + "<div style='display:grid;grid-template-columns:1.5fr 1fr;gap:12px;'>" +
            "<div class='panel-section'><div class='row-inline' style='margin-bottom:8px;flex-wrap:wrap;gap:6px;'>" +
            "<select class='dark-input' style='width:170px;' onchange=\"activeVfpsRaceId=Number(this.value);loadOfficeDataInto('" + targetId + "')\">" + rOpts + "</select>" +
            "<button class='btn btn-success btn-xs' onclick=\"apiJson('/api/regattas/" + activeRegattaId + "/races',{method:'POST'}).then(()=>loadOfficeDataInto('" + targetId + "'))\">+ Гонка</button>" +
            "<label class='mini-chk'><input type='checkbox' " + (curRace.is_medal_race ? "checked" : "") + " onchange=\"apiJson('/api/v5/secretary/races/" + activeVfpsRaceId + "/medal',{method:'PATCH',body:JSON.stringify({is_medal_race:this.checked})}).then(()=>loadOfficeDataInto('" + targetId + "'))\">🏅 Медальная (×2)</label>" +
            "<button class='btn btn-primary btn-sm' id='sc-save-protos'>💾 Сохранить протоколы</button></div>" +
            "<div style='display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;'>" +
            "<div><b>Протокол №3 · Финиш (порядок)</b><textarea id='pr-fin-ta' class='dark-input' rows='9' placeholder='RUS 101&#10;RUS 205'>" + finTxt + "</textarea></div>" +
            "<div><b>Протокол №2 · Старт (OCS/UFD/BFD)</b><textarea id='pr-st-ta' class='dark-input' rows='9' placeholder='RUS 104 OCS'>" + stTxt + "</textarea></div>" +
            "<div><b>Протокол №4 · ПК и Сходы</b><textarea id='pr-pk-ta' class='dark-input' rows='9' placeholder='RUS 205 DSQ&#10;RUS 110 RDG(a)'>" + pkTxt + "</textarea></div></div></div>" +
            "<div class='panel-section'><h3>🔍 Аудит 4 протоколов (SailingRaces)</h3><div class='rrs-box'>" +
            ((eData.errors || new Array()).length ? (eData.errors || new Array()).map(e => "⚠️ " + e).join("<br>") : "✔ Расхождений между заявками, стартом, финишем и ПК не обнаружено.") + "</div></div></div>";
        document.getElementById("sc-save-protos").onclick = async function () {
            const parseLines = function (txt, defPen) {
                return txt.split(/\r?\n/).map(s => s.trim()).filter(Boolean).map((ln, idx) => {
                    const parts = ln.split(/\s+/);
                    const p1 = parts[1] || "";
                    const isTime = p1.includes(":");
                    return { row_order: idx + 1, sail_number: parts[0].toUpperCase(), finish_time: isTime ? p1 : "", penalty_code: (isTime ? (parts[2] || defPen || "") : (p1 || defPen || "")).toUpperCase() };
                });
            };
            await apiJson("/api/races/" + activeVfpsRaceId + "/protocols/START", { method: "POST", body: JSON.stringify({ rows: parseLines(document.getElementById("pr-st-ta").value, "") }) });
            await apiJson("/api/races/" + activeVfpsRaceId + "/protocols/PROTEST", { method: "POST", body: JSON.stringify({ rows: parseLines(document.getElementById("pr-pk-ta").value, "") }) });
            await apiJson("/api/races/" + activeVfpsRaceId + "/protocols/FINISH", { method: "POST", body: JSON.stringify({ rows: parseLines(document.getElementById("pr-fin-ta").value, "") }) });
            loadOfficeDataInto(targetId);
        };
    } else if (activeVfpsSecTab === "standings") {
        const st = await apiJson("/api/regattas/" + activeRegattaId + "/standings/" + activeVfpsClassId);
        const rList = st.races || new Array(), rawRows = st.standings || new Array();
        const rows = (window._vfpsDivFilter && window._vfpsDivFilter !== 'ALL') ? rawRows.filter(x => x.division === window._vfpsDivFilter).map((x, idx) => Object.assign({}, x, { place: idx + 1 })) : rawRows;
        const ths = rList.map((r, i) => "<th>Гн" + (i + 1) + "<br><span style='font-weight:normal;font-size:9px;'>Место/Очки</span></th>").join("");
        const trs = rows.map((r, idx) => {
            const tds = (r.cells_2row || new Array()).map(c => {
                const top = c.disc ? "(" + c.top + ")" : c.top;
                const pt = c.disc ? "(" + Number(c.pts || 0).toFixed(1).replace(".", ",") + ")" : Number(c.pts || 0).toFixed(1).replace(".", ",");
                return "<td style='text-align:center;'>" + top + "<br><b>" + pt + "</b></td>";
            }).join("");
            return "<tr><td>" + (idx + 1) + "</td><td><b>" + r.sail_number + "</b></td><td><b>" + r.helm_name + "</b>" + (r.division ? "<br><span style='font-size:9px;color:#f472b6;'>параллельно: " + r.division + "</span>" : "") + "</td><td>" + (r.birth_date || "-") + "</td><td>" + (r.rank_title || "б/р") + "</td>" + tds + "<td><b>" + Number(r.net_points || 0).toFixed(1).replace(".", ",") + "</b></td><td><b>" + r.place + "</b></td><td>" + (r.coach_name || "-") + "<br><span class='hint-lbl'>" + (r.club_name || "") + "</span></td><td>" + (r.region_rf || "-") + "</td></tr>";
        }).join("");
        box.innerHTML = navHtml + "<div class='panel-section'><div class='section-header'><h3>🏆 Официальные результаты ВФПС</h3><select class='dark-input' style='width:185px;font-size:11px;' onchange=\"window._vfpsDivFilter=this.value;loadOfficeDataInto('" + targetId + "')\"><option value='ALL' " + ((!window._vfpsDivFilter || window._vfpsDivFilter === 'ALL') ? "selected" : "") + ">Все зачёты (Общий)</option><option value='Младшие девочки' " + (window._vfpsDivFilter === 'Младшие девочки' ? "selected" : "") + ">Младшие девочки (1–2)</option></select><div class='row-inline'>" +
            "<a class='btn btn-primary btn-xs' target='_blank' href='/api/regattas/" + activeRegattaId + "/export/" + activeVfpsClassId + "?fmt=html&division=" + encodeURIComponent(window._vfpsDivFilter || 'ALL') + "'>🖨 Печать бланка ВФПС</a>" +
            "<a class='btn btn-success btn-xs' href='/api/regattas/" + activeRegattaId + "/export/" + activeVfpsClassId + "?fmt=docx&division=" + encodeURIComponent(window._vfpsDivFilter || 'ALL') + "'>📄 Скачать Word (.docx)</a>" +
            "<a class='btn btn-secondary btn-xs' href='/api/regattas/" + activeRegattaId + "/export/" + activeVfpsClassId + "?fmt=csv_utf8&division=" + encodeURIComponent(window._vfpsDivFilter || 'ALL') + "'>📊 Выгрузка ВФПС (.csv)</a></div></div>" +
            "<div style='overflow-x:auto;max-height:360px;'><table class='sr-table'><thead><tr><th>№</th><th>Парус №</th><th>Участник (ФИО)</th><th>ДатаР</th><th>Рзр</th>" + ths + "<th>Очки</th><th>Место</th><th>Тренер/Команда</th><th>Субъект РФ</th></tr></thead><tbody>" + trs + "</tbody></table></div></div>";
    } else {
        const tm = await apiJson("/api/v5/secretary/team_standings/" + activeRegattaId + "/" + activeVfpsClassId).catch(() => ({ teams: new Array() }));
        const sw = await apiJson("/api/regattas/" + activeRegattaId + "/swap_table?num_races=6").catch(() => ({ swaps: new Array() }));
        const tRows = (tm.teams || new Array()).map(t => "<tr><td><b>" + t.place + "</b></td><td><b>" + t.team + "</b></td><td>" + t.best_sails + "</td><td><b>" + Number(t.points || 0).toFixed(1).replace(".", ",") + "</b></td></tr>").join("");
        const sRows = (sw.swaps || new Array()).map(s => "<tr><td>Гонка " + s.race + "</td><td>" + (s.assignments || new Array()).join(" → ") + "</td></tr>").join("");
        box.innerHTML = navHtml + "<div style='display:grid;grid-template-columns:1.2fr 1fr;gap:12px;'>" +
            "<div class='panel-section'><h3>🏅 Командный зачёт (Субъекты РФ / СШОР · 2 лучших экипажа)</h3><table class='sr-table'><thead><tr><th>Место</th><th>Субъект РФ / Школа</th><th>Зачётные паруса</th><th>Сумма очков</th></tr></thead><tbody>" + (tRows || "<tr><td colspan='4' class='hint-lbl'>Нет данных для командного зачёта</td></tr>") + "</tbody></table></div>" +
            "<div class='panel-section'><h3>📄 Официальные бланки ВФПС (ЕВСК) и Пересадки</h3><div class='btn-row' style='margin-bottom:8px;'><button class='btn btn-primary btn-xs' onclick='printVfpsMandateProtocol()'>🖨 Протокол мандатной комиссии</button><button class='btn btn-success btn-xs' onclick='printVfpsJudgesCertificate()'>🖨 Справка о составе судейской коллегии</button></div><table class='sr-table'><thead><tr><th>Гонка</th><th>Закрепление корпусов №</th></tr></thead><tbody>" + sRows + "</tbody></table></div></div>";
    }
}

async function printVfpsMandateProtocol() {
    const d = await apiJson("/api/v5/docs/mandate_report/" + activeRegattaId);
    const reg = d.regatta || {}, ents = d.entries || new Array();
    const w = window.open("", "_blank", "width=850,height=700"); if (!w) return alert("Применить видТрек устройства ▾ — — — —!"); const doc = w.document;
    doc.body.style.cssText = "font-family:Times New Roman,serif;padding:28px;color:#000;";
    const add = (t, s, c) => { const e = doc.createElement(t); e.textContent = s; if (c) e.style.cssText = c; doc.body.appendChild(e); };
    add("h3", "ПРОТОКОЛ ЗАСЕДАНИЯ МАНДАТНОЙ КОМИССИИ ВФПС", "text-align:center;border-bottom:2px solid #000;padding-bottom:6px;");
    add("p", "Соревнование: " + (reg.name || "-") + " | № в ЕКП: " + (reg.ekp_number || "-") + " | Место: " + (reg.place || "-"));
    add("p", "Всего заявлено и допущено спортсменов: " + ents.length + " | Представлено субъектов РФ: " + (d.regions_count || 0) + " (" + (d.regions || new Array()).join(", ") + ")");
    ents.forEach((e, i) => add("div", (i + 1) + ". Парус " + e.sail_number + " (" + (e.class_name || "-") + ") — " + e.helm_name + ", " + (e.birth_date || "-") + ", р-д " + (e.rank_title || "б/р") + ", " + (e.region_rf || "-") + " [" + e.status + "]", "font-size:12px;border-bottom:1px solid #ddd;padding:2px 0;"));
    add("p", "Председатель мандатной комиссии (Главный секретарь) ___________________ / " + (reg.chief_secretary_name || "") + " /", "margin-top:26px;");
    w.print();
}
async function printVfpsJudgesCertificate() {
    const d = await apiJson("/api/v5/docs/judges_cert/" + activeRegattaId);
    const reg = d.regatta || {}, js = d.judges || new Array();
    const w = window.open("", "_blank", "width=850,height=700"); if (!w) return alert("Применить видТрек устройства ▾ — — — —!"); const doc = w.document;
    doc.body.style.cssText = "font-family:Times New Roman,serif;padding:28px;color:#000;";
    const add = (t, s, c) => { const e = doc.createElement(t); e.textContent = s; if (c) e.style.cssText = c; doc.body.appendChild(e); };
    add("h3", "СПРАВКА О СОСТАВЕ И КВАЛИФИКАЦИИ СУДЕЙСКОЙ КОЛЛЕГИИ (для ЕВСК / ВФПС)", "text-align:center;border-bottom:2px solid #000;padding-bottom:6px;");
    add("p", "Соревнование: " + (reg.name || "-") + " | № в ЕКП: " + (reg.ekp_number || "-") + " | Сроки: " + (reg.dates || "-"));
    js.forEach((j, i) => add("div", (i + 1) + ". " + j.full_name + " — Должность: " + j.role + " | Категория: " + (j.judge_category || "СС1К") + " | Город: " + (j.city || "-"), "font-size:13px;border-bottom:1px solid #ddd;padding:4px 0;"));
    add("p", "Главный судья ___________________ / " + (reg.chief_judge_name || "") + " /     Главный секретарь ___________________ / " + (reg.chief_secretary_name || "") + " /", "margin-top:30px;");
    w.print();
}
