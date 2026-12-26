(function () {
  var TAB_MAP = {
    pulse: "server", server: "server", diag: "server",
    sim: "sim",
    roles: "access", access: "access", pins: "access",
    storage: "db", db: "db",
    theme: "ui", ui: "ui"
  };

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (k === "style") node.style.cssText = v;
      else if (k === "text") node.textContent = v;
      else if (k === "onclick") node.onclick = v;
      else if (k === "onchange") node.onchange = v;
      else if (k === "oninput") node.oninput = v;
      else if (k === "checked") node.checked = Boolean(v);
      else if (k === "selected") node.selected = Boolean(v);
      else if (k === "value") node.value = v;
      else node.setAttribute(k, String(v));
    });
    (children || []).forEach(function (ch) {
      if (typeof ch === "string") node.appendChild(document.createTextNode(ch));
      else if (ch) node.appendChild(ch);
    });
    return node;
  }

  async function reqJson(url, opts) {
    var r = await fetch(url, opts || { cache: "no-store" });
    return r.json();
  }

  window._tunRefresh = async function () {
    try {
      var d = await reqJson("/api/v5/tunnel/status");
      var inp = document.getElementById("sl-tun-host");
      if (inp) inp.value = d.host || "";
      var st = document.getElementById("sl-tun-st");
      if (st) {
        st.style.color = d.running && d.host ? "#4ade80" : "#94a3b8";
        st.textContent = d.running && d.host ? "АКТИВЕН" : "ОСТ";
      }
    } catch (_) {}
  };

  window._tunStart = async function () {
    var st = document.getElementById("sl-tun-st");
    if (st) { st.style.color = "#fde047"; st.textContent = "ПУСК..."; }
    try { await fetch("/api/v5/tunnel/start", { method: "POST" }); } catch (_) {}
    window._tunRefresh();
  };

  window._tunCopy = async function () {
    var v = (document.getElementById("sl-tun-host") || {}).value || "";
    if (!v || !navigator.clipboard) return;
    await navigator.clipboard.writeText(v);
    var btn = document.getElementById("sl-tun-copy-btn");
    if (btn) {
      btn.textContent = "Скопировано";
      setTimeout(function () { btn.textContent = "Копировать"; }, 1800);
    }
  };

  window._saveWindCfg = async function () {
    var g = Number((document.getElementById("sc-gust") || {}).value || 15);
    var sh = Number((document.getElementById("sc-shift") || {}).value || 6.5);
    await fetch("/api/race/command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "UPDATE_WIND_CONFIG", value: { gust_pct: g, shift_deg: sh } })
    });
  };

  window._simAction = async function (action) {
    var prof = (document.getElementById("sim-prof-sel") || {}).value || "Simulation_1";
    if (document.getElementById("sc-cls")) {
      await fetch("/api/v5/sim/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          boat_class: document.getElementById("sc-cls").value,
          boats_count: Number(document.getElementById("sc-cnt").value || 10),
          races_count: Number(document.getElementById("sc-rcnt").value || 5),
          prep_flag: document.getElementById("sc-flg").value,
          age_min: Number(document.getElementById("sc-amin").value || 9),
          age_max: Number(document.getElementById("sc-amax").value || 14),
          coach: document.getElementById("sc-coach").value
        })
      });
    }
    var r = await reqJson("/api/v5/sim/select_and_run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ profile: prof, action: action })
    });
    var lbl = document.getElementById("sim-st-lbl");
    if (lbl) lbl.textContent = r.running ? ("АКТИВЕН: " + r.active) : "ОСТАНОВЛЕН";
    var gb = document.getElementById("sl-kb-gaps-box");
    if (gb) renderKbGaps(gb);
  };

  window.dedupeInfinixProcs = async function () {
    try {
      await fetch("/api/v5/infinix/dedupe_procs", { method: "POST" });
      setTimeout(function () {
        if (window._slSec === "server") renderServerTab(document.getElementById("v5-modal-body"));
      }, 600);
    } catch (_) {}
  };

  async function renderKbGaps(box) {
    try {
      var cls = (document.getElementById("sc-cls") || {}).value || "";
      var q = cls ? ("?boat_class=" + encodeURIComponent(cls)) : "";
      var d = await reqJson("/api/v5/slesarka/kb_gaps" + q);
      if (d.has_gaps && Array.isArray(d.gaps) && d.gaps.length) {
        box.style.cssText = "margin:8px 0;padding:8px 10px;border-radius:4px;font-size:12px;background:#3b2506;border:1px solid #fbbf24;color:#fef3c7;";
        box.textContent = "Пробелы Базы знаний (" + d.boat_class + "): " + d.gaps.join(" | ");
      } else {
        box.style.cssText = "margin:8px 0;padding:8px 10px;border-radius:4px;font-size:12px;background:#071f13;border:1px solid #22c55e;color:#bbf7d0;";
        box.textContent = "База знаний для класса «" + (d.boat_class || "Оптимист") + "»: все формулы и параметры на месте.";
      }
    } catch (e) {
      box.textContent = "Не удалось проверить пробелы БЗ: " + e.message;
    }
  }

  async function runSmokeCheck(target) {
    var eps = [
      "/api/race/state", "/api/race/delta", "/api/v5/infinix/health",
      "/api/v5/slesarka/kb_gaps", "/api/v5/sim/profiles",
      "/api/v5/sim/config", "/api/v5/trener_docs/roster?coach=Ebobo",
      "/api/v5/coach/group_debrief"
    ];
    var out = [];
    for (var i = 0; i < eps.length; i++) {
      try {
        var r = await fetch(eps[i]);
        out.push(eps[i] + " -> HTTP " + r.status);
      } catch (_) {
        out.push(eps[i] + " -> ERR");
      }
    }
    target.innerHTML = "";
    target.appendChild(el("pre", {
      style: "background:#071324;padding:6px 8px;border:1px solid #38bdf8;border-radius:4px;font-size:11px;margin:0;",
      text: out.join("\n")
    }));
  }

  async function renderServerTab(body) {
    if (!body) return;
    body.textContent = "Загрузка телеметрии сервера Infinix...";
    var t0 = performance.now();
    var res = await Promise.all([
      reqJson("/api/v5/infinix/health").catch(function () { return {}; }),
      reqJson("/api/v5/slesarka/health").catch(function () { return {}; }),
      reqJson("/api/v5/slesarka/logs_tail?target=server&lines=30").catch(function () { return { lines: [] }; })
    ]);
    var rtt = Math.round(performance.now() - t0);
    var inf = res[0] || {}, slh = res[1] || {}, lg = res[2] || {};
    var normOk = inf.python_procs_count === 2 && Number(inf.disk_free_gb || 0) >= 2.0;
    var smokeBox = el("div", { style: "margin-bottom:8px;" });
    var card = el("div", { class: "panel-section" }, [
      el("div", { style: "display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;" }, [
        el("h3", { style: "margin:0;", text: "Сервер Infinix и ресурсы (" + (inf.ts || "--:--:--") + ")" }),
        el("div", { style: "display:flex;gap:6px;flex-wrap:wrap;" }, [
          el("button", { type: "button", class: "btn btn-xs btn-warning", text: "Сбросить дубли", onclick: window.dedupeInfinixProcs }),
          el("button", { type: "button", class: "btn btn-xs btn-primary", text: "Обновить", onclick: function () { renderServerTab(body); } })
        ])
      ]),
      el("div", {
        style: "padding:8px 10px;background:#070c16;border:1px solid " + (normOk ? "#4ade80" : "#f87171") + ";border-radius:4px;font-size:12px;margin-bottom:8px;",
        text: "Диск: " + (inf.disk_free_gb != null ? inf.disk_free_gb : (slh.disk_free_gb || 0)) + " / " + (inf.disk_total_gb || slh.disk_total_gb || 0) + " ГБ | RAM: " + (inf.ram_avail_mb || 0) + " / " + (inf.ram_total_mb || 0) + " МБ | БД: " + (inf.db_size_mb != null ? inf.db_size_mb : (slh.db_mb || 0)) + " МБ | Python: " + (inf.python_procs_count != null ? inf.python_procs_count : "?") + " (норма: 2) | RTT: " + rtt + " мс"
      }),
      el("div", { style: "display:flex;gap:6px;align-items:center;flex-wrap:wrap;padding:8px;background:#090d16;border:1px solid #1e293b;border-radius:4px;margin-bottom:8px;" }, [
        el("span", { style: "font-size:12px;", text: "Tailscale Infinix:" }),
        el("input", { id: "sl-tun-host", class: "dark-input", style: "max-width:210px;", readonly: "readonly", placeholder: "100.77.86.38:8000" }),
        el("span", { id: "sl-tun-st", style: "font-size:11px;font-weight:700;", text: "ОСТ" }),
        el("button", { type: "button", class: "btn btn-primary btn-xs", text: "Проверить", onclick: window._tunStart }),
        el("button", { id: "sl-tun-copy-btn", type: "button", class: "btn btn-secondary btn-xs", text: "Копировать", onclick: window._tunCopy }),
        el("button", { type: "button", class: "btn btn-green btn-xs", text: "Автопроверка API", onclick: function () { runSmokeCheck(smokeBox); } })
      ]),
      smokeBox,
      el("pre", {
        style: "background:#050911;padding:8px;border:1px solid #1e293b;border-radius:4px;max-height:210px;overflow:auto;font-size:11px;white-space:pre-wrap;",
        text: (lg.lines || []).join("\n") || "Лог сервера пуст"
      })
    ]);
    body.innerHTML = "";
    body.appendChild(card);
    window._tunRefresh();
  }

  function makeSelect(id, opts, selectedVal, onchange) {
    return el("select", { id: id, class: "dark-input", onchange: onchange }, opts.map(function (v) {
      return el("option", { value: v, selected: String(v) === String(selectedVal), text: String(v) });
    }));
  }

  async function renderSimTab(body) {
    if (!body) return;
    var pair = await Promise.all([
      reqJson("/api/v5/sim/profiles").catch(function () { return {}; }),
      reqJson("/api/v5/sim/config").catch(function () { return {}; })
    ]);
var d = pair[0] || {}, cf = pair[1] || {}, c = cf.config || {};
var profiles = (d.profiles || ["Simulation_1"]).filter(function (n) {
return !/^fleet_ai(.py)?$/i.test(String(n));
}).map(function (n) { return String(n).replace(/.py$/i, ""); });
var activeProf = d.active || "Simulation_1";
var wc = (window.lastState && window.lastState.race && window.lastState.race.wind_config) || {};
var gust = wc.gust_pct != null ? wc.gust_pct : 15;
var shift = wc.shift_deg != null ? wc.shift_deg : 6.5;
var gapsBox = el("div", { id: "sl-kb-gaps-box", text: "Проверка Базы знаний..." });
var gustLbl = el("b", { id: "sc-gust-l", text: gust + "%" });
var shiftLbl = el("b", { id: "sc-shift-l", text: shift + "°" });
var grid = el("div", { style: "display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:10px;" }, [
el("label", {}, ["Профиль", el("br"), makeSelect("sim-prof-sel", profiles, activeProf)]),
el("label", {}, ["Класс яхт", el("br"), makeSelect("sc-cls", cf.classes || ["Оптимист", "Луч", "Кадет", "420", "ILCA 4", "49er", "Микро"], c.boat_class || "Оптимист", function () { renderKbGaps(gapsBox); })]),
el("label", {}, ["Яхт в классе", el("br"), el("input", { id: "sc-cnt", type: "number", min: 2, max: 30, class: "dark-input", value: c.boats_count || 10 })]),
el("label", {}, ["Гонок в серии", el("br"), el("input", { id: "sc-rcnt", type: "number", min: 1, max: 15, class: "dark-input", value: c.races_count || 5 })]),
el("label", {}, ["Флаг ППГ-25", el("br"), makeSelect("sc-flg", cf.flags || ["P", "I", "Z", "U", "BLACK"], c.prep_flag || "P")]),
el("label", {}, ["Возраст от", el("br"), el("input", { id: "sc-amin", type: "number", min: 7, max: 75, class: "dark-input", value: c.age_min || 9 })]),
el("label", {}, ["Возраст до", el("br"), el("input", { id: "sc-amax", type: "number", min: 8, max: 80, class: "dark-input", value: c.age_max || 14 })]),
el("label", {}, ["Тренер", el("br"), makeSelect("sc-coach", cf.coaches || ["Ebobo"], c.coach || "Ebobo")])
]);
body.innerHTML = "";
body.appendChild(el("div", { class: "panel-section" }, [
el("div", { style: "display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;" }, [
el("h3", { style: "margin:0;", text: "Симулятор, флот и База знаний" }),
el("span", { id: "sim-st-lbl", style: "font-weight:700;color:" + (d.running ? "#4ade80" : "#94a3b8") + ";", text: d.running ? ("АКТИВЕН: " + activeProf) : "ОСТАНОВЛЕН" })
]),
grid,
el("div", { style: "display:flex;gap:14px;margin-bottom:10px;font-size:12px;" }, [
el("label", { style: "flex:1;" }, ["Порывы ветра: ", gustLbl, el("input", { id: "sc-gust", type: "range", min: 0, max: 40, step: 1, value: gust, style: "width:100%;", oninput: function () { gustLbl.textContent = this.value + "%"; window._saveWindCfg(); } })]),
el("label", { style: "flex:1;" }, ["Амплитуда заходов: ", shiftLbl, el("input", { id: "sc-shift", type: "range", min: 0, max: 25, step: 0.5, value: shift, style: "width:100%;", oninput: function () { shiftLbl.textContent = this.value + "°"; window._saveWindCfg(); } })])
]),
el("div", { style: "display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;" }, [
el("button", { type: "button", class: "btn btn-green btn-sm", text: "Сохранить и запустить", onclick: function () { window._simAction("START"); } }),
el("button", { type: "button", class: "btn btn-red btn-sm", text: "Стоп", onclick: function () { window._simAction("STOP"); } }),
el("button", { type: "button", class: "btn btn-dark btn-sm", text: "Стенд 17 приборов", onclick: function () { if (window.openSlesarkaGaugesBench) window.openSlesarkaGaugesBench(); } })
]),
gapsBox
]));
renderKbGaps(gapsBox);
}
async function renderAccessTab(body) {
if (!body) return;
var d = await reqJson("/api/v5/slesarka/pins").catch(function () { return {}; });
var rows = d.personal_pins || d.pins || [];
var tbl = el("table", { class: "sr-table" }, [
el("thead", {}, [el("tr", {}, ["Роль", "ФИО", "Категория", "PIN"].map(function (h) { return el("th", { text: h }); }))]),
el("tbody", {}, rows.length ? rows.map(function (p) {
return el("tr", {}, [
el("td", { text: p.role || "" }),
el("td", { text: p.full_name || "" }),
el("td", { text: p.judge_category || "-" }),
el("td", { text: p.pin_code || p.pin || "-" })
]);
}) : [el("tr", {}, [el("td", { colspan: 4, text: "Записей нет" })])])
]);
body.innerHTML = "";
body.appendChild(el("div", { class: "panel-section" }, [el("h3", { text: "Доступ и PIN-коды бригады" }), tbl]));
}
async function renderDbTab(body) {
if (!body) return;
var res = await Promise.all([
reqJson("/api/v5/slesarka/backups").catch(function () { return {}; }),
reqJson("/api/v5/slesarka/audit_log").catch(function () { return {}; })
]);
var bks = (res[0] && res[0].backups) || [];
var aud = (res[1] && res[1].items) || [];
body.innerHTML = "";
body.appendChild(el("div", { class: "panel-section" }, [
el("h3", { text: "БД и бэкапы (audit_log: " + aud.length + ")" }),
el("div", { style: "display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;" }, [
el("button", { type: "button", class: "btn btn-success btn-xs", text: "Создать снимок БД", onclick: async function () { await fetch("/api/v5/slesarka/backup", { method: "POST" }); renderDbTab(body); } }),
el("button", { type: "button", class: "btn btn-warning btn-xs", text: "Очистить .bak/.tmp", onclick: async function () { await fetch("/api/v5/slesarka/clean_logs", { method: "POST" }); renderDbTab(body); } }),
el("a", { class: "btn btn-primary btn-xs", href: "/api/v5/tracks/download", download: "tracks.csv", text: "Скачать tracks CSV" }),
el("button", { type: "button", class: "btn btn-danger btn-xs", text: "Восстановить из снимка", onclick: async function () {
var fn = prompt("Имя файла .db из каталога backups:");
if (!fn) return;
await fetch("/api/v5/slesarka/backups/restore", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: fn.trim() }) });
renderDbTab(body);
} })
]),
el("div", {}, bks.length ? bks.map(function (b) { return el("div", { text: b.name + " (" + b.size_kb + " КБ)" }); }) : [el("div", { text: "Нет снимков" })])
]));
}
async function renderUiTab(body) {
if (!body) return;
var cur = ((await reqJson("/api/v5/slesarka/ui_theme").catch(function () { return {}; })).theme) || {};
var p = window.getParusPlateCfg ? window.getParusPlateCfg() : { showSail: true, showSpd: true, showAng: true, showDist: false, fontPx: 11, bg: "#070e1c", bd: "#38bdf8", fg: "#f8fafc" };
body.innerHTML = "";
body.appendChild(el("div", { class: "panel-section" }, [
el("h3", { text: "Внешний вид интерфейса и плашек яхт" }),
el("div", { style: "display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:8px;background:#090d16;border:1px solid #1e293b;border-radius:4px;margin-bottom:8px;" }, [
el("b", { text: "Тема кнопок:" }),
makeSelect("sl-ui-preset", ["sharp", "bold", "compact"], cur.preset || "sharp"),
el("label", {}, ["Кегль ", el("input", { id: "sl-ui-size", type: "number", min: 10, max: 16, value: cur.btnSize || 12, class: "dark-input", style: "width:54px;" })]),
makeSelect("sl-ui-wt", ["500", "600", "700"], String(cur.btnWeight || 600)),
el("label", {}, ["Радиус ", el("input", { id: "sl-ui-rad", type: "number", min: 0, max: 10, value: cur.radius != null ? cur.radius : 3, class: "dark-input", style: "width:50px;" })]),
el("button", { type: "button", class: "btn btn-primary btn-xs", text: "Применить вид", onclick: async function () {
var pr = document.getElementById("sl-ui-preset").value;
var cfg = { preset: pr, btnSize: Number(document.getElementById("sl-ui-size").value || 12), btnWeight: Number(document.getElementById("sl-ui-wt").value || 600), radius: Number(document.getElementById("sl-ui-rad").value || 3), padY: pr === "bold" ? 6 : 4, padX: pr === "bold" ? 12 : 9, shadow: pr === "bold" };
if (window.applyParusTheme) window.applyParusTheme(cfg);
await fetch("/api/v5/slesarka/ui_theme", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cfg) });
} })
]),
el("div", { style: "display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:8px;background:#090d16;border:1px solid #1e293b;border-radius:4px;" }, [
el("b", { text: "Плашка яхты:" }),
el("label", {}, [el("input", { id: "pl-sail", type: "checkbox", checked: p.showSail }), " Парус"]),
el("label", {}, [el("input", { id: "pl-spd", type: "checkbox", checked: p.showSpd }), " Скорость"]),
el("label", {}, [el("input", { id: "pl-ang", type: "checkbox", checked: p.showAng }), " Угол"]),
el("label", {}, [el("input", { id: "pl-dist", type: "checkbox", checked: p.showDist }), " Дистанция"]),
el("label", {}, ["Шрифт ", el("input", { id: "pl-font", type: "number", min: 8, max: 18, value: p.fontPx || 11, style: "width:48px;" })]),
el("label", {}, ["Фон ", el("input", { id: "pl-bg", type: "color", value: p.bg || "#070e1c" })]),
el("label", {}, ["Рамка ", el("input", { id: "pl-bd", type: "color", value: p.bd || "#38bdf8" })]),
el("label", {}, ["Текст ", el("input", { id: "pl-fg", type: "color", value: p.fg || "#f8fafc" })]),
el("button", { type: "button", class: "btn btn-primary btn-xs", text: "Применить плашку", onclick: function () {
if (!window.applyParusPlateCfg) return;
window.applyParusPlateCfg({
showSail: document.getElementById("pl-sail").checked,
showSpd: document.getElementById("pl-spd").checked,
showAng: document.getElementById("pl-ang").checked,
showDist: document.getElementById("pl-dist").checked,
fontPx: Number(document.getElementById("pl-font").value) || 11,
bg: document.getElementById("pl-bg").value,
bd: document.getElementById("pl-bd").value,
fg: document.getElementById("pl-fg").value
});
} })
])
]));
}
window.openSlesarka = function (initialSec) {
var sec = TAB_MAP[initialSec] || "server";
window._slSec = sec;
var ws = document.getElementById("v5-workspace-modal");
if (ws) ws.classList.add("hidden");
var ov = document.getElementById("v5-modal-overlay");
var tabs = document.getElementById("v5-modal-tabs");
var body = document.getElementById("v5-modal-body");
if (!ov || !tabs || !body) return;
ov.classList.remove("hidden");
ov.style.display = "flex";
var items = [
["server", "Сервер и ресурсы"],
["sim", "Симулятор и БЗ"],
["access", "Доступ и PIN"],
["db", "БД и бэкапы"],
["ui", "Внешний вид и плашки"]
];
tabs.innerHTML = "";
tabs.appendChild(el("strong", { style: "color:#f59e0b;margin-right:8px;", text: "СЛЕСАРКА" }));
items.forEach(function (it) {
tabs.appendChild(el("button", {
type: "button",
class: "btn btn-sm " + (it[0] === sec ? "btn-primary" : "btn-dark"),
text: it[1],
onclick: function () { window.openSlesarka(it[0]); }
}));
});
if (sec === "server") renderServerTab(body);
else if (sec === "sim") renderSimTab(body);
else if (sec === "access") renderAccessTab(body);
else if (sec === "db") renderDbTab(body);
else renderUiTab(body);
};
window.openSlesarkaConsole5 = window.openSlesarka;
})();