function injectMarkLayerTabAndControls() {
    const body = document.getElementById("v5-modal-body");
    if (!body) return;
    const navRow = body.querySelector(".row-inline");
    if (navRow && navRow.textContent.includes("Главный судья") && !navRow.querySelector("#btn-tab-marklayer")) {
        const btn = document.createElement("button");
        btn.id = "btn-tab-marklayer";
        btn.className = "btn btn-secondary btn-sm";
        btn.textContent = "🚩 Установщик знаков";
        btn.onclick = () => renderMarkLayerWorkspace(body);
        navRow.appendChild(btn);
    }
}
setInterval(injectMarkLayerTabAndControls, 1200);

async function renderMarkLayerWorkspace(box) {
    const regId = (typeof activeRegattaId !== "undefined" && activeRegattaId) ? activeRegattaId : 1;
    const data = await apiJson("/api/v5/course/marks/" + regId).catch(() => ({ marks: new Array(), class_courses: new Array(), directives: new Array(), uploaded_docs: new Array() }));
    const marks = data.marks.length ? data.marks : new Array(
        { mark_code: "Знак 1", mark_color: "Оранжевый", mark_size: "Большой 1.8м", mark_shape: "Цилиндр", notes: "Наветренный знак" },
        { mark_code: "Знак 1а", mark_color: "Жёлтый", mark_size: "Средний 1.2м", mark_shape: "Сфера", notes: "Оттяжной знак" },
        { mark_code: "Ворота 2s/2p", mark_color: "Красный", mark_size: "Большой 1.8м", mark_shape: "Цилиндр", notes: "Подветренные ворота" },
        { mark_code: "Знак 3", mark_color: "Зелёный", mark_size: "Большой 1.8м", mark_shape: "Пирамида", notes: "Поворотный треугольника" }
    );
    const seqs = data.class_courses.length ? data.class_courses : new Array(
        { class_group: "Все классы (по умолчанию)", course_code: "LA2", mark_sequence: "Старт - 1(лев) - 1а(лев) - 2s/2p(ворота) - 1(лев) - 1а(лев) - Финиш" }
    );
    window._mlMarksCache = marks;
    window._mlSeqsCache = seqs;

    box.innerHTML = "<div class='panel-section'><div class='section-header'><h3>🚩 Рабочее место Установщика знаков и Конструктор дистанций (Синхронизация с ГИ)</h3>" +
        "<div class='row-inline'><button class='btn btn-success btn-sm' onclick='saveMarkLayerAll()'>💾 Сохранить знаки и синхронизировать с ГИ</button>" +
        "<button class='btn btn-primary btn-sm' onclick='openSampleSIBooklet()'>📄 Бланк-образец ГИ</button>" +
        "<button class='btn btn-warning btn-sm' onclick='openGkDirectiveModal()'>📜 Распоряжение ГК об изм. ГИ</button></div></div>" +
        "<div style='display:grid;grid-template-columns:1fr 1fr;gap:12px;'>" +
        "<div class='rrs-box'><b>1. Наличие и параметры знаков на акватории (Цвет / Размер / Форма):</b><div id='ml-marks-list' style='margin-top:6px;display:flex;flex-direction:column;gap:5px;'></div>" +
        "<button class='btn btn-secondary btn-xs' style='margin-top:6px;' onclick='addMarkRowUI()'>+ Добавить знак дистанции</button></div>" +
        "<div class='rrs-box'><b>2. Порядок прохождения дистанции по классам яхт (единая или раздельная):</b><div id='ml-seqs-list' style='margin-top:6px;display:flex;flex-direction:column;gap:6px;'></div>" +
        "<button class='btn btn-secondary btn-xs' style='margin-top:6px;' onclick='addClassCourseRowUI()'>+ Добавить дистанцию для класса / группы классов</button></div></div></div>" +
        "<div class='panel-section' style='margin-top:10px;'><div class='section-header'><h3>📂 Официальные файлы регаты (Положение, ГИ, Распоряжения ГК) и Выгрузка в Results_All_Regata</h3>" +
        "<button class='btn btn-success btn-sm' onclick='exportAllRegattaFolderUI()'>📦 Выгрузить все документы в C:\\PaRUS_Clean\\Results_All_Regata</button></div>" +
        "<div class='row-inline' style='flex-wrap:wrap;gap:8px;margin-bottom:8px;'>" +
        "<select id='up-doc-type' class='dark-input' style='width:180px;'><option value='Положение'>Положение о соревновании</option><option value='ГИ'>Гоночная инструкция (ГИ)</option><option value='Дополнение_ГИ'>Дополнение к ГИ</option></select>" +
        "<input id='up-doc-file' type='file' class='dark-input' style='width:260px;'>" +
        "<button class='btn btn-primary btn-sm' onclick='uploadOfficialRegattaFile()'>⬆ Подгрузить файл в регату</button>" +
        "<span id='ml-status-msg' class='hint-lbl'></span></div>" +
        "<div style='font-size:11px;color:#cbd5e1;'><b>Подгруженные документы:</b> " + (data.uploaded_docs.map(u => "[" + u.doc_type + "] " + u.file_name + " (" + u.uploaded_at + ")").join(" · ") || "пока нет") + "<br>" +
        "<b>Изданные Распоряжения ГК об изменении ГИ:</b> " + (data.directives.map(d => "№ " + d.directive_num + " от " + d.issued_at + " — " + d.title).join(" | ") || "нет") + "</div></div>";

    renderMarkRowsDOM();
    renderSeqRowsDOM();
}

function renderMarkRowsDOM() {
    const el = document.getElementById("ml-marks-list");
    if (!el) return;
    const colors = new Array("Оранжевый", "Жёлтый", "Красный", "Зелёный", "Синий", "Белый", "Чёрно-белый");
    const shapes = new Array("Цилиндр", "Пирамида", "Сфера", "Веха", "Судно ГК");
    el.innerHTML = (window._mlMarksCache || new Array()).map((m, i) =>
        "<div class='row-inline' style='gap:4px;flex-wrap:wrap;'>" +
        "<input class='dark-input' style='width:95px;' value='" + m.mark_code + "' onchange='window._mlMarksCache[" + i + "].mark_code=this.value'>" +
        "<select class='dark-input' style='width:115px;' onchange='window._mlMarksCache[" + i + "].mark_color=this.value'>" + colors.map(c => "<option " + (c === m.mark_color ? "selected" : "") + ">" + c + "</option>").join("") + "</select>" +
        "<input class='dark-input' style='width:105px;' value='" + m.mark_size + "' onchange='window._mlMarksCache[" + i + "].mark_size=this.value'>" +
        "<select class='dark-input' style='width:95px;' onchange='window._mlMarksCache[" + i + "].mark_shape=this.value'>" + shapes.map(s => "<option " + (s === m.mark_shape ? "selected" : "") + ">" + s + "</option>").join("") + "</select>" +
        "<input class='dark-input' style='width:120px;' placeholder='Примечание' value='" + (m.notes || "") + "' onchange='window._mlMarksCache[" + i + "].notes=this.value'></div>"
    ).join("");
}

function renderSeqRowsDOM() {
    const el = document.getElementById("ml-seqs-list");
    if (!el) return;
    el.innerHTML = (window._mlSeqsCache || new Array()).map((s, i) =>
        "<div style='border:1px solid #334155;padding:6px;border-radius:6px;'>" +
        "<div class='row-inline' style='gap:4px;margin-bottom:4px;'>" +
        "<input class='dark-input' style='width:180px;' placeholder='Класс / группа классов' value='" + s.class_group + "' onchange='window._mlSeqsCache[" + i + "].class_group=this.value'>" +
        "<input class='dark-input' style='width:80px;' placeholder='Код (LA2)' value='" + s.course_code + "' onchange='window._mlSeqsCache[" + i + "].course_code=this.value'></div>" +
        "<input class='dark-input' style='width:100%;' placeholder='Порядок знаков' value='" + s.mark_sequence + "' onchange='window._mlSeqsCache[" + i + "].mark_sequence=this.value'></div>"
    ).join("");
}

function addMarkRowUI() {
    window._mlMarksCache.push({ mark_code: "Знак " + (window._mlMarksCache.length + 1), mark_color: "Оранжевый", mark_size: "Большой 1.8м", mark_shape: "Цилиндр", notes: "" });
    renderMarkRowsDOM();
}
function addClassCourseRowUI() {
    window._mlSeqsCache.push({ class_group: "Оптимист / Кадет", course_code: "T2", mark_sequence: "Старт - 1(лев) - 2(лев) - 3(лев) - 1(лев) - Финиш" });
    renderSeqRowsDOM();
}

async function saveMarkLayerAll() {
    const regId = (typeof activeRegattaId !== "undefined" && activeRegattaId) ? activeRegattaId : 1;
    await apiJson("/api/v5/course/marks/" + regId, { method: "POST", body: JSON.stringify({ marks: window._mlMarksCache, class_courses: window._mlSeqsCache }) });
    const msg = document.getElementById("ml-status-msg");
    if (msg) { msg.style.color = "#4ade80"; msg.textContent = "✔ Знаки дистанции и порядок прохождения сохранены и синхронизированы с ГИ!"; }
}

async function uploadOfficialRegattaFile() {
    const regId = (typeof activeRegattaId !== "undefined" && activeRegattaId) ? activeRegattaId : 1;
    const inp = document.getElementById("up-doc-file");
    const dtype = document.getElementById("up-doc-type").value;
    if (!inp || !inp.files || !inp.files[0]) return;
    const fd = new FormData();
    fd.append("doc_type", dtype);
    fd.append("file", inp.files[0]);
    const r = await fetch("/api/v5/docs/upload/" + regId, { method: "POST", body: fd });
    const res = await r.json();
    const msg = document.getElementById("ml-status-msg");
    if (msg && res.ok) { msg.style.color = "#4ade80"; msg.textContent = "✔ Файл '" + res.file_name + "' подгружен в базу регаты!"; }
}

async function exportAllRegattaFolderUI() {
    const regId = (typeof activeRegattaId !== "undefined" && activeRegattaId) ? activeRegattaId : 1;
    const res = await apiJson("/api/v5/regattas/export_all_folder/" + regId, { method: "POST" });
    const msg = document.getElementById("ml-status-msg");
    if (msg && res.ok) { msg.style.color = "#fde047"; msg.textContent = "📦 Выгружено (" + res.files_count + " файлов) в: " + res.export_folder; }
}

function openSampleSIBooklet() {
    const marksTxt = (window._mlMarksCache || new Array()).map(m => "<li><b>" + m.mark_code + ":</b> цвет — " + m.mark_color + ", форма — " + m.mark_shape + ", размер — " + m.mark_size + " (" + (m.notes || "") + ")</li>").join("");
    const seqTxt = (window._mlSeqsCache || new Array()).map(s => "<li><b>" + s.class_group + " (Дистанция " + s.course_code + "):</b> " + s.mark_sequence + "</li>").join("");
    const w = window.open("", "_blank", "width=900,height=760");
    w.document.write(
        "<html><head><title>Бланк-образец Гоночной Инструкции (ППГ-25 Прил. S / J)</title></head>" +
        "<body style='font-family:Times New Roman,serif;padding:28px;line-height:1.45;'>" +
        "<h2 style='text-align:center;border-bottom:2px solid #000;padding-bottom:6px;'>ГОНОЧНАЯ ИНСТРУКЦИЯ (ОБРАЗЕЦ ВФПС · ППГ-25 ПРИЛОЖЕНИЕ S / J)</h2>" +
        "<p><b>1. ПРАВИЛА:</b> Соревнование проводится по Правилам парусных гонок (ППГ-25) и Нац. предписаниям ВФПС.</p>" +
        "<p><b>2. ИЗМЕНЕНИЯ ГИ:</b> Публикуются до 08:00 дня вступления в силу (изменения расписания — до 20:00 накануне).</p>" +
        "<p><b>7. ДИСТАНЦИИ И ПОРЯДОК ПРОХОЖДЕНИЯ ПО КЛАССАМ ЯХТ:</b></p><ul>" + seqTxt + "</ul>" +
        "<p><b>8. ОПИСАНИЕ ЗНАКОВ ДИСТАНЦИИ (ФАКТИЧЕСКАЯ УСТАНОВКА НА АКВАТОРИИ):</b></p><ul>" + marksTxt + "</ul>" +
        "<p><b>9. СТАРТ И ФИНИШ:</b> Линия старта — между шестом с оранжевым флагом на судне ГК и стартовым знаком. Линия финиша — между шестом с синим флагом на судне ГК и финишным знаком.</p>" +
        "<p><b>13. ПРОТЕСТЫ:</b> Время подачи протестов — 60 минут после финиша последней яхты в последней гонке дня.</p>" +
        "<p style='margin-top:24px;'><b>Главный судья: _______________________ / ССВК /</b></p>" +
        "<scr" + "ipt>window.print();</scr" + "ipt></body></html>"
    );
    w.document.close();
}

function openGkDirectiveModal() {
    let ov = document.getElementById("gk-dir-ov");
    if (ov) ov.remove();
    ov = document.createElement("div");
    ov.id = "gk-dir-ov";
    ov.style.cssText = "position:fixed;inset:0;background:rgba(2,6,23,0.9);z-index:3300;display:flex;align-items:center;justify-content:center;padding:16px;";
    ov.innerHTML = "<div class='panel-section' style='width:100%;max-width:680px;'>" +
        "<div class='section-header'><h3>📜 Бланк Распоряжения Главного судьи об изменении ГИ (Пр. 90.2(c) ППГ-25)</h3></div>" +
        "<div class='row-inline' style='gap:8px;margin-bottom:8px;'>" +
        "<input id='dir-num' class='dark-input' style='width:120px;' value='Р-01' placeholder='№ Распоряжения'>" +
        "<input id='dir-title' class='dark-input' style='flex:1;' value='Об изменении цвета/формы знаков и порядка прохождения дистанции'></div>" +
        "<textarea id='dir-body' class='dark-input' rows='5' style='width:100%;margin-bottom:8px;'>В соответствии с Пр. 90.2(c) ППГ-25 внести изменения в п. 7 и п. 8 Гоночной инструкции: наветренный знак №1 установлен цилиндрическим буем оранжевого цвета, оттяжной знак №1а — сферическим буем жёлтого цвета.</textarea>" +
        "<div class='row-inline'><button class='btn btn-success btn-sm' onclick='saveAndPrintGkDirective()'>💾 Зарегистрировать распоряжение и напечатать А4</button>" +
        "<button class='btn btn-danger btn-sm' onclick=\"document.getElementById('gk-dir-ov').remove()\">Закрыть</button></div></div>";
    document.body.appendChild(ov);
}

async function saveAndPrintGkDirective() {
    const regId = (typeof activeRegattaId !== "undefined" && activeRegattaId) ? activeRegattaId : 1;
    const dnum = document.getElementById("dir-num").value;
    const title = document.getElementById("dir-title").value;
    const body = document.getElementById("dir-body").value;
    await apiJson("/api/v5/docs/directive/" + regId, { method: "POST", body: JSON.stringify({ directive_num: dnum, title: title, body_text: body }) });
    const w = window.open("", "_blank", "width=850,height=680");
    w.document.write("<html><head><title>Распоряжение ГК " + dnum + "</title></head><body style='font-family:Times New Roman,serif;padding:28px;line-height:1.5;'>" +
        "<div style='text-align:right;font-size:12px;'>На доску официальных объявлений<br>Основание: Пр. 90.2(c) ППГ-25</div>" +
        "<h2 style='text-align:center;border-bottom:2px solid #000;padding-bottom:6px;'>РАСПОРЯЖЕНИЕ ГЛАВНОГО СУДЬИ № " + dnum + "</h2>" +
        "<p><b>Тема:</b> " + title + "</p><p>" + body + "</p>" +
        "<p style='margin-top:32px;'><b>Главный судья соревнования: _______________________ / ССВК /</b></p>" +
        "<scr" + "ipt>window.print();</scr" + "ipt></body></html>");
    w.document.close();
}

function printCoachApplicationForm() {
    const w = window.open("", "_blank", "width=920,height=740");
    w.document.write("<html><head><title>Бланк заявки на участие ВФПС (Прил. 8 с. 215)</title></head><body style='font-family:Times New Roman,serif;padding:24px;font-size:12px;'>" +
        "<div style='text-align:right;'>Приложение № 8 (с. 215) · Утверждено ВФПС</div>" +
        "<h3 style='text-align:center;'>ЗАЯВКА НА УЧАСТИЕ В СПОРТИВНОМ СОРЕВНОВАНИИ ПО ПАРУСНОМУ СПОРТУ</h3>" +
        "<p><b>Наименование соревнования:</b> _______________________________________________________<br>" +
        "<b>Команда / Субъект РФ / Физкультурно-спортивная организация:</b> ___________________________</p>" +
        "<table border='1' cellspacing='0' cellpadding='4' style='width:100%;border-collapse:collapse;'>" +
        "<tr><th>№</th><th>Класс яхт</th><th>Парус №</th><th>ФИО спортсмена (полностью)</th><th>Дата рожд.</th><th>Разряд</th><th>ID ВФПС / Лицензия</th><th>Сертификат РУСАДА</th><th>Полис НС</th><th>Виза врача</th></tr>" +
        "<tr><td>1</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td>Допущен</td></tr>" +
        "<tr><td>2</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td>Допущен</td></tr>" +
        "<tr><td>3</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td></td><td>Допущен</td></tr></table>" +
        "<p style='margin-top:14px;'>Я согласен руководствоваться Правилами парусных гонок (ППГ-25) и всеми другими правилами, действующими на соревновании (Пр. 4 ППГ-25).</p>" +
        "<p style='margin-top:22px;'><b>Представитель команды (Тренер): ___________________ / ______________ / &nbsp;&nbsp;&nbsp; Врач: _______________ / М.П. /</b></p>" +
        "<scr" + "ipt>window.print();</scr" + "ipt></body></html>");
    w.document.close();
}

    const _origCoachOpenForApp = openV5CoachZone;
    openV5CoachZone = async function () {
    await _origCoachOpenForApp();
    const body = document.getElementById("v5-modal-body");
    const hdr = body && body.querySelector(".section-header .row-inline");
    if (hdr && !hdr.querySelector("#btn-coach-app-form")) {
        const b = document.createElement("button");
        b.id = "btn-coach-app-form";
        b.className = "btn btn-warning btn-sm";
        b.textContent = "📋 Бланк заявки ВФПС (А4)";
        b.onclick = printCoachApplicationForm;
        hdr.appendChild(b);
    }
};

window.removeCourseRowUI = function(btn) {
  const row = btn && btn.closest('div');
  if (row && row.parentElement && row.parentElement.children.length > 1) row.remove();
};
