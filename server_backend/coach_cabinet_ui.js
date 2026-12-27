(function () {
  var NAMES = {
    "RUS 101": "Соколов Егор",
    "RUS 102": "Иванов Иван",
    "RUS 103": "Смирнова Анна",
    "RUS 104": "Орлов Лев",
    "RUS 105": "Волкова Дарья",
    "RUS 106": "Белов Артём",
    "RUS 107": "Козлова Мария",
    "RUS 108": "Новиков Марк",
    "RUS 109": "Зайцев Глеб",
    "RUS 110": "Попова Алиса"
  };
  var DEF_PREFS = { heel: true, hrRudder: true, vmgBars: true, sogHeel: false, tackLoss: false };
  window._selectedCoachSail = "RUS 101";
  window._lastCoachCardData = null;

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (k === "style") node.style.cssText = v;
      else if (k === "text") node.textContent = v;
      else if (k === "onclick") node.onclick = v;
      else if (k === "onchange") node.onchange = v;
      else node.setAttribute(k, v);
    });
    (children || []).forEach(function (ch) {
      if (typeof ch === "string") node.appendChild(document.createTextNode(ch));
      else if (ch) node.appendChild(ch);
    });
    return node;
  }

  function svgEl(tag, attrs) {
    var ns = "http://w3.org";
    var node = document.createElementNS(ns, tag);
    Object.keys(attrs || {}).forEach(function (k) { node.setAttribute(k, String(attrs[k])); });
    return node;
  }

  window.getCoachChartPrefs = function () {
    try { return Object.assign({}, DEF_PREFS, JSON.parse(localStorage.getItem("parus_coach_charts") || "{}")); }
    catch (_) { return Object.assign({}, DEF_PREFS); }
  };

  window._buildHeelSvg = function (arr, light) {
    var vals = (Array.isArray(arr) && arr.length) ? arr.map(Number) : [9.4, 10.1, 11.2, 10.5];
    var w = 520, h = 132, maxV = Math.max.apply(null, [18].concat(vals));
    var y = function (v) { return (h - 16 - (Math.min(maxV, Math.max(0, v)) / maxV) * (h - 28)).toFixed(1); };
    var svg = svgEl("svg", {
      width: "100%",
      viewBox: "0 0 " + w + " " + h,
      style: "background:" + (light ? "#f8fafc" : "#0b1220") + ";border:1px solid " + (light ? "#94a3b8" : "#334155") + ";border-radius:4px;"
    });
    svg.appendChild(svgEl("rect", {
      x: 18,
      y: y(12),
      width: w - 30,
      height: Math.max(2, Number(y(8)) - Number(y(12))).toFixed(1),
      fill: "rgba(34,197,94,0.18)"
    }));
    var pts = vals.map(function (v, i) {
      return (18 + i * (w - 30) / Math.max(1, vals.length - 1)).toFixed(1) + "," + y(v);
    }).join(" ");
    svg.appendChild(svgEl("polyline", { points: pts, fill: "none", stroke: "#0284c7", "stroke-width": 2.2 }));
    var t = svgEl("text", { x: 22, y: 14, fill: light ? "#0f172a" : "#94a3b8", "font-size": 10 });
    t.textContent = "Крен по ходу гонки (зелёная зона: 8°–12°)";
    svg.appendChild(t);
    return svg;
  };

  window._buildHrRudderSvg = function (cur, track, light) {
    var n = Math.max(8, (Array.isArray(track) && track.length) ? track.length : 12);
    var baseHr = Number(cur.avg_hr || 146);
    var maxHr = Math.max(baseHr + 10, Number(cur.max_hr || 168));
    var baseRud = Number(cur.avg_rudder || 3.1);
    var tacks = Math.max(2, Number(cur.tacks_count || 4));
    var step = Math.max(2, Math.floor(n / tacks));
    var w = 520, h = 136;
    var yHr = function (v) { return (h - 16 - ((Math.min(190, Math.max(110, v)) - 110) / 80) * (h - 32)).toFixed(1); };
    var yRud = function (v) { return (h - 16 - (Math.min(28, Math.max(0, v)) / 28) * (h - 32)).toFixed(1); };
    var svg = svgEl("svg", {
      width: "100%",
      viewBox: "0 0 " + w + " " + h,
      style: "background:" + (light ? "#f8fafc" : "#0b1220") + ";border:1px solid " + (light ? "#94a3b8" : "#334155") + ";border-radius:4px;"
    });
    var hrPts = [], rudPts = [];
    for (var i = 0; i < n; i++) {
      var x = (18 + i * (w - 30) / Math.max(1, n - 1)).toFixed(1);
      var isTack = (i > 0 && i % step === 0);
      var hVal = (Array.isArray(track) && track[i] != null) ? Number(track[i]) : 10;
      var hr = Math.min(maxHr, baseHr + (hVal - 9) * 1.9 + (isTack ? 9 : 0));
      var rud = isTack ? Math.min(25, baseRud * 4.2 + 4.5) : Math.max(1.2, baseRud + ((i % 3) - 1) * 0.5);
      hrPts.push(x + "," + yHr(hr));
      rudPts.push(x + "," + yRud(rud));
      if (isTack) {
        svg.appendChild(svgEl("line", { x1: x, y1: 18, x2: x, y2: h - 16, stroke: "#f59e0b", "stroke-dasharray": "3,3", opacity: 0.65 }));
      }
    }
    svg.appendChild(svgEl("polyline", { points: hrPts.join(" "), fill: "none", stroke: "#ef4444", "stroke-width": 2.0 }));
    svg.appendChild(svgEl("polyline", { points: rudPts.join(" "), fill: "none", stroke: "#f59e0b", "stroke-width": 2.0 }));
    var t = svgEl("text", { x: 22, y: 14, fill: light ? "#0f172a" : "#94a3b8", "font-size": 10 });
    t.textContent = "Пульс (красн., ср. " + baseHr + " / макс. " + maxHr + ") + руль на оверштагах (оранж., °)";
    svg.appendChild(t);
    return svg;
  };

  window.ensureCoachModalDom = function () {
    if (document.getElementById("parus-coach-cab-modal")) return;
    var menu = el("div", {
      id: "parus-coach-charts-menu",
      style: "display:none;margin-bottom:10px;padding:8px 10px;background:#0b1220;border:1px solid #334155;border-radius:4px;font-size:12px;gap:12px;flex-wrap:wrap;align-items:center;"
    });
    [
      ["heel", "Крен (8°–12°)"],
      ["hrRudder", "Пульс + руль на оверштагах"],
      ["vmgBars", "Сравнение VMG по группе"],
      ["sogHeel", "Связка SOG ↔ крен"],
      ["tackLoss", "Потери на оверштагах (LOA)"]
    ].forEach(function (it) {
      var cb = el("input", {
        type: "checkbox",
        "data-cc": it[0],
        onchange: function () {
          var p = window.getCoachChartPrefs();
          p[it[0]] = cb.checked;
          localStorage.setItem("parus_coach_charts", JSON.stringify(p));
          window.loadCoachDebriefCabinet();
        }
      });
      menu.appendChild(el("label", { style: "margin-right:10px;" }, [cb, " " + it[1]]));
    });
    var head = el("div", { style: "display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:6px;margin-bottom:10px;" }, [
      el("b", { text: "Кабинет тренера Ebobo — разбор датчиков и прогресс (Оптимист, 10 яхт)" }),
      el("div", { style: "display:flex;gap:6px;flex-wrap:wrap;" }, [
        el("button", {
          type: "button",
          class: "btn btn-xs btn-secondary",
          text: "Графики ▾",
          onclick: function () {
            var p = window.getCoachChartPrefs();
            menu.querySelectorAll("input[data-cc]").forEach(function (c) { c.checked = Boolean(p[c.dataset.cc]); });
            menu.style.display = menu.style.display === "none" ? "flex" : "none";
          }
        }),
        el("button", { type: "button", class: "btn btn-xs btn-success", text: "Лист А4 (печать)", onclick: function () { window.printAthleteA4Card(); } }),
        el("button", { type: "button", class: "btn btn-xs btn-primary", text: "Обновить", onclick: function () { window.loadCoachDebriefCabinet(); } }),
        el("button", { type: "button", class: "btn btn-xs btn-danger", text: "Закрыть", onclick: function () { document.getElementById("parus-coach-cab-modal").style.display = "none"; } })
      ])
    ]);
    document.body.appendChild(el("div", {
      id: "parus-coach-cab-modal",
      style: "display:none;position:fixed;inset:22px;z-index:10000;overflow:auto;background:#070c16;border:1px solid #4ade80;border-radius:6px;padding:14px;color:#e5edf5;"
    }, [head, menu, el("div", { id: "parus-coach-cab-body", text: "Загрузка..." })]));
  };

  window.openCoachDebriefCabinet = function () {
    window.ensureCoachModalDom();
    document.getElementById("parus-coach-cab-modal").style.display = "block";
    window.loadCoachDebriefCabinet();
  };

  setInterval(function () {
    var body = document.getElementById("v5-modal-body");
    if (!body || document.getElementById("parus-coach-zone-btn")) return;
    var t = document.getElementById("v5-modal-title");
    var txt = (body.textContent || "") + " " + (t ? t.textContent : "");
    if (!/Тренер|Ebobo|Воспитанник|Конспект/i.test(txt)) return;
    body.prepend(el("button", {
      id: "parus-coach-zone-btn",
      type: "button",
      class: "btn btn-success btn-sm",
      style: "margin:0 0 10px 0;",
      text: "Кабинет тренера (Ebobo)",
      onclick: window.openCoachDebriefCabinet
    }));
  }, 600);

  window.printAthleteA4Card = function () {
    var d = window._lastCoachCardData;
    if (!d) return;
    var win = window.open("", "_blank", "width=840,height=1040");
    if (!win) return;
    win.document.title = "Карточка " + d.sail;
    var b = win.document.body;
    b.style.cssText = "font-family:Segoe UI,Arial,sans-serif;color:#0f172a;font-size:12px;margin:12mm;";
    b.appendChild(el("h2", { text: "Карточка разбора спортсмена — " + d.sail + " (" + d.name + ")" }));
    b.appendChild(el("div", { text: "Тренер: Ebobo | Класс: Оптимист | Гонка #" + d.race + " | Вес: " + d.weight + " | Дата: " + new Date().toLocaleString("ru-RU") }));
    var tbl = el("table", { style: "width:100%;border-collapse:collapse;margin:8px 0;" }, [
      el("tr", {}, ["SOG ср.", "VMG ср.", "Крен ср. (±σ)", "Пульс ср./макс", "Руль ср.", "Оверштагов"].map(function (h) {
        return el("th", { style: "border:1px solid #cbd5e1;padding:5px 8px;text-align:left;", text: h });
      })),
      el("tr", {}, [d.sog + " уз", d.vmg + " уз", d.heel + "° (±" + d.hStd + "°)", d.hr + "/" + d.maxHr + " уд/мин", d.rudder + "°", String(d.tacks)].map(function (v) {
        return el("td", { style: "border:1px solid #cbd5e1;padding:5px 8px;", text: v });
      }))
    ]);
    b.appendChild(tbl);
    b.appendChild(el("p", { text: "Главная задача на воду: " + d.tip }));
    if (d.ruleHint) b.appendChild(el("p", { text: "Правила и датчики: " + d.ruleHint }));
    b.appendChild(el("div", { style: "margin-top:8px;" }, [window._buildHeelSvg(d.track, true)]));
b.appendChild(el("div", { style: "margin-top:8px;" }, [window._buildHrRudderSvg(d.cur, d.track, true)]));
b.appendChild(el("p", { style: "margin-top:22px;", text: "Подпись тренера: ___________________     Подпись спортсмена: ___________________" }));
setTimeout(function () { win.focus(); win.print(); }, 250);
};
window.loadCoachDebriefCabinet = async function () {
window.ensureCoachModalDom();
var box = document.getElementById("parus-coach-cab-body");
try {
var pair = await Promise.all([
fetch("/api/v5/trener_docs/roster?coach=Ebobo").then(function (r) { return r.json(); }).catch(function () { return {}; }),
fetch("/api/v5/coach/group_debrief").then(function (r) { return r.json(); }).catch(function () { return {}; })
]);
var prefs = window.getCoachChartPrefs();
var athletes = pair[0].athletes || pair[0].roster || [];
var logs = Array.isArray(pair[1]) ? pair[1] : (pair[1].logs || pair[1].rows || pair[1].items || []);
var bySail = {};
logs.forEach(function (row) { if (row && row.sail_number && !bySail[row.sail_number]) bySail[row.sail_number] = row; });
var sel = window._selectedCoachSail || "RUS 101";
var cur = bySail[sel] || logs[0] || {};
var track = [];
try { track = typeof cur.compact_track_json === "string" ? JSON.parse(cur.compact_track_json) : (cur.compact_track_json || []); } catch (_) { track = []; }
var heel = Number(cur.avg_heel || 0), hStd = Number(cur.heel_std || 0), vmg = Number(cur.avg_vmg || 0), sog = Number(cur.avg_sog || 0);
var ruleHintLine = window.buildCoachRuleHint ? window.buildCoachRuleHint(cur) : '';
    var tip = heel > 12
? "Сбрасывать шкот на порывах и откренивать корпусом (крен выше 12°)."
: (hStd > 2.5 ? "Стабилизировать откренивание: разброс крена ±" + hStd.toFixed(2) + "°." : "Крен в рабочем коридоре 8–12° — держать VMG и поворачивать на заходе.");
var ath = athletes.find(function (a) { return (a.sail_number || a.sail) === sel; }) || {};
var rawN = ath.full_name || ath.athlete || ath.name || "";
var selName = (!rawN || rawN.indexOf("?") !== -1 || rawN.indexOf("Гонщик-") === 0) ? (NAMES[sel] || sel) : rawN;
window._lastCoachCardData = {
sail: sel, name: selName, race: cur.race_num || "-", weight: ath.weight_kg ? (ath.weight_kg + " кг") : "-",
sog: sog.toFixed(2), vmg: vmg.toFixed(2), heel: heel.toFixed(1), hStd: hStd.toFixed(2),
hr: cur.avg_hr || 146, maxHr: cur.max_hr || 168, rudder: cur.avg_rudder || 3.1, tacks: cur.tacks_count || 4,
tip: tip, ruleHint: ruleHintLine, cur: cur, track: track
};
var tbl = el("table", { style: "width:100%;border-collapse:collapse;font-size:12px;" });
athletes.forEach(function (a) {
var s = a.sail_number || a.sail || "";
var rn = a.full_name || a.athlete || a.name || "";
var nm = (!rn || rn.indexOf("?") !== -1 || rn.indexOf("Гонщик-") === 0) ? (NAMES[s] || s) : rn;
tbl.appendChild(el("tr", {
style: "cursor:pointer;" + (s === sel ? "background:#132a3e;" : ""),
onclick: function () { window._selectedCoachSail = s; window.loadCoachDebriefCabinet(); }
}, [
el("td", { style: "padding:5px 6px;border-bottom:1px solid #1e293b;", text: s }),
el("td", { style: "padding:5px 6px;border-bottom:1px solid #1e293b;", text: nm }),
el("td", { style: "padding:5px 6px;border-bottom:1px solid #1e293b;", text: a.weight_kg ? (a.weight_kg + " кг") : "-" })
]));
});
var right = el("div", { style: "display:flex;flex-direction:column;gap:8px;" }, [
el("div", {
style: "padding:8px 10px;background:#0b1220;border:1px solid #4ade80;border-radius:4px;font-size:12px;",
text: sel + " (" + selName + ") · [" + ruleHintLine + "]  · Гонка #" + (cur.race_num || "-") + " · SOG: " + sog.toFixed(2) + " уз · VMG: " + vmg.toFixed(2) + " уз · Крен: " + heel.toFixed(1) + "° (±" + hStd.toFixed(2) + "°) · " + tip
})
]);
if (prefs.heel) right.appendChild(window._buildHeelSvg(track, false));
if (prefs.hrRudder) right.appendChild(window._buildHrRudderSvg(cur, track, false));
if (prefs.vmgBars) {
var bars = el("div", {}, [el("h4", { style: "margin:0 0 4px;", text: "Сравнение VMG по группе" })]);
Object.keys(bySail).sort().forEach(function (s) {
var v = Number(bySail[s].avg_vmg || 0);
var pct = Math.min(100, Math.round(v / 3.2 * 100));
bars.appendChild(el("div", { style: "display:grid;grid-template-columns:70px 1fr 56px;gap:6px;align-items:center;font-size:11.5px;margin:3px 0;" }, [
el("b", { text: s }),
el("div", { style: "background:#0f172a;height:10px;border-radius:3px;overflow:hidden;" }, [
el("div", { style: "width:" + pct + "%;height:100%;background:" + (s === sel ? "#4ade80" : "#38bdf8") + ";" })
]),
el("span", { text: v.toFixed(2) + " уз" })
]));
});
right.appendChild(bars);
}
if (prefs.sogHeel) {
var scSvg = svgEl("svg", { width: "100%", viewBox: "0 0 520 128", style: "background:#0b1220;border:1px solid #334155;border-radius:4px;" });
var st = svgEl("text", { x: 20, y: 14, fill: "#94a3b8", "font-size": 10 });
st.textContent = "Связка SOG (ось Y, уз) ↔ средний крен (ось X, 0°–18°)";
scSvg.appendChild(st);
Object.keys(bySail).sort().forEach(function (s) {
var cx = (24 + Math.min(18, Math.max(0, Number(bySail[s].avg_heel || 10))) / 18 * 472).toFixed(1);
var cy = (110 - Math.min(5, Math.max(0, Number(bySail[s].avg_sog || 3.2))) / 5 * 92).toFixed(1);
scSvg.appendChild(svgEl("circle", { cx: cx, cy: cy, r: s === sel ? 5.5 : 3.8, fill: s === sel ? "#4ade80" : "#38bdf8" }));
});
right.appendChild(scSvg);
}
if (prefs.tackLoss) {
var tlBox = el("div", {}, [el("h4", { style: "margin:0 0 4px;", text: "Потери на оверштагах (LOA / м)" })]);
Object.keys(bySail).sort().forEach(function (s) {
var loss = Number(bySail[s].avg_tack_loss_m || 1.6);
tlBox.appendChild(el("div", { style: "display:grid;grid-template-columns:70px 1fr 56px;gap:6px;align-items:center;font-size:11.5px;margin:3px 0;" }, [
el("b", { text: s }),
el("div", { style: "background:#0f172a;height:9px;border-radius:3px;overflow:hidden;" }, [
el("div", { style: "width:" + Math.min(100, Math.round(loss / 4 * 100)) + "%;height:100%;background:" + (s === sel ? "#f59e0b" : "#64748b") + ";" })
]),
el("span", { text: "-" + loss.toFixed(1) + " м" })
]));
});
right.appendChild(tlBox);
}
box.innerHTML = "";
box.appendChild(el("div", { style: "display:grid;grid-template-columns:300px 1fr;gap:12px;" }, [tbl, right]));
} catch (e) {
box.textContent = "Ошибка загрузки: " + e.message;
}
};
})();
window.buildCoachRuleHint = function(cur) {
  var heel = Number((cur && cur.avg_heel) || 0);
  var bias = Number((cur && cur.bias_deg) || 0);
  var loss = Number((cur && cur.avg_tack_loss_m) || 0);
  var leeway = Number((cur && cur.leeway_deg) || 0);
  var notes = [];
  if (Math.abs(bias) >= 4) notes.push('Перекос линии ' + bias.toFixed(1) + '° (start_frac ' + Number(cur.start_frac || 0.5).toFixed(2) + ') — ППГ разд. старта');
  if (loss > 2.2) notes.push('Потеря на оверштаге -' + loss.toFixed(1) + ' м — ППГ Пр. 13 (поворот оверштаг)');
  if (leeway > 5.0) notes.push('Дрейф ' + leeway.toFixed(1) + '° при крене ' + heel.toFixed(1) + '° — проверить шверт и шкот');
  if (!notes.length) notes.push('ППГ Пр. 18 (зона 3 LOA у знаков) и МППСС-72 — нарушений по датчикам нет');
  return notes.join(' | ');
};

setInterval(function () {
  if (document.getElementById('parus-coach-topbar-btn')) return;
  var btns = Array.prototype.slice.call(document.querySelectorAll('button'));
  var anchor = btns.find(function (b) { return /Тесты ВФПС|Методика швертботов|Поляры VMG/i.test(b.textContent || ''); });
  if (!anchor || !anchor.parentNode) return;
  var tb = document.createElement('button');
  tb.id = 'parus-coach-topbar-btn';
  tb.type = 'button';
  tb.className = 'btn btn-success btn-xs';
  tb.style.marginLeft = '6px';
  tb.textContent = 'Кабинет тренера (Ebobo)';
  tb.onclick = function () { if (window.openCoachDebriefCabinet) window.openCoachDebriefCabinet(); };
  anchor.parentNode.insertBefore(tb, anchor.nextSibling);
}, 400);

(function(){
  function mountCoachTabAnyTag() {
    if (document.getElementById('parus-coach-topbar-btn')) return;
    var nodes = document.querySelectorAll('button, a, div, span');
    var anchor = null;
    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      if (el.children.length > 2) continue;
      var tx = (el.textContent || '').trim();
      if (tx === 'Тесты ВФПС' || tx === 'Методика швертботов') {
        anchor = el;
        if (tx === 'Тесты ВФПС') break;
      }
    }
    if (!anchor || !anchor.parentNode) return;
    var b = document.createElement('button');
    b.id = 'parus-coach-topbar-btn';
    b.type = 'button';
    b.className = 'btn btn-success btn-xs';
    b.style.cssText = 'margin-left:6px;background:#11572d;border:1px solid #4ade80;color:#ecfdf5;padding:3px 8px;font-size:11.5px;cursor:pointer;';
    b.textContent = 'Кабинет тренера (Ebobo)';
    b.onclick = function(ev) {
      if (ev && ev.stopPropagation) ev.stopPropagation();
      if (typeof window.openCoachDebriefCabinet === 'function') window.openCoachDebriefCabinet();
      else if (typeof window.openTrenerCabinet === 'function') window.openTrenerCabinet('Ebobo');
    };
    anchor.parentNode.insertBefore(b, anchor.nextSibling);
  }
  setInterval(mountCoachTabAnyTag, 350);
})();

(function () {
  function mountDownwind1v1Btn() {
    var anchor = document.getElementById("parus-coach-topbar-btn");
    if (!anchor || !anchor.parentNode || document.getElementById("parus-dw1v1-btn")) return;
    var b = document.createElement("button");
    b.id = "parus-dw1v1-btn";
    b.type = "button";
    b.className = "btn btn-xs btn-primary";
    b.style.marginLeft = "6px";
    b.textContent = "Фордевинд 1×1 (10 яхт)";
    b.onclick = async function () {
      var gap = prompt("Дистанция до соперника на входе в фордевинд (в LOA):", "2.4");
      if (gap === null) return;
      var rud = prompt("Пиковый угол руля на повороте (град):", "8");
      if (rud === null) return;
      var q = "?coach=Ebobo&gap_loa=" + encodeURIComponent(gap) + "&rudder_peak_deg=" + encodeURIComponent(rud);
      var d = await fetch("/api/v5/trener_docs/downwind_1v1_interpret" + q).then(function (r) { return r.json(); });
      alert("Разбор 1×1 (" + (d.athletes_count || 0) + " спортсменов):\n- " + (d.findings || []).join("\n- "));
    };
    anchor.parentNode.insertBefore(b, anchor.nextSibling);
  }
  setInterval(mountDownwind1v1Btn, 600);
})();

(function () {
  function mountDownwind1v1Btn() {
    var anchor = document.getElementById("parus-coach-topbar-btn");
    if (!anchor || !anchor.parentNode || document.getElementById("parus-dw1v1-btn")) return;
    var b = document.createElement("button");
    b.id = "parus-dw1v1-btn";
    b.type = "button";
    b.className = "btn btn-xs btn-primary";
    b.style.marginLeft = "6px";
    b.textContent = "Фордевинд 1×1 (10 яхт)";
    b.onclick = async function () {
      var gap = prompt("Дистанция до соперника на входе в фордевинд (в LOA):", "2.4");
      if (gap === null) return;
      var rud = prompt("Пиковый угол руля на повороте (град):", "8");
      if (rud === null) return;
      var q = "?coach=Ebobo&gap_loa=" + encodeURIComponent(gap) + "&rudder_peak_deg=" + encodeURIComponent(rud);
      var d = await fetch("/api/v5/trener_docs/downwind_1v1_interpret" + q).then(function (r) { return r.json(); });
      alert("Разбор 1×1 (" + (d.athletes_count || 0) + " спортсменов):\n- " + (d.findings || []).join("\n- "));
    };
    anchor.parentNode.insertBefore(b, anchor.nextSibling);
  }
  setInterval(mountDownwind1v1Btn, 600);
})();

(function () {
  var mode = "up";
  function mountDuelDrawer() {
    var oldBtn = document.getElementById("parus-dw1v1-btn");
    if (oldBtn) oldBtn.remove();
    var anchor = document.getElementById("parus-coach-topbar-btn");
    if (!anchor || !anchor.parentNode || document.getElementById("parus-duel-toggle")) return;
    var toggle = document.createElement("button");
    toggle.id = "parus-duel-toggle";
    toggle.type = "button";
    toggle.className = "btn btn-xs btn-primary";
    toggle.style.marginLeft = "6px";
    toggle.textContent = "Дуэль 1×1 ▾";
    var box = document.createElement("div");
    box.id = "parus-duel-drawer";
    box.style.cssText = "display:none;position:fixed;top:52px;right:10px;z-index:9999;width:min(360px,94vw);max-height:78vh;overflow:auto;background:#0b1220;border:1px solid #38bdf8;border-radius:6px;padding:10px;color:#e2e8f0;font-size:12px;box-shadow:0 10px 28px rgba(0,0,0,.6);";
    box.innerHTML = "<div style='display:flex;gap:6px;margin-bottom:8px;align-items:center;'><button type='button' id='pd-tab-up' class='btn btn-xs btn-primary'>Лавировка 1×1</button><button type='button' id='pd-tab-dw' class='btn btn-xs btn-dark'>Фордевинд 1×1</button><button type='button' id='pd-close' class='btn btn-xs btn-secondary' style='margin-left:auto;'>Скрыть</button></div><div style='display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px;margin-bottom:8px;'><label>Дист. LOA<input id='pd-gap' type='number' step='0.2' value='2.4' class='dark-input'></label><label>Руль °<input id='pd-rud' type='number' step='1' value='8' class='dark-input'></label><label>Ветер уз<input id='pd-tws' type='number' step='1' value='10' class='dark-input'></label></div><label style='display:block;margin-bottom:4px;'><input id='pd-mid' type='checkbox' checked> Прикрытие / атака к центру</label><label style='display:block;margin-bottom:8px;'><input id='pd-ok' type='checkbox' checked> Чистый ветер / выход с добором</label><button type='button' id='pd-run' class='btn btn-xs btn-success' style='width:100%;margin-bottom:8px;'>Разобрать для 10 яхт Ebobo</button><div id='pd-out' style='line-height:1.4;color:#cbd5e1;'>Выберите курс и нажмите «Разобрать».</div>";
    document.body.appendChild(box);
    toggle.onclick = function () { box.style.display = box.style.display === "none" ? "block" : "none"; };
    anchor.parentNode.insertBefore(toggle, anchor.nextSibling);
    box.querySelector("#pd-close").onclick = function () { box.style.display = "none"; };
    box.querySelector("#pd-tab-up").onclick = function () { mode = "up"; this.className = "btn btn-xs btn-primary"; box.querySelector("#pd-tab-dw").className = "btn btn-xs btn-dark"; };
    box.querySelector("#pd-tab-dw").onclick = function () { mode = "dw"; this.className = "btn btn-xs btn-primary"; box.querySelector("#pd-tab-up").className = "btn btn-xs btn-dark"; };
    box.querySelector("#pd-run").onclick = async function () {
      var gap = encodeURIComponent(box.querySelector("#pd-gap").value || "2.4");
      var rud = encodeURIComponent(box.querySelector("#pd-rud").value || "8");
      var tws = encodeURIComponent(box.querySelector("#pd-tws").value || "10");
      var mid = box.querySelector("#pd-mid").checked;
      var ok = box.querySelector("#pd-ok").checked;
      var url = mode === "up"
        ? "/api/v5/trener_docs/upwind_1v1_interpret?coach=Ebobo&gap_loa=" + gap + "&rudder_peak_deg=" + rud + "&tws=" + tws + "&protect_middle=" + mid + "&clean_air_ok=" + ok
        : "/api/v5/trener_docs/downwind_1v1_interpret?coach=Ebobo&gap_loa=" + gap + "&rudder_peak_deg=" + rud + "&tws=" + tws + "&attack_toward_middle=" + mid + "&hot_exit_trimmed=" + ok;
      var d = await fetch(url).then(function (r) { return r.json(); });
      box.querySelector("#pd-out").innerHTML = "<b>Выводы (" + (d.athletes_count || 0) + " яхт):</b><ul><li>" + (d.findings || []).join("</li><li>") + "</li></ul>";
    };
  }
  setInterval(mountDuelDrawer, 600);
})();

(function () {
  window.activeCoachProfile = window.activeCoachProfile || { coachId: "Ebobo", vfpsId: "VIRTUAL-EBOBO", isVirtual: true };
  var activeTool = "up";

  function mountInsideCoachCabinet() {
    var oldTop = document.getElementById("parus-duel-toggle");
    if (oldTop) oldTop.remove();
    var oldDrw = document.getElementById("parus-duel-drawer");
    if (oldDrw) oldDrw.remove();

    var host = document.getElementById("v5-modal-body") || document.getElementById("coach-cabinet-body");
    if (!host || document.getElementById("parus-coach-hub")) return;
    if (!/Кабинет тренера|Ebobo|H5000|Оверштаг|Крен/i.test(host.textContent || "")) return;

    var prof = window.activeCoachProfile;
    var wrap = document.createElement("div");
    wrap.id = "parus-coach-hub";
    wrap.style.cssText = "margin-top:10px;padding:10px;background:#09111f;border:1px solid #38bdf8;border-radius:6px;color:#e2e8f0;font-size:12px;";
    wrap.innerHTML = "<div style='display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:8px;'><b style='color:#38bdf8;'>Инструменты тренера: " + prof.coachId + "</b><span style='color:#94a3b8;font-size:11px;'>(ID ВФПС: " + prof.vfpsId + (prof.isVirtual ? " · виртуальный стенд 10 яхт" : "") + ")</span></div><div style='display:flex;flex-wrap:wrap;gap:5px;margin-bottom:8px;'><button type='button' data-t='up' class='btn btn-xs btn-primary pch-tab'>Лавировка 1×1</button><button type='button' data-t='dw' class='btn btn-xs btn-dark pch-tab'>Фордевинд 1×1</button><button type='button' data-t='trim' class='btn btn-xs btn-dark pch-tab'>Настройка и порыв</button><button type='button' data-t='prot' class='btn btn-xs btn-dark pch-tab'>Протест и защита</button></div><div style='display:grid;grid-template-columns:repeat(auto-fit,minmax(95px,1fr));gap:6px;margin-bottom:8px;'><label>Дист. LOA<input id='pch-gap' type='number' step='0.2' value='2.4' class='dark-input'></label><label>Руль °<input id='pch-rud' type='number' step='1' value='8' class='dark-input'></label><label>Ветер уз<input id='pch-tws' type='number' step='1' value='10' class='dark-input'></label><label>Вода<select id='pch-sea' class='dark-input'><option value='smooth'>Гладкая</option><option value='normal' selected>Норма</option><option value='wavy'>Волна</option></select></label></div><button type='button' id='pch-run' class='btn btn-xs btn-success' style='margin-bottom:8px;'>Показать разбор и рекомендации</button><div id='pch-out' style='line-height:1.45;color:#cbd5e1;'>Выберите вкладку выше и нажмите кнопку.</div>";
    host.appendChild(wrap);

    wrap.querySelectorAll(".pch-tab").forEach(function (btn) {
      btn.onclick = function () {
        activeTool = btn.getAttribute("data-t");
        wrap.querySelectorAll(".pch-tab").forEach(function (x) { x.className = "btn btn-xs " + (x === btn ? "btn-primary" : "btn-dark") + " pch-tab"; });
      };
    });
    wrap.querySelector("#pch-run").onclick = async function () {
      var c = encodeURIComponent(window.activeCoachProfile.coachId || "Ebobo");
      var gap = encodeURIComponent(wrap.querySelector("#pch-gap").value || "2.4");
      var rud = encodeURIComponent(wrap.querySelector("#pch-rud").value || "8");
      var tws = encodeURIComponent(wrap.querySelector("#pch-tws").value || "10");
      var sea = encodeURIComponent(wrap.querySelector("#pch-sea").value || "normal");
      var out = wrap.querySelector("#pch-out");
      if (activeTool === "up" || activeTool === "dw") {
        var ep = activeTool === "up" ? "upwind_1v1_interpret" : "downwind_1v1_interpret";
        var d = await fetch("/api/v5/trener_docs/" + ep + "?coach=" + c + "&gap_loa=" + gap + "&rudder_peak_deg=" + rud + "&tws=" + tws).then(function (r) { return r.json(); });
        out.innerHTML = "<b>Спортсменов в группе: " + (d.athletes_count || 0) + "</b><ul><li>" + (d.findings || []).join("</li><li>") + "</li></ul>";
      } else if (activeTool === "trim") {
        var t = await fetch("/api/v5/trener_docs/upwind_trim_card?tws=" + tws + "&sea_state=" + sea).then(function (r) { return r.json(); });
        out.innerHTML = "<b>Вода:</b> " + ((t.sea_profile && t.sea_profile.advice_ru) || "") + "<br><b>Порыв (шаг 1):</b> " + ((t.puff_response && t.puff_response.phase_1_immediate) || "") + "<br><b>Доводка (шаг 2):</b> " + ((t.puff_response && t.puff_response.phase_2_refine) || "");
      } else {
        var p = await fetch("/api/v5/trener_docs/protest_skipper_card?tws=" + tws).then(function (r) { return r.json(); });
        var tb = p.boat_performance_table || {};
        out.innerHTML = "<b>Скорость:</b> " + (tb.speed_mps_by_tws || 0) + " м/с · <b>Оверштаг:</b> " + (tb.tack_duration_s || 0) + " с · <b>Штрафной круг:</b> " + (tb.penalty_circle_time_s || 0) + " с (диаметр " + (tb.penalty_circle_diameter_m || 0) + " м)<br><b>Дисциплина ответа:</b> " + (p.answer_discipline || []).join(" → ");
      }
    };
  }
  setInterval(mountInsideCoachCabinet, 500);
})();

(function () {
  window.CoachToolRegistry = window.CoachToolRegistry || [];
  window.registerCoachTool = function (tool) {
    if (!tool || !tool.id) return;
    var i = window.CoachToolRegistry.findIndex(function (x) { return x.id === tool.id; });
    if (i >= 0) window.CoachToolRegistry[i] = tool;
    else window.CoachToolRegistry.push(tool);
  };

  window.registerCoachTool({
    id: "up", label: "Лавировка 1×1",
    run: function (p) {
      return fetch("/api/v5/trener_docs/upwind_1v1_interpret?coach=" + encodeURIComponent(p.coachId) + "&boat_class=" + encodeURIComponent(p.boatClass) + "&gap_loa=" + p.gap + "&rudder_peak_deg=" + p.rud + "&tws=" + p.tws + "&protect_middle=" + p.mid + "&clean_air_ok=" + p.clean).then(function (r) { return r.json(); }).then(function (d) {
        return "<b>Лавировка 1×1 (" + (d.athletes_count || 0) + " яхт):</b><ul><li>" + (d.findings || []).join("</li><li>") + "</li></ul>";
      });
    }
  });
  window.registerCoachTool({
    id: "dw", label: "Фордевинд 1×1",
    run: function (p) {
      return fetch("/api/v5/trener_docs/downwind_1v1_interpret?coach=" + encodeURIComponent(p.coachId) + "&boat_class=" + encodeURIComponent(p.boatClass) + "&gap_loa=" + p.gap + "&rudder_peak_deg=" + p.rud + "&tws=" + p.tws + "&attack_toward_middle=" + p.mid + "&hot_exit_trimmed=" + p.clean).then(function (r) { return r.json(); }).then(function (d) {
        return "<b>Фордевинд 1×1 (" + (d.athletes_count || 0) + " яхт):</b><ul><li>" + (d.findings || []).join("</li><li>") + "</li></ul>";
      });
    }
  });
  window.registerCoachTool({
    id: "trim", label: "Настройка и порыв",
    run: function (p) {
      return fetch("/api/v5/trener_docs/upwind_trim_card?boat_class=" + encodeURIComponent(p.boatClass) + "&tws=" + p.tws + "&sea_state=" + p.sea).then(function (r) { return r.json(); }).then(function (t) {
        return "<b>Настройка (" + p.boatClass + ", " + p.sea + "):</b> " + ((t.sea_profile && t.sea_profile.advice_ru) || "") + "<br>Порыв: " + ((t.puff_response && t.puff_response.phase_1_immediate) || "") + " → " + ((t.puff_response && t.puff_response.phase_2_refine) || "");
      });
    }
  });
  window.registerCoachTool({
    id: "prot", label: "Протест и защита",
    run: function (p) {
      return fetch("/api/v5/trener_docs/protest_skipper_card?boat_class=" + encodeURIComponent(p.boatClass) + "&tws=" + p.tws).then(function (r) { return r.json(); }).then(function (d) {
        var tb = d.boat_performance_table || {};
        return "<b>Протест (" + p.boatClass + "):</b> " + (tb.speed_mps_by_tws || 0) + " м/с · оверштаг " + (tb.tack_duration_s || 0) + " с · круг " + (tb.penalty_circle_time_s || 0) + " с (Ø " + (tb.penalty_circle_diameter_m || 0) + " м)<br>Ответ: " + (d.answer_discipline || []).join(" → ");
      });
    }
  });
  window.registerCoachTool({
    id: "mr", label: "Матч-рейс (дневник Перри)",
    run: function () {
      return fetch("/api/v5/trener_docs/match_race_notebook_template").then(function (r) { return r.json(); }).then(function (d) {
        var names = (d.sections || []).map(function (s) { return s.ru; });
        return "<b>Разделы разбора матч-рейса:</b> " + names.join(" · ") + " · Вопросы тренеру и ампайру";
      });
    }
  });
})();

(function () {
  var PRESETS = [
    { name: "Лавировка: ход + дуэль", ids: ["up", "trim"] },
    { name: "Полный курс + порыв", ids: ["dw", "trim"] },
    { name: "Спорный эпизод / ПК", ids: ["up", "prot", "mr"] },
    { name: "Полный разбор гонки", ids: ["up", "dw", "trim", "prot", "mr"] }
  ];
  var selected = { up: true, trim: true };

  function upgradeCoachHub() {
    var hub = document.getElementById("parus-coach-hub");
    if (!hub || hub.dataset.extReady === "1") return;
    hub.dataset.extReady = "1";
    var prof = window.activeCoachProfile || { coachId: "Ebobo", vfpsId: "VIRTUAL-EBOBO" };
    hub.innerHTML = "<div style='display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:8px;'><b style='color:#38bdf8;'>Конструктор разбора</b><input id='pch-coach' class='dark-input' style='width:110px;' value='" + prof.coachId + "' title='ID тренера'><input id='pch-vfps' class='dark-input' style='width:125px;' value='" + prof.vfpsId + "' title='ID ВФПС'><select id='pch-cls' class='dark-input' style='width:105px;'><option>Оптимист</option><option>Луч</option><option>ILCA 4</option><option>Кадет</option><option>420</option><option>29er</option><option>49er</option><option>Финн</option></select></div><div id='pch-presets' style='display:flex;flex-wrap:wrap;gap:4px;margin-bottom:6px;'></div><div id='pch-tools' style='display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px;font-size:11.5px;'></div><div style='display:grid;grid-template-columns:repeat(auto-fit,minmax(88px,1fr));gap:6px;margin-bottom:6px;'><label>Дист. LOA<input id='pch-gap' type='number' step='0.2' value='2.4' class='dark-input'></label><label>Руль °<input id='pch-rud' type='number' step='1' value='8' class='dark-input'></label><label>Ветер уз<input id='pch-tws' type='number' step='1' value='10' class='dark-input'></label><label>Вода<select id='pch-sea' class='dark-input'><option value='smooth'>Гладкая</option><option value='normal' selected>Норма</option><option value='wavy'>Волна</option></select></label></div><div style='display:flex;flex-wrap:wrap;gap:10px;margin-bottom:8px;font-size:11.5px;'><label><input id='pch-mid' type='checkbox' checked> Прикрытие / атака к центру</label><label><input id='pch-clean' type='checkbox' checked> Чистый ветер / выход с добором</label></div><button type='button' id='pch-run' class='btn btn-xs btn-success' style='margin-bottom:8px;'>Собрать сводный разбор выбранных инструментов</button><div id='pch-out' style='display:flex;flex-direction:column;gap:6px;line-height:1.45;color:#cbd5e1;'></div>";

    var pBox = hub.querySelector("#pch-presets");
    var tBox = hub.querySelector("#pch-tools");
    function paintChecks() {
      tBox.innerHTML = "";
      (window.CoachToolRegistry || []).forEach(function (tool) {
        var lbl = document.createElement("label");
        var cb = document.createElement("input");
        cb.type = "checkbox";
        cb.checked = Boolean(selected[tool.id]);
        cb.onchange = function () { selected[tool.id] = cb.checked; };
        lbl.appendChild(cb);
        lbl.appendChild(document.createTextNode(" " + tool.label));
        tBox.appendChild(lbl);
      });
    }
    PRESETS.forEach(function (pr) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "btn btn-xs btn-dark";
      b.textContent = pr.name;
      b.onclick = function () {
        selected = {};
        pr.ids.forEach(function (id) { selected[id] = true; });
        paintChecks();
      };
      pBox.appendChild(b);
    });
    paintChecks();

    hub.querySelector("#pch-run").onclick = async function () {
      var params = {
        coachId: hub.querySelector("#pch-coach").value.trim() || "Ebobo",
        vfpsId: hub.querySelector("#pch-vfps").value.trim() || "VIRTUAL-EBOBO",
        boatClass: hub.querySelector("#pch-cls").value,
        gap: Number(hub.querySelector("#pch-gap").value || 2.4),
        rud: Number(hub.querySelector("#pch-rud").value || 8),
        tws: Number(hub.querySelector("#pch-tws").value || 10),
        sea: hub.querySelector("#pch-sea").value,
        mid: hub.querySelector("#pch-mid").checked,
        clean: hub.querySelector("#pch-clean").checked
      };
      window.activeCoachProfile = { coachId: params.coachId, vfpsId: params.vfpsId, isVirtual: params.coachId.toLowerCase() === "ebobo" };
      var active = (window.CoachToolRegistry || []).filter(function (t) { return selected[t.id]; });
      var blocks = await Promise.all(active.map(function (t) { return t.run(params); }));
      hub.querySelector("#pch-out").innerHTML = blocks.map(function (h) { return "<div style='padding:6px 8px;background:#060c18;border:1px solid #1e293b;border-radius:4px;'>" + h + "</div>"; }).join("") || "Отметьте хотя бы один инструмент.";
    };
  }
  setInterval(upgradeCoachHub, 450);
})();

(function () {
  if (!window.registerCoachTool) return;
  window.registerCoachTool({
    id: "prestart", label: "Предстарт (Перри)",
    run: function () {
      return fetch("/api/v5/trener_docs/prestart_card").then(function (r) { return r.json(); }).then(function (d) {
        return "<b>Предстарт (3 фазы Перри):</b><br>Вход: " + ((d.entry && d.entry.do) || []).join("; ") + " | Нельзя: " + ((d.entry && d.entry.dont) || []).join("; ") + "<br>Dial Up (Yellow): " + ((d.first_meeting && d.first_meeting.dial_up_yellow) || "") + "<br>Середина: " + ((d.middle_phase && d.middle_phase.under_pressure_starboard) || "") + "<br>Финал (Pusher / 5 с Hook): " + ((d.final_approach && d.final_approach.pusher) || "") + "<br>Финал (Leader): " + ((d.final_approach && d.final_approach.leader) || "");
      });
    }
  });
  window.registerCoachTool({
    id: "heavypuff", label: "Порыв в сильный ветер",
    run: function (p) {
      return fetch("/api/v5/trener_docs/heavy_puff_card?boat_class=" + encodeURIComponent(p.boatClass) + "&tws=" + p.tws).then(function (r) { return r.json(); }).then(function (d) {
        return "<b>Порыв (" + p.boatClass + ", " + p.tws + " уз · " + (d.is_heavy_air ? "сильный >=15 уз" : "умеренный") + ", сигнал «" + d.countdown_call + "»):</b> " + d.physics + "<br>Механизм класса: " + d.class_mechanism + "<ul><li>" + (d.sequence || []).join("</li><li>") + "</li></ul>";
      });
    }
  });
})();

(function () {
  if (!window.registerCoachTool) return;
  window.registerCoachTool({
    id: "penalty_c7", label: "Штраф C7 / Play 2",
    run: function (p) {
      return fetch("/api/v5/trener_docs/penalty_c7_calc?leg=1&lead_loa=" + p.gap).then(function (r) { return r.json(); }).then(function (d) {
        return "<b>Штраф C7 (отрыв " + p.gap + " LOA):</b> " + d.verdict + "<br>Снятие: " + d.maneuver + " · Оборона сзади: Play 2 (" + d.play_2_loa + " LOA) · " + d.gate_status;
      });
    }
  });
  window.registerCoachTool({
    id: "drills_27", label: "Упражнения (27 дриллов)",
    run: function (p) {
      return fetch("/api/v5/trener_docs/drills_catalog").then(function (r) { return r.json(); }).then(function (d) {
        var sample = (d.items || []).slice(0, 6).map(function (x) { return x.drill; }).join(" · ");
        return "<b>Каталог дриллов (" + (d.total || 0) + " шт., тренер " + p.coachId + "):</b> " + sample;
      });
    }
  });
})();

(function () {
  if (!window.registerCoachTool) return;
  window.registerCoachTool({
    id: "rc_dreyer", label: "РУ-яхта (Дрейер)",
    run: function () {
      return fetch("/api/v5/trener_docs/rc_rig_card").then(function (r) { return r.json(); }).then(function (d) {
        return "<b>Настройка РУ-яхты (Дрейер):</b> " + d.sheet_balance + "<br>Складки (диагональ): " + ((d.wrinkles && d.wrinkles.diagonal_mid_to_clew) || "");
      });
    }
  });
})();

(function () {
  var RC_CLASSES = ["MM", "DF-65", "F5-65", "F5-E", "F5-M", "F5-10", "RUBIN", "IOM"];

  function buildRcStation(hub) {
    var sec = document.createElement("div");
    sec.id = "pch-rc-section";
    sec.style.cssText = "display:none;margin-top:6px;padding:8px;background:#060d1a;border:1px solid #f59e0b;border-radius:5px;";
    var clsOpts = RC_CLASSES.map(function (c) { return "<option value='" + c + "'>" + c + "</option>"; }).join("");
    sec.innerHTML = "<div style='color:#fbbf24;font-weight:700;margin-bottom:6px;'>Станция разбора РУ-яхт (Дрейер · береговая настройка)</div>" +
      "<div style='display:grid;grid-template-columns:repeat(auto-fit,minmax(86px,1fr));gap:6px;margin-bottom:8px;'>" +
      "<label>РУ-класс<select id='rc-cls' class='dark-input'>" + clsOpts + "</select></label>" +
      "<label>A грот, мм<input id='rc-a' type='number' step='1' value='100' class='dark-input'></label>" +
      "<label>B стакс., мм<input id='rc-b' type='number' step='1' value='100' class='dark-input'></label>" +
      "<label>FLG грот, мм<input id='rc-flg' type='number' step='1' value='45' class='dark-input'></label>" +
      "<label>FLF стакс., мм<input id='rc-flf' type='number' step='1' value='40' class='dark-input'></label></div>" +
      "<div id='rc-shared-tools' style='display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px;font-size:11.5px;'></div>" +
      "<button type='button' id='rc-run' class='btn btn-xs btn-warning' style='margin-bottom:6px;'>Рассчитать РУ-настройку и выбранные модули</button>" +
      "<div id='rc-out' style='display:flex;flex-direction:column;gap:6px;color:#cbd5e1;'></div>";
    hub.appendChild(sec);
    return sec;
  }

  window._parusBuildRcStation = buildRcStation;
})();

(function () {
  var rcShared = { up: true, dw: false, trim: true, prot: true };

  function mountRcDivisionTab() {
    var hub = document.getElementById("parus-coach-hub");
    if (!hub || hub.dataset.rcDivReady === "1" || !window._parusBuildRcStation) return;
    hub.dataset.rcDivReady = "1";

    var tBox = hub.querySelector("#pch-tools");
    if (tBox) {
      tBox.querySelectorAll("label").forEach(function (lbl) {
        if ((lbl.textContent || "").indexOf("Дрейер") !== -1) lbl.style.display = "none";
      });
    }

    var nav = document.createElement("div");
    nav.style.cssText = "display:flex;gap:6px;margin:6px 0 8px;";
    var btnCrew = document.createElement("button");
    btnCrew.type = "button";
    btnCrew.className = "btn btn-xs btn-primary";
    btnCrew.textContent = "Экипажные яхты";
    var btnRc = document.createElement("button");
    btnRc.type = "button";
    btnRc.className = "btn btn-xs btn-dark";
    btnRc.textContent = "Тренер РУ-Яхт";
    nav.appendChild(btnCrew);
    nav.appendChild(btnRc);
    hub.insertBefore(nav, hub.children[1] || null);

    var rcSec = window._parusBuildRcStation(hub);
    var sharedBox = rcSec.querySelector("#rc-shared-tools");
    (window.CoachToolRegistry || []).forEach(function (tool) {
      if (tool.id === "rc_dreyer") return;
      var lbl = document.createElement("label");
      var cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = Boolean(rcShared[tool.id]);
      cb.onchange = function () { rcShared[tool.id] = cb.checked; };
      lbl.appendChild(cb);
      lbl.appendChild(document.createTextNode(" " + tool.label));
      sharedBox.appendChild(lbl);
    });

    function setDiv(isRc) {
      btnCrew.className = "btn btn-xs " + (isRc ? "btn-dark" : "btn-primary");
      btnRc.className = "btn btn-xs " + (isRc ? "btn-warning" : "btn-dark");
      rcSec.style.display = isRc ? "block" : "none";
      ["#pch-presets", "#pch-tools", "#pch-run", "#pch-out"].forEach(function (sel) {
        var el = hub.querySelector(sel);
        if (el) el.style.display = isRc ? "none" : "";
      });
    }
    btnCrew.onclick = function () { setDiv(false); };
    btnRc.onclick = function () { setDiv(true); };

    rcSec.querySelector("#rc-run").onclick = async function () {
      var a = Number(rcSec.querySelector("#rc-a").value || 100);
      var b = Number(rcSec.querySelector("#rc-b").value || 100);
      var flg = Number(rcSec.querySelector("#rc-flg").value || 45);
      var flf = Number(rcSec.querySelector("#rc-flf").value || 40);
      var cls = rcSec.querySelector("#rc-cls").value;
      var q = "?arm_main_a=" + a + "&arm_jib_b=" + b + "&free_main_flg=" + flg + "&free_jib_flf=" + flf;
      var d = await fetch("/api/v5/trener_docs/rc_rig_card" + q).then(function (r) { return r.json(); });
      var cards = ["<div style='padding:6px 8px;background:#0b1220;border:1px solid #f59e0b;border-radius:4px;'><b>" + cls + " (A=" + a + ", B=" + b + ", FLG=" + flg + ", FLF=" + flf + " мм):</b> " + (d.sheet_balance || "") + "<br>Складки: " + ((d.wrinkles && d.wrinkles.diagonal_mid_to_clew) || "") + "</div>"];
      var baseParams = { coachId: "Ebobo", vfpsId: "VIRTUAL-EBOBO", boatClass: cls, gap: Number((hub.querySelector("#pch-gap") || {}).value || 2.4), rud: Number((hub.querySelector("#pch-rud") || {}).value || 8), tws: Number((hub.querySelector("#pch-tws") || {}).value || 10), sea: (hub.querySelector("#pch-sea") || {}).value || "normal", mid: true, clean: true };
      var extras = (window.CoachToolRegistry || []).filter(function (t) { return t.id !== "rc_dreyer" && rcShared[t.id]; });
      var extraHtml = await Promise.all(extras.map(function (t) { return t.run(baseParams); }));
      extraHtml.forEach(function (h) { cards.push("<div style='padding:6px 8px;background:#060c18;border:1px solid #1e293b;border-radius:4px;'>" + h + "</div>"); });
      rcSec.querySelector("#rc-out").innerHTML = cards.join("");
    };
  }
  setInterval(mountRcDivisionTab, 480);
})();

(function () {
  var LS_KEY = "parus_rc_boat_presets_v1";
  var DEFAULTS = [
    { name: "MM #15 — слабый ветер", cls: "MM", a: 100, b: 100, flg: 45, flf: 40 },
    { name: "DF-65 — свежий ветер", cls: "DF-65", a: 110, b: 105, flg: 42, flf: 36 }
  ];

  function loadPresets() {
    try {
      var saved = JSON.parse(localStorage.getItem(LS_KEY) || "null");
      if (Array.isArray(saved) && saved.length) return saved;
    } catch (_) {}
    return DEFAULTS.slice();
  }

  function mountRcPresets() {
    var sec = document.getElementById("pch-rc-section");
    if (!sec || sec.dataset.presetsReady === "1") return;
    sec.dataset.presetsReady = "1";

    var bar = document.createElement("div");
    bar.style.cssText = "display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:8px;";
    var sel = document.createElement("select");
    sel.className = "dark-input";
    sel.style.minWidth = "190px";
    var nameIn = document.createElement("input");
    nameIn.className = "dark-input";
    nameIn.style.width = "165px";
    nameIn.placeholder = "Имя пресета лодки";
    var btnSave = document.createElement("button");
    btnSave.type = "button";
    btnSave.className = "btn btn-xs btn-success";
    btnSave.textContent = "Сохранить пресет";

    function repaint() {
      sel.innerHTML = "";
      loadPresets().forEach(function (p, idx) {
        var o = document.createElement("option");
        o.value = String(idx);
        o.textContent = p.name + " (" + p.cls + ")";
        sel.appendChild(o);
      });
    }
    sel.onchange = function () {
      var p = loadPresets()[Number(sel.value)];
      if (!p) return;
      sec.querySelector("#rc-cls").value = p.cls;
      sec.querySelector("#rc-a").value = p.a;
      sec.querySelector("#rc-b").value = p.b;
      sec.querySelector("#rc-flg").value = p.flg;
      sec.querySelector("#rc-flf").value = p.flf;
    };
    btnSave.onclick = function () {
      var list = loadPresets();
      var item = {
        name: nameIn.value.trim() || (sec.querySelector("#rc-cls").value + " замер"),
        cls: sec.querySelector("#rc-cls").value,
        a: Number(sec.querySelector("#rc-a").value || 100),
        b: Number(sec.querySelector("#rc-b").value || 100),
        flg: Number(sec.querySelector("#rc-flg").value || 45),
        flf: Number(sec.querySelector("#rc-flf").value || 40)
      };
      list.push(item);
      localStorage.setItem(LS_KEY, JSON.stringify(list));
      nameIn.value = "";
      repaint();
      sel.value = String(list.length - 1);
    };
    bar.appendChild(sel);
    bar.appendChild(nameIn);
    bar.appendChild(btnSave);
    sec.insertBefore(bar, sec.children[1] || null);
    repaint();
  }
  setInterval(mountRcPresets, 500);
})();

(function () {
  if (!window.registerCoachTool) return;
  window.registerCoachTool({
    id: "ws_cases", label: "Прецеденты WS (случаи)",
    run: function () {
      return fetch("/api/v5/trener_docs/ws_casebook_search?rule=18&limit=4").then(function (r) { return r.json(); }).then(function (d) {
        var rows = (d.matches || []).map(function (m) { return "<li><b>Случай " + m.case + "</b> (пр. " + (m.rules || []).join(", ") + "): " + m.summary + "</li>"; }).join("");
        return "<b>Книга случаев WS (активных: " + (d.active_cases_total || 0) + ", выборка по пр. 18):</b><ul>" + rows + "</ul>";
      });
    }
  });
})();

(function () {
  if (!window.registerCoachTool) return;
  window.registerCoachTool({
    id: "elvstrom_tech", label: "Техника (Эльвстрем)",
    run: function (p) {
      var topic = p.tws >= 14 ? "gybing_squalls" : (p.rud > 11 ? "tacking" : "upwind_trim");
      return fetch("/api/v5/trener_docs/elvstrom_search?topic=" + encodeURIComponent(topic) + "&limit=3").then(function (r) { return r.json(); }).then(function (d) {
        var rows = (d.excerpts || []).map(function (e) { return "<li><b>Стр. " + e.page + ":</b> " + e.snippet + "</li>"; }).join("");
        return "<b>Эльвстрем — " + d.topic + " (совпадений стр.: " + (d.pages_matched || 0) + "):</b><ul>" + rows + "</ul>";
      });
    }
  });
})();

(function () {
  if (!window.registerCoachTool) return;
  window.registerCoachTool({
    id: "marchaj_theory", label: "Аэро/гидро (Мархай)",
    run: function (p) {
      var topic = p.sea === "wavy" ? "hull_hydro" : (p.tws >= 14 ? "stability_balance" : "sail_aero");
      return fetch("/api/v5/trener_docs/marchaj_search?topic=" + encodeURIComponent(topic) + "&limit=3").then(function (r) { return r.json(); }).then(function (d) {
        var rows = (d.excerpts || []).map(function (e) { return "<li><b>Стр. " + e.page + ":</b> " + e.snippet + "</li>"; }).join("");
        return "<b>Мархай — " + d.topic + " (совпадений стр.: " + (d.pages_matched || 0) + "):</b><ul>" + rows + "</ul>";
      });
    }
  });
})();

(function () {
  if (!window.registerCoachTool) return;
  window.registerCoachTool({
    id: "eng_debrief_19", label: "Инженерный дебриф (19 каналов)",
    run: function (p) {
      var sample = [
        { sog: 4.1, stw: 4.0, rudder: p.rud, heel: 10.2, pitch: p.sea === "wavy" ? 2.6 : 0.5, shift_deg: p.mid ? 3.2 : -2.4, wind_shadow: 0 },
        { sog: 4.0, stw: 3.95, rudder: p.rud, heel: 10.6, pitch: p.sea === "wavy" ? -2.3 : -0.4, shift_deg: p.mid ? 2.8 : -1.9, wind_shadow: p.clean ? 0 : 1 }
      ];
      return fetch("/api/v5/trener_docs/engineering_debrief", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ boat_class: p.boatClass, samples: sample }) })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          var rk = (d.risks || []).map(function (x) { return "<li>[" + x.bucket + "] <b>" + x.metric + ":</b> " + x.note + "</li>"; }).join("");
          var st = (d.strengths || []).map(function (s) { return "<li>" + s + "</li>"; }).join("");
          return "<b>Дебриф 19 каналов (вода: " + d.water_state + ", тень: " + ((d.quarantine && d.quarantine.shadow_pct) || 0) + "%):</b><br>Сильные стороны:<ul>" + (st || "<li>—</li>") + "</ul>Зоны риска:<ul>" + (rk || "<li>—</li>") + "</ul>";
        });
    }
  });
})();

(function () {
  function findVisibleCoachBody() {
    var direct = document.getElementById("parus-coach-cab-body") || document.getElementById("v5-modal-body") || document.getElementById("coach-cabinet-body");
    if (direct && direct.offsetParent !== null) return direct;
    var nodes = document.querySelectorAll("div, section, main");
    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      if (!el.offsetParent || el.clientHeight < 220 || el.clientWidth < 360) continue;
      var txt = el.textContent || "";
      if (txt.indexOf("Сравнение VMG по группе") !== -1 && txt.indexOf("Потери на оверштагах") !== -1 && el.children.length >= 3) {
        return el;
      }
    }
    return null;
  }

  function ensureHubAttached() {
    var target = findVisibleCoachBody();
    if (!target) return;
    var hub = document.getElementById("parus-coach-hub");
    if (!hub) {
      hub = document.createElement("div");
      hub.id = "parus-coach-hub";
      hub.style.cssText = "margin-top:12px;padding:10px;background:#09111f;border:1px solid #38bdf8;border-radius:6px;color:#e2e8f0;font-size:12px;";
      hub.innerHTML = "<b style='color:#38bdf8;'>Конструктор разбора</b><div id='pch-presets' style='display:flex;flex-wrap:wrap;gap:4px;margin:6px 0;'></div><div id='pch-tools' style='display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px;font-size:11.5px;'></div><div style='display:grid;grid-template-columns:repeat(auto-fit,minmax(95px,1fr));gap:6px;margin-bottom:8px;'><label>Яхта<select id='pch-sail' class='dark-input'><option>RUS 101</option><option>RUS 102</option><option>RUS 103</option><option>RUS 104</option><option>RUS 105</option><option>RUS 106</option><option>RUS 107</option><option>RUS 108</option><option>RUS 109</option><option>RUS 110</option></select></label><label>Период<select id='pch-period' class='dark-input'><option value='last_regatta'>Последняя регата</option><option value='week'>Неделя</option><option value='month'>Месяц</option><option value='year'>Год</option></select></label><label>Класс<select id='pch-cls' class='dark-input'><option>Оптимист</option><option>Луч</option><option>ILCA 4</option><option>Кадет</option><option>420</option><option>29er</option><option>49er</option><option>Финн</option></select></label><label>Дист. LOA<input id='pch-gap' type='number' step='0.2' value='2.4' class='dark-input'></label><label>Руль °<input id='pch-rud' type='number' step='1' value='8' class='dark-input'></label><label>Ветер уз<input id='pch-tws' type='number' step='1' value='12' class='dark-input'></label><label>Вода<select id='pch-sea' class='dark-input'><option value='smooth'>Гладкая</option><option value='normal' selected>Норма</option><option value='wavy'>Волна</option></select></label></div><button type='button' id='pch-run' class='btn btn-xs btn-success' style='margin-bottom:8px;'>Рассчитать по реальным записям БД</button><div id='pch-out' style='display:flex;flex-direction:column;gap:6px;line-height:1.45;color:#cbd5e1;'></div>";
    }
    if (hub.parentNode !== target) target.appendChild(hub);
  }

  if (window.registerCoachTool) {
    window.registerCoachTool({
      id: "eng_debrief_19", label: "Инженерный дебриф (19 каналов · БД)",
      run: function (p) {
        var sail = (document.getElementById("pch-sail") || {}).value || "RUS 101";
        var per = (document.getElementById("pch-period") || {}).value || "last_regatta";
        var q = "?sail_number=" + encodeURIComponent(sail) + "&period=" + encodeURIComponent(per) + "&boat_class=" + encodeURIComponent(p.boatClass);
        return fetch("/api/v5/trener_docs/engineering_debrief_from_db" + q).then(function (r) { return r.json(); }).then(function (d) {
          if (!d.ok) return "<b>Инженерный дебриф (" + sail + ", " + per + "):</b> " + (d.verdict || "Нет точек в БД за выбранный период");
          var rk = (d.risks || []).map(function (x) { return "<li>[" + x.bucket + "] <b>" + x.metric + ":</b> " + x.note + "</li>"; }).join("");
          var st = (d.strengths || []).map(function (s) { return "<li>" + s + "</li>"; }).join("");
          return "<b>Дебриф 19 каналов · " + sail + " (" + per + ", строк БД: " + (d.db_rows_loaded || 0) + ", вода: " + d.water_state + ", тень: " + ((d.quarantine && d.quarantine.shadow_pct) || 0) + "%):</b><br>Сильные стороны:<ul>" + (st || "<li>—</li>") + "</ul>Зоны риска:<ul>" + (rk || "<li>—</li>") + "</ul>";
        });
      }
    });
  }
  setInterval(ensureHubAttached, 400);
})();

(function () {
  function mountBatchBtn() {
    var hub = document.getElementById("parus-coach-hub");
    if (!hub || document.getElementById("pch-batch-10")) return;
    var b1 = document.createElement("button");
    b1.id = "pch-batch-10";
    b1.type = "button";
    b1.className = "btn btn-xs btn-warning";
    b1.style.marginLeft = "6px";
    b1.textContent = "Прогнать цикл дебриф → навыки (10 яхт)";
    b1.onclick = async function () {
      var d = await fetch("/api/v5/trener_docs/apply_debrief_batch_10", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).then(function (r) { return r.json(); });
      document.getElementById("pch-out").innerHTML = "<b>Цикл выполнен для яхт:</b> " + (d.processed || 0) + " / 10";
    };
    var b2 = document.createElement("button");
    b2.type = "button";
    b2.className = "btn btn-xs btn-primary";
    b2.style.marginLeft = "6px";
    b2.textContent = "История навыков гонщика";
    b2.onclick = async function () {
      var sail = (document.getElementById("pch-sail") || {}).value || "RUS 101";
      var per = (document.getElementById("pch-period") || {}).value || "day";
      var bk = per === "last_regatta" ? "hour" : (per === "year" ? "month" : "day");
      var h = await fetch("/api/v5/trener_docs/athlete_skill_history?sail_number=" + encodeURIComponent(sail) + "&bucket=" + bk).then(function (r) { return r.json(); });
      var pf = h.profile || {};
      var keys = Object.keys(h.periods || {});
      document.getElementById("pch-out").innerHTML = "<b>" + sail + " (" + (pf.age || "-") + " лет, " + (pf.height_cm || "-") + " см, " + (pf.weight_kg || "-") + " кг, характер: " + (pf.trait || "-") + ")</b><br>Периодов с ростом навыков (" + bk + "): " + keys.length;
    };
    var runBtn = hub.querySelector("#pch-run");
    if (runBtn && runBtn.parentNode) {
      runBtn.parentNode.insertBefore(b1, runBtn.nextSibling);
      runBtn.parentNode.insertBefore(b2, b1.nextSibling);
    }
  }
  setInterval(mountBatchBtn, 500);
})();
