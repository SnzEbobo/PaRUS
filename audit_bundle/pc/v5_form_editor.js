async function openVfpsFormEditorModal(formId) {
    const meta = VFPS_FORMS_CATALOG.find(x => x.id === formId) || { title: "Официальный бланк ВФПС", page: "Прил. 8" };
    const regId = (typeof activeRegattaId !== "undefined" && activeRegattaId) ? activeRegattaId : 1;
    const d = await apiJson("/api/v5/docs/render_form/" + regId + "/" + formId);
    const reg = d.regatta || {}, ents = d.entries || new Array(), cases = d.cases || new Array();
    const meas = d.measurements || new Array(), reps = d.replacements || new Array();
    const sigs = d.signals || new Array(), judges = d.judges || new Array(), protos = d.protocols || new Array();

    let rowsHtml = "";
    if (formId === "f215" || formId === "f216" || formId === "f218") {
        rowsHtml = "<table style='width:100%;border-collapse:collapse;font-size:12px;' border='1' cellpadding='4'>" +
            "<tr style='background:#eee;'><th>№</th><th>Класс</th><th>Парус</th><th>Рулевой / Экипаж</th><th>Дата рожд.</th><th>Разряд</th><th>Тренер</th><th>Субъект РФ</th><th>Допуск МК</th></tr>" +
            (ents.length ? ents.map((e, i) => "<tr><td>" + (i + 1) + "</td><td>" + (e.class_name || "-") + "</td><td><b>" + e.sail_number + "</b></td><td>" + e.helm_name + "</td><td>" + (e.birth_date || "-") + "</td><td>" + (e.rank_title || "б/р") + "</td><td>" + (e.coach_name || "-") + "</td><td>" + (e.region_rf || "-") + "</td><td>" + (e.status || "OK") + "</td></tr>").join("") : "<tr><td colspan='9' align='center'>Заявки пока не внесены — заполните строки вручную перед печатью</td></tr>") + "</table>";
    } else if (formId === "f220" || formId === "f225") {
        rowsHtml = "<table style='width:100%;border-collapse:collapse;font-size:12px;' border='1' cellpadding='4'>" +
            "<tr style='background:#eee;'><th>№</th><th>Гонка</th><th>Протокол</th><th>Поз.</th><th>Парус</th><th>Время</th><th>Код ППГ-25</th></tr>" +
            (protos.length ? protos.map((p, i) => "<tr><td>" + (i + 1) + "</td><td>" + p.race_name + "</td><td>" + p.protocol_type + "</td><td>" + p.row_order + "</td><td><b>" + p.sail_number + "</b></td><td>" + (p.finish_time || "-") + "</td><td>" + (p.penalty_code || "ОК") + "</td></tr>").join("") : "<tr><td colspan='7' align='center'>Записей старта/финиша нет</td></tr>") + "</table>";
    } else if (formId === "f238" || formId === "f248") {
        rowsHtml = "<table style='width:100%;border-collapse:collapse;font-size:12px;' border='1' cellpadding='4'>" +
            "<tr style='background:#eee;'><th>№</th><th>ФИО судьи</th><th>Должность в ГСК</th><th>Категория</th><th>Город</th><th>Роспись / Катер</th></tr>" +
            (judges.length ? judges.map((j, i) => "<tr><td>" + (i + 1) + "</td><td>" + j.full_name + "</td><td>" + j.role + "</td><td>" + (j.judge_category || "СС1К") + "</td><td>" + (j.city || "-") + "</td><td></td></tr>").join("") : "<tr><td colspan='6' align='center'>Состав ГСК не заполнен</td></tr>") + "</table>";
    } else if (formId === "f241" || formId === "f242" || formId === "f257" || formId === "f262") {
        rowsHtml = "<table style='width:100%;border-collapse:collapse;font-size:12px;' border='1' cellpadding='4'>" +
            "<tr style='background:#eee;'><th>Дело №</th><th>Гонка</th><th>Истец -> Ответчик</th><th>Правило</th><th>Установленные факты</th><th>Решение ПК</th></tr>" +
            (cases.length ? cases.map(c => "<tr><td><b>" + c.id + "</b></td><td>" + c.race_name + "</td><td>" + c.protestor_sail + " -> " + c.protestee_sail + "</td><td>" + (c.rule_cited || "-") + "</td><td>" + (c.incident_desc || "-") + "</td><td><b>" + (c.decision || "На рассмотрении") + "</b></td></tr>").join("") : "<tr><td colspan='6' align='center'>Протестов и запросов в ПК не зарегистрировано</td></tr>") + "</table>";
    } else if (formId === "f263" || formId === "f264" || formId === "f268" || formId === "f269") {
        rowsHtml = "<table style='width:100%;border-collapse:collapse;font-size:12px;' border='1' cellpadding='4'>" +
            "<tr style='background:#eee;'><th>№</th><th>Парус</th><th>Класс</th><th>Сертификат / Замена</th><th>Штамп МК</th><th>Одежда (кг)</th><th>Вердикт ТК</th></tr>" +
            (meas.length ? meas.map((m, i) => "<tr><td>" + (i + 1) + "</td><td><b>" + m.sail_number + "</b></td><td>" + m.boat_class + "</td><td>" + (m.cert_number || "-") + "</td><td>" + (m.measurer_stamp || "-") + "</td><td>" + (m.clothing_weight_kg || "-") + "</td><td>" + m.status + "</td></tr>").join("") : "<tr><td colspan='7' align='center'>Записей обмера ТК нет</td></tr>") + "</table>";
    } else if (formId === "f219") {
        rowsHtml = "<table style='width:100%;border-collapse:collapse;font-size:12px;' border='1' cellpadding='4'>" +
            "<tr style='background:#eee;'><th>№</th><th>Парус</th><th>Рулевой</th><th>Статус бирки</th><th>Время выхода</th><th>Подпись выхода</th><th>Подпись прихода</th></tr>" +
            (ents.length ? ents.map((e, i) => "<tr><td>" + (i + 1) + "</td><td><b>" + e.sail_number + "</b></td><td>" + e.helm_name + "</td><td>" + (e.shore_state || "ASHORE") + "</td><td></td><td></td><td></td></tr>").join("") : "<tr><td colspan='7' align='center'>Список экипажей пуст</td></tr>") + "</table>";
    } else {
        rowsHtml = "<p>Допущено экипажей: <b>" + ents.length + "</b> | Проведено гонок: <b>" + d.races.length + "</b> | Сигналов в журнале ГК: <b>" + sigs.length + "</b> | Дел в ПК: <b>" + cases.length + "</b> | Актов МК: <b>" + meas.length + "</b></p>" +
            "<table style='width:100%;border-collapse:collapse;font-size:12px;' border='1' cellpadding='4'><tr style='background:#eee;'><th>№</th><th>ФИО судьи</th><th>Должность</th><th>Категория</th><th>Оценка</th></tr>" +
            judges.map((j, i) => "<tr><td>" + (i + 1) + "</td><td>" + j.full_name + "</td><td>" + j.role + "</td><td>" + (j.judge_category || "СС1К") + "</td><td>Отлично / Хорошо</td></tr>").join("") + "</table>";
    }

    let ov = document.getElementById("vfps-form-editor-ov");
    if (ov) ov.remove();
    ov = document.createElement("div");
    ov.id = "vfps-form-editor-ov";
    ov.style.cssText = "position:fixed;inset:0;background:rgba(2,6,23,0.92);z-index:3200;display:flex;flex-direction:column;align-items:center;padding:16px;overflow-y:auto;";
    ov.innerHTML = "<div style='width:100%;max-width:940px;display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;background:#0f172a;padding:10px 14px;border-radius:8px;border:1px solid #334155;'>" +
        "<div><b style='color:#fde047;'>📝 Бланк-Редактор ВФПС (" + meta.page + ")</b> <span class='hint-lbl'>· Нажмите на любой текст на листе А4, чтобы отредактировать перед печатью</span></div>" +
        "<div class='row-inline'><button class='btn btn-success btn-sm' onclick='executeA4SheetPrint()'>🖨 Распечатать / PDF (А4)</button>" +
        "<button class='btn btn-danger btn-sm' onclick=\"document.getElementById('vfps-form-editor-ov').remove()\">✕ Закрыть</button></div></div>" +
        "<div id='vfps-a4-sheet' contenteditable='true' style='width:100%;max-width:940px;background:#fff;color:#000;padding:28px 34px;font-family:Times New Roman,serif;font-size:13px;line-height:1.4;border-radius:4px;box-shadow:0 12px 40px #000;'>" +
        "<div style='text-align:right;font-size:11px;color:#333;'>ВСЕРОССИЙСКАЯ ФЕДЕРАЦИЯ ПАРУСНОГО СПОРТА · Приложение № 8 (" + meta.page + ")</div>" +
        "<h3 style='text-align:center;border-bottom:2px solid #000;padding-bottom:6px;margin:8px 0 12px;'>" + meta.title.toUpperCase() + "</h3>" +
        "<p><b>Наименование соревнования:</b> " + (reg.name || "Кубок / Первенство (заполните название)") + " &nbsp;|&nbsp; <b>№ в ЕКП:</b> " + (reg.ekp_number || "_______") + "<br>" +
        "<b>Место проведения:</b> " + (reg.place || "г. Снежинск / акватория") + " &nbsp;|&nbsp; <b>Сроки проведения:</b> " + (reg.dates || d.printed_at) + "</p>" +
        rowsHtml +
        "<div style='margin-top:26px;display:flex;justify-content:space-between;font-weight:bold;'>" +
        "<span>Главный судья: _______________ / " + (reg.chief_judge_name || "ССВК") + " /</span>" +
        "<span>Главный секретарь: _______________ / " + (reg.chief_secretary_name || "СС1К") + " /</span></div>" +
        "<div style='margin-top:10px;font-size:11px;color:#444;'>Сформировано в комплексе PaRUS v5.0 · " + d.printed_at + "</div></div>";
    document.body.appendChild(ov);
}

function executeA4SheetPrint() {
    const sheet = document.getElementById("vfps-a4-sheet");
    if (!sheet) return;
    const w = window.open("", "_blank", "width=920,height=760");
    w.document.write("<html><head><title>Печать бланка ВФПС</title></head><body style='margin:0;padding:16px;font-family:Times New Roman,serif;'>" + sheet.innerHTML + "</body></html>");
    w.document.close();
    w.focus();
    w.print();
}

printVfpsOfficialForm = openVfpsFormEditorModal;

async function updateJudgeTabBadges() {
    const regId = (typeof activeRegattaId !== "undefined" && activeRegattaId) ? activeRegattaId : 1;
    const aud = await apiJson("/api/v5/docs/audit/" + regId).catch(() => null);
    if (!aud || !aud.checks) return;
    const pkCheck = aud.checks.find(c => c.action === "protest");
    const mkCheck = aud.checks.find(c => c.action === "secretary");
    const stCheck = aud.checks.find(c => c.action === "steward");
    document.querySelectorAll("#v5-modal-body button").forEach(b => {
        const t = b.textContent || "";
        if (t.includes("ПК") && pkCheck && !b.dataset.badged) {
            const m = pkCheck.msg.match(/(\d+)/);
            if (m && Number(m[1]) > 0) { b.innerHTML += " <span style='background:#dc2626;color:#fff;border-radius:10px;padding:1px 6px;font-size:10px;'>" + m[1] + "</span>"; b.dataset.badged = "1"; }
        }
        if (t.includes("участниках") && stCheck && !b.dataset.badged) {
            const m = stCheck.msg.match(/(\d+)/);if (m && Number(m[1]) > 0) { b.innerHTML += " " + m[1] + ""; b.dataset.badged = "1"; }
}
if (t.includes("Меритель") && mkCheck && !b.dataset.badged) {
const m = mkCheck.msg.match(/МК:\s*(\d+)/);
if (m && Number(m[1]) > 0) { b.innerHTML += " " + m[1] + ""; b.dataset.badged = "1"; }
}
});
}
setInterval(updateJudgeTabBadges, 2500);
