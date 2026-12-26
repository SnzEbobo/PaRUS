(function () {
  var NOC_LIST = ["RUS", "BLR", "KAZ", "KGZ", "UZB", "ARM", "AZE", "TUR", "CHN", "IND", "UAE", "SRB"];
  var CLS_LIST = ["OPT", "CAD", "LMIN", "LRAD", "IL7", "470", "49R", "29E"];
  var ST_LIST = ["PENDING", "APPROVED", "CONFLICT_SAIL", "HOLD_MEAS"];
  var BN_FALLBACK = [
    "Б/Н", "Б/Н Синий", "Б/Н Красный", "Б/Н Зелёный", "Б/Н Жёлтый",
    "Б/Н Белый", "Б/Н Оранжевый", "Б/Н Чёрный", "Б/Н Полоса-1", "Б/Н Полоса-2", "Б/Н Квадрат"
  ];
  window._s12State = { sort: "sail_display", onlyConf: false, cls: "", q: "", approvedCells: {} };

  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (k === "style") n.style.cssText = v;
      else if (k === "text") n.textContent = v;
      else if (k === "onclick") n.onclick = v;
      else if (k === "onchange") n.onchange = v;
      else if (k === "oninput") n.oninput = v;
      else if (k === "checked") n.checked = Boolean(v);
      else if (k === "selected") n.selected = Boolean(v);
      else if (k === "value") n.value = v;
      else n.setAttribute(k, String(v));
    });
    (kids || []).forEach(function (c) {
      if (typeof c === "string") n.appendChild(document.createTextNode(c));
      else if (c) n.appendChild(c);
    });
    return n;
  }

  window._s12El = el;
  window._s12Lists = { noc: NOC_LIST, cls: CLS_LIST, st: ST_LIST, bn: BN_FALLBACK };
  window._s12ApproveCell = function (uid, field, val) {
    var key = uid + "::" + field;
    var ok = confirm("Утвердить значение ячейки «" + (val || "ПУСТО") + "» для " + uid + "?\nОК = Да (утвердить), Отмена = Нет (оставить подсветку)");
    if (ok) window._s12State.approvedCells[key] = true;
    else delete window._s12State.approvedCells[key];
    window.renderStage12Mandate();
  };
  var el = window._s12El;
  var L = window._s12Lists;

  function selBox(opts, cur, onchg, style) {
    return el("select", { class: "dark-input", style: style || "min-width:68px;", onchange: onchg }, opts.map(function (o) {
      return el("option", { value: o, selected: String(o) === String(cur), text: o });
    }));
  }

  window._s12Sel = selBox;
  window._s12SaveRow = async function (row) {
    var rid = window.activeRegattaId || 1;
    await fetch("/api/v5/stage12/entries/" + rid, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(row)
    });
    window.renderStage12Mandate();
  };

  window.buildStage12TopControls = function (rid, areas) {
    var fleetNamesIn = el("input", { id: "s12-fleet-names", class: "dark-input", style: "width:230px;", value: "Золотой, Серебряный, Бронзовый" });
    var areaCodeIn = el("input", { id: "s12-area-code", class: "dark-input", style: "width:84px;", placeholder: "DELTA" });
    var areaTitleIn = el("input", { id: "s12-area-ru", class: "dark-input", style: "width:155px;", placeholder: "Название зоны" });
    var areaClsIn = el("input", { id: "s12-area-cls", class: "dark-input", style: "width:95px;", placeholder: "OPT,CAD" });
    var chips = (areas || []).map(function (a) {
      return el("span", { style: "display:inline-flex;align-items:center;gap:4px;padding:2px 7px;background:#0f172a;border:1px solid #38bdf8;border-radius:3px;font-size:11px;" }, [
        a.area_code + " (" + (a.classes_csv || "все") + ")",
        el("button", { type: "button", class: "btn btn-danger btn-xs", text: "×", onclick: async function () {
          await fetch("/api/v5/stage12/course_areas/" + rid + "/" + encodeURIComponent(a.area_code), { method: "DELETE" });
          window.renderStage12Mandate();
        } })
      ]);
    });
    return el("div", { style: "display:flex;flex-direction:column;gap:6px;margin-bottom:8px;padding:8px;background:#090d16;border:1px solid #1e293b;border-radius:4px;" }, [
      el("div", { style: "display:flex;flex-wrap:wrap;gap:6px;align-items:center;" }, [
        el("button", { type: "button", class: "btn btn-primary btn-xs", text: "Создать 3 дистанции (Alpha/Bravo/Charlie)", onclick: async function () {
          await fetch("/api/v5/stage12/course_areas/seed_default/" + rid, { method: "POST" });
          window.renderStage12Mandate();
        } }),
        areaCodeIn, areaTitleIn, areaClsIn,
        el("button", { type: "button", class: "btn btn-success btn-xs", text: "+ Дистанция", onclick: async function () {
          if (!areaCodeIn.value.trim()) return;
          await fetch("/api/v5/stage12/course_areas/" + rid, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ area_code: areaCodeIn.value, title_ru: areaTitleIn.value, classes_csv: areaClsIn.value })
          });
          window.renderStage12Mandate();
        } })
      ]),
      el("div", { style: "display:flex;flex-wrap:wrap;gap:5px;align-items:center;" }, chips),
      el("div", { style: "display:flex;flex-wrap:wrap;gap:6px;align-items:center;" }, [
        el("span", { style: "font-size:11.5px;color:#94a3b8;", text: "Флоты (через запятую):" }),
        fleetNamesIn,
        el("button", { type: "button", class: "btn btn-warning btn-xs", text: "Посев змейкой", onclick: async function () {
          var names = fleetNamesIn.value.split(",").map(function (s) { return s.trim(); }).filter(Boolean);
          await fetch("/api/v5/stage12/fleets/assign_snake/" + rid, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ class_code: window._s12State.cls || "OPT", stage: "QUALIFYING", fleet_names: names })
          });
          window.renderStage12Mandate();
        } })
      ])
    ]);
  };
  window.renderStage12Mandate = async function () {
    var host = document.getElementById("s12-mandate-host");
    if (!host) return;
    var rid = window.activeRegattaId || 1;
    var st = window._s12State;
    var qs = "?sort_by=" + encodeURIComponent(st.sort) + (st.cls ? "&class_code=" + encodeURIComponent(st.cls) : "") + (st.onlyConf ? "&only_conflicts=true" : "");
    var pair = await Promise.all([
      fetch("/api/v5/stage12/entries/" + rid + qs).then(function (r) { return r.json(); }).catch(function () { return { entries: [] }; }),
      fetch("/api/v5/stage12/course_areas/" + rid).then(function (r) { return r.json(); }).catch(function () { return { areas: [] }; })
    ]);
    var q = (st.q || "").trim().toLowerCase();
    var rows = (pair[0].entries || []).filter(function (r) {
      return !q || (String(r.sail_display) + " " + String(r.helm_name_ru) + " " + String(r.vfps_id)).toLowerCase().indexOf(q) !== -1;
    });
    function cellWrap(uid, field, val, node, isBad) {
      var okKey = uid + "::" + field;
      var warn = isBad && !st.approvedCells[okKey];
      var td = el("td", { style: "padding:4px;border-bottom:1px solid #1e293b;" + (warn ? "background:#3f1d1d;" : "") }, [node]);
      if (warn) td.appendChild(el("button", { type: "button", class: "btn btn-warning btn-xs", style: "margin-left:3px;", text: "?", onclick: function () { window._s12ApproveCell(uid, field, val); } }));
      return td;
    }
    var trs = rows.map(function (r) {
      var isConf = r.status === "CONFLICT_SAIL";
      return el("tr", { style: isConf ? "background:#351418;" : "" }, [
        cellWrap(r.entry_uid, "class_code", r.class_code, window._s12Sel(L.cls, r.class_code, function () { r.class_code = this.value; window._s12SaveRow(r); }), !r.class_code),
        cellWrap(r.entry_uid, "noc_code", r.noc_code, window._s12Sel(L.noc, r.noc_code, function () { r.noc_code = this.value; window._s12SaveRow(r); }), !r.noc_code),
        cellWrap(r.entry_uid, "sail_digits", r.sail_digits, el("input", { class: "dark-input", style: "width:68px;", value: r.sail_digits, onchange: function () { r.sail_digits = this.value; window._s12SaveRow(r); } }), isConf),
        cellWrap(r.entry_uid, "bn_variant", r.bn_variant, window._s12Sel([""].concat(L.bn), r.bn_variant || "", function () { r.bn_variant = this.value; window._s12SaveRow(r); }, "min-width:105px;"), isConf && r.sail_digits === "Б/Н"),
        cellWrap(r.entry_uid, "vfps_id", r.vfps_id, el("input", { class: "dark-input", style: "width:86px;", value: r.vfps_id || "", onchange: function () { r.vfps_id = this.value; window._s12SaveRow(r); } }), !r.vfps_id),
        cellWrap(r.entry_uid, "helm_name_ru", r.helm_name_ru, el("input", { class: "dark-input", style: "width:150px;", value: r.helm_name_ru || "", onchange: function () { r.helm_name_ru = this.value; window._s12SaveRow(r); } }), !r.helm_name_ru),
        el("td", { style: "padding:4px;font-size:11px;", text: r.fleet_name || "-" }),
        cellWrap(r.entry_uid, "status", r.status, window._s12Sel(L.st, r.status, function () { r.status = this.value; window._s12SaveRow(r); }, "min-width:108px;"), isConf)
      ]);
    });
    host.innerHTML = "";
    host.appendChild(window.buildStage12TopControls(rid, pair[1].areas || []));
    host.appendChild(el("div", { style: "overflow-x:auto;max-height:360px;" }, [el("table", { class: "sr-table" }, [
      el("thead", {}, [el("tr", {}, ["Класс", "NOC", "Парус / Б/Н", "Вариант Б/Н", "ID ВФПС", "ФИО участника", "Флот", "Статус"].map(function (h) { return el("th", { text: h }); }))]),
      el("tbody", {}, trs.length ? trs : [el("tr", {}, [el("td", { colspan: 8, text: "Заявок по фильтру нет" })])])
    ])]));
  };
  window.openStage12MandateModal = function () {
    var ov = document.getElementById("v5-modal-overlay");
    var tabs = document.getElementById("v5-modal-tabs");
    var body = document.getElementById("v5-modal-body");
    if (!ov || !tabs || !body) return;
    ov.classList.remove("hidden");
    ov.style.display = "flex";
    tabs.innerHTML = "";
    tabs.appendChild(el("strong", { style: "color:#38bdf8;margin-right:8px;", text: "МАНДАТНАЯ V2 (RU/EN · Б/Н · ФЛОТЫ)" }));
    var st = window._s12State;
    var bar = el("div", { style: "display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:8px;" }, [
      window._s12Sel([""].concat(L.cls), st.cls, function () { st.cls = this.value; window.renderStage12Mandate(); }),
      window._s12Sel(["sail_display", "noc_code", "vfps_id", "helm_name_ru", "fleet_name", "status"], st.sort, function () { st.sort = this.value; window.renderStage12Mandate(); }, "min-width:115px;"),
      el("input", { class: "dark-input", style: "width:160px;", placeholder: "Поиск парус / ФИО / ID", value: st.q, oninput: function () { st.q = this.value; window.renderStage12Mandate(); } }),
      el("label", { style: "font-size:11.5px;" }, [el("input", { type: "checkbox", checked: st.onlyConf, onchange: function () { st.onlyConf = this.checked; window.renderStage12Mandate(); } }), " Только конфликты номеров"]),
      el("button", { type: "button", class: "btn btn-success btn-xs", text: "+ Заявка (Б/Н)", onclick: function () { window._s12SaveRow({ class_code: st.cls || "OPT", noc_code: "RUS", sail_digits: "Б/Н", bn_variant: "Б/Н Синий", helm_name_ru: "" }); } })
    ]);
    body.innerHTML = "";
    body.appendChild(bar);
    body.appendChild(el("div", { id: "s12-mandate-host" }));
    window.renderStage12Mandate();
  };
  setInterval(function () {
    if (document.getElementById("s12-open-btn")) return;
    var nodes = document.querySelectorAll("button");
    for (var i = 0; i < nodes.length; i++) {
      if ((nodes[i].textContent || "").indexOf("Мандатная ВФПС") !== -1 && nodes[i].parentNode) {
        nodes[i].parentNode.insertBefore(el("button", { id: "s12-open-btn", type: "button", class: "btn btn-success btn-xs", text: "Таблица V2 (Б/Н · Зоны)", onclick: window.openStage12MandateModal }), nodes[i].nextSibling);
        break;
      }
    }
  }, 500);
})();

(function () {
  function addStage34Bar() {
    var host = document.getElementById("s12-mandate-host");
    if (!host || document.getElementById("s34-docs-bar")) return;
    var rid = window.activeRegattaId || 1;
    var el = window._s12El;
    var bar = el("div", { id: "s34-docs-bar", style: "display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:8px;padding:6px 8px;background:#071324;border:1px solid #38bdf8;border-radius:4px;" }, [
      el("a", { class: "btn btn-primary btn-xs", target: "_blank", href: "/api/v5/stage34/bilingual_entry_list/" + rid, text: "Список участников RU/EN (печать)" }),
      el("button", { type: "button", class: "btn btn-warning btn-xs", text: "Проверка комплекта документов", onclick: async function () {
        var r = await fetch("/api/v5/stage34/docs_completeness/" + rid).then(function (x) { return x.json(); });
        alert(r.ready_for_print ? "Комплект готов к печати и подписанию." : ("Блокеры перед печатью:\n- " + (r.blockers || []).join("\n- ")));
      } }),
      el("button", { type: "button", class: "btn btn-secondary btn-xs", text: "Рубеж 10 гонок (OPT)", onclick: async function () {
        var g = await fetch("/api/v5/stage34/qualifying_gate/" + rid + "?class_code=OPT&required_races=10").then(function (x) { return x.json(); });
        alert("Финальная серия разблокирована: " + (g.final_stage_unlocked ? "ДА" : "НЕТ (не закрыты 10 отборочных гонок во всех флотах)"));
      } })
    ]);
    host.prepend(bar);
  }
  setInterval(addStage34Bar, 450);
})();

(function () {
  function mountAreaPanel() {
    var bar = document.getElementById("s34-docs-bar");
    if (!bar || document.getElementById("s34-area-panel")) return;
    var rid = window.activeRegattaId || 1;
    var el = window._s12El;
    bar.appendChild(el("a", { id: "s34-area-panel", class: "btn btn-secondary btn-xs", target: "_blank", href: "/api/v5/stage34/bilingual_protest/" + rid, text: "ПК / Hearings RU/EN" }));
    bar.appendChild(el("a", { class: "btn btn-secondary btn-xs", target: "_blank", href: "/api/v5/stage34/bilingual_meas/" + rid, text: "NoR/SI & Обмер RU/EN" }));
  }
  setInterval(mountAreaPanel, 500);
})();

(function () {
  window._s12EditForeign = async function (uid) {
    var rid = window.activeRegattaId || 1;
    var wsId = prompt("World Sailing ID (WS ID):", "");
    if (wsId === null) return;
    var passNo = prompt("Номер паспорта / документа:", "");
    if (passNo === null) return;
    var insOk = prompt("Страховка / разрешение NOC (OK / номер полиса):", "OK");
    if (insOk === null) return;
    var contactEn = prompt("Контакт представителя команды (EN):", "");
    if (contactEn === null) return;
    await fetch("/api/v5/stage12/entries/" + rid + "/" + encodeURIComponent(uid) + "/foreign", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ws_id: wsId, passport_no: passNo, insurance_ok: insOk, team_contact_en: contactEn, foreign_clearance: 1 })
    });
    if (window.renderStage12Mandate) window.renderStage12Mandate();
  };
  setInterval(function () {
    var host = document.getElementById("s12-mandate-host");
    if (!host) return;
    host.querySelectorAll("tbody tr").forEach(function (tr) {
      if (tr.dataset.fBtn || tr.children.length < 8) return;
      var qBtn = tr.querySelector("button");
      var inp = tr.querySelector("input");
      if (!inp) return;
      tr.dataset.fBtn = "1";
      var btn = window._s12El("button", { type: "button", class: "btn btn-primary btn-xs", style: "margin-left:4px;", text: "INTL", onclick: function () {
        var uid = prompt("Введите entry_uid строки (например ENT-...):", "");
        if (uid) window._s12EditForeign(uid.trim());
      } });
      tr.lastElementChild.appendChild(btn);
      if (qBtn && !qBtn.title) qBtn.title = "Подтвердить ячейку Да/Нет";
    });
  }, 600);
})();

(function () {
  function attachAutoUid() {
    var host = document.getElementById("s12-mandate-host");
    if (!host) return;
    host.querySelectorAll("tbody tr").forEach(function (tr) {
      if (tr.dataset.uidBound || tr.children.length < 8) return;
      var qBtn = tr.querySelector("button[onclick], button");
      var m = qBtn && String(qBtn.onclick || "").match(/ENT-[A-Z0-9]+/);
      var uid = m ? m[0] : (tr.getAttribute("data-entry-uid") || "");
      var intlBtn = Array.prototype.find.call(tr.querySelectorAll("button"), function (b) { return b.textContent === "INTL"; });
      if (intlBtn && uid) {
        tr.dataset.uidBound = uid;
        intlBtn.title = "Карточка иностранца " + uid;
        intlBtn.onclick = function () { window._s12EditForeign(uid); };
      }
    });
  }
  function mountBrigadeForm() {
    var bar = document.getElementById("s34-docs-bar");
    if (!bar || document.getElementById("s34-brig-form")) return;
    var el = window._s12El;
    var zone = el("select", { id: "s34-brig-zone", class: "dark-input", style: "width:92px;" }, ["ALPHA", "BRAVO", "CHARLIE"].map(function (z) { return el("option", { value: z, text: z }); }));
    var role = el("select", { id: "s34-brig-role", class: "dark-input", style: "width:110px;" }, ["PRO", "START", "FINISH", "MARK", "UMPIRE"].map(function (r) { return el("option", { value: r, text: r }); }));
    var fio = el("input", { id: "s34-brig-fio", class: "dark-input", style: "width:140px;", placeholder: "ФИО судьи зоны" });
    var save = el("button", { type: "button", class: "btn btn-success btn-xs", text: "Назначить в зону", onclick: async function () {
      if (!fio.value.trim()) return;
      var rid = window.activeRegattaId || 1;
      await fetch("/api/v5/stage34/area_brigade/" + rid, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ area_code: zone.value, role_key: role.value, full_name: fio.value.trim() }) });
      fio.value = "";
    } });
    bar.appendChild(el("span", { id: "s34-brig-form", style: "display:inline-flex;flex-wrap:wrap;gap:4px;align-items:center;" }, [zone, role, fio, save]));
  }
  setInterval(function () { attachAutoUid(); mountBrigadeForm(); }, 450);
})();
