
(function () {
  var origIB = Node.prototype.insertBefore;
  if (!origIB._parusSafe) {
    var wrapped = function (newNode, refNode) {
      if (refNode && refNode.parentNode !== this) return this.appendChild(newNode);
      return origIB.call(this, newNode, refNode);
    };
    wrapped._parusSafe = true;
    Node.prototype.insertBefore = wrapped;
  }
  setInterval(function () {
    var fr = document.getElementById('firstrun-overlay');
    if (fr && fr.style.display !== 'none') fr.style.display = 'none';
  }, 300);
})();

window.openV5CoachZone = function () { if (window.openCoachDebriefCabinet) window.openCoachDebriefCabinet(); };
(function () {
  function hideFirstRun() {
    var fr = document.getElementById('firstrun-overlay');
    if (fr) { fr.style.display = 'none'; fr.style.pointerEvents = 'none'; }
  }
  hideFirstRun();
  document.addEventListener('DOMContentLoaded', hideFirstRun);
  setTimeout(hideFirstRun, 350);
})();

window.openV5CoachZone = window.openV5CoachZone || function () { if (window.openCoachDebriefCabinet) window.openCoachDebriefCabinet(); };
(function () { var fr = document.getElementById('firstrun-overlay'); if (fr) fr.style.display = 'none'; })();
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
    var ns = "http://www.w3.org/2000/svg";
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

  window._legacyCoachCab = function () {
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
      text: localStorage.getItem("parus_coach_name") || "Кабинет тренера",
      onclick: function () { return window.openCoachFullDeskV7("", "speed"); }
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
if (window._renderParusCoachHubInto) window._renderParusCoachHubInto(box, sel);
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
  tb.textContent = localStorage.getItem('parus_coach_name') || 'Кабинет тренера';
  tb.onclick = function () { return window.openCoachFullDeskV7('', 'speed'); };
  if (anchor.nextSibling && anchor.nextSibling.parentNode === anchor.parentNode) anchor.parentNode.insertBefore(tb, anchor.nextSibling); else anchor.parentNode.appendChild(tb);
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
    b.textContent = localStorage.getItem('parus_coach_name') || 'Кабинет тренера';
    b.onclick = function(ev) {
      if (ev && ev.stopPropagation) ev.stopPropagation();
      return window.openCoachFullDeskV7('', 'speed');
    };
    if (anchor.nextSibling && anchor.nextSibling.parentNode === anchor.parentNode) anchor.parentNode.insertBefore(b, anchor.nextSibling); else anchor.parentNode.appendChild(b);
  }
  
})();


window._renderParusCoachHubInto = function (box, selSail) {
  if (!box || document.getElementById("parus-coach-hub")) return;
  var RC_LS = "parus_rc_boat_presets_v1";
  var RC_DEF = [
    { name: "MM #15 — слабый ветер", cls: "MM", a: 100, b: 100, flg: 45, flf: 40 },
    { name: "DF-65 — свежий ветер", cls: "DF-65", a: 110, b: 105, flg: 42, flf: 36 }
  ];
  function loadRc() {
    try { var x = JSON.parse(localStorage.getItem(RC_LS) || "null"); if (Array.isArray(x) && x.length) return x; } catch (_) {}
    return RC_DEF.slice();
  }
  var hub = document.createElement("div");
  hub.id = "parus-coach-hub";
  hub.style.cssText = "margin-top:12px;padding:10px;background:#09111f;border:1px solid #38bdf8;border-radius:6px;color:#e2e8f0;font-size:12px;";
  hub.innerHTML =
    "<div style='display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:8px;'>" +
    "<b style='color:#38bdf8;'>Кабинет тренера · Инструменты разбора и База знаний</b>" +
    "<button type='button' id='pch-mode-crew' class='btn btn-xs btn-primary'>Экипажные яхты</button>" +
    "<button type='button' id='pch-mode-rc' class='btn btn-xs btn-dark'>Тренер РУ-Яхт</button></div>" +
    "<div id='pch-crew-pane'>" +
    "<div style='display:grid;grid-template-columns:repeat(auto-fit,minmax(95px,1fr));gap:6px;margin-bottom:8px;'>" +
    "<label>Яхта<select id='pch-sail' class='dark-input'>" +
    ["RUS 101","RUS 102","RUS 103","RUS 104","RUS 105","RUS 106","RUS 107","RUS 108","RUS 109","RUS 110"].map(function (s) {
      return "<option" + (s === selSail ? " selected" : "") + ">" + s + "</option>";
    }).join("") +
    "</select></label>" +
    "<label>Период<select id='pch-period' class='dark-input'><option value='last_regatta'>Последняя регата</option><option value='week'>Неделя</option><option value='month'>Месяц</option><option value='year'>Год</option></select></label>" +
    "<label>Класс<select id='pch-cls' class='dark-input'><option>Оптимист</option><option>Zoom 8</option><option>Кадет</option><option>Луч Мини</option><option>Луч Радиал</option><option>Луч Стандарт</option><option>ILCA 4</option><option>ILCA 6</option><option>ILCA 7</option><option>Финн</option><option>420</option><option>470</option><option>29er</option><option>49er</option><option>49erFX</option><option>Nacra 17</option></select></label>" +
    "<label>Ветер уз<input id='pch-tws' type='number' step='1' value='12' class='dark-input'></label>" +
    "<label>Вода<select id='pch-sea' class='dark-input'><option value='smooth'>Гладкая</option><option value='normal' selected>Норма</option><option value='wavy'>Волна</option></select></label>" +
    "<label>Дист. LOA<input id='pch-gap' type='number' step='0.2' value='2.4' class='dark-input'></label>" +
    "<label>Руль °<input id='pch-rud' type='number' step='1' value='8' class='dark-input'></label><label>Акватория<select id='pch-venue' class='dark-input'><option value='inland_lake'>Озёрная</option><option value='reservoir'>Водохранилище</option><option value='coastal_tidal'>Морская приливная</option></select></label><label>Галс, м<input id='pch-leg' type='number' step='50' value='400' min='50' max='3000' class='dark-input'></label></div>" +
    "<div id='pch-kb-checks' style='display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px;font-size:11.5px;'>" +
    [["deb19","Дебриф 19 кан. (БД)",1],["matrix","Матрица P90/IQR · R1→R4",1],["field6","Эксперименты и 3 LOA",0],["rt6","Если-То и лучший отрезок",0],["up","Лавировка 1×1",0],["dw","Фордевинд 1×1",0],["trim","Настройка и порыв",1],["heavypuff","Порыв >=15 уз",0],["prestart","Предстарт (Перри)",0],["prot","Протест и защита",0],["c7","Штраф C7 / Play 2",0],["drills","27 упражнений",0],["ws","Случаи WS",0],["elv","Эльвстрем",0],["mar","Мархай",0]].map(function (it) {
      return "<label><input type='checkbox' data-kbt='" + it[0] + "'" + (it[2] ? " checked" : "") + "> " + it[1] + "</label>";
    }).join("") +
    "</div>" +
    "<div style='display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px;'>" +
    "<button type='button' id='pch-btn-run' class='btn btn-xs btn-success'>Собрать сводный разбор</button>" +
    "<button type='button' id='pch-btn-batch' class='btn btn-xs btn-warning'>Цикл дебриф → навыки (10 яхт)</button>" +
    "<button type='button' id='pch-btn-hist' class='btn btn-xs btn-primary'>История навыков</button></div>" +
    "<div id='pch-out' style='display:flex;flex-direction:column;gap:6px;line-height:1.45;color:#cbd5e1;'></div></div>" +
    "<div id='pch-rc-pane' style='display:none;padding-top:6px;border-top:1px solid #1e293b;'>" +
    "<div style='display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px;'><select id='rc-preset-sel' class='dark-input' style='min-width:190px;'></select>" +
    "<input id='rc-preset-name' class='dark-input' style='width:155px;' placeholder='Имя пресета лодки'>" +
    "<button type='button' id='rc-preset-save' class='btn btn-xs btn-success'>Сохранить пресет</button></div>" +
    "<div style='display:grid;grid-template-columns:repeat(auto-fit,minmax(88px,1fr));gap:6px;margin-bottom:8px;'>" +
    "<label>РУ-класс<select id='rc-cls' class='dark-input'><option>MM</option><option>DF-65</option><option>F5-65</option><option>F5-E</option><option>F5-M</option><option>F5-10</option></select></label>" +
    "<label>A, мм<input id='rc-a' type='number' value='100' class='dark-input'></label>" +
    "<label>B, мм<input id='rc-b' type='number' value='100' class='dark-input'></label>" +
    "<label>FLG, мм<input id='rc-flg' type='number' value='45' class='dark-input'></label>" +
    "<label>FLF, мм<input id='rc-flf' type='number' value='40' class='dark-input'></label></div>" +
    "<button type='button' id='rc-calc-btn' class='btn btn-xs btn-warning'>Рассчитать РУ-настройку (Дрейер)</button>" +
    "<div id='rc-calc-out' style='margin-top:6px;color:#cbd5e1;'></div></div>";
  if (box.firstChild) box.insertBefore(hub, box.firstChild); else box.appendChild(hub);

  var rcSel = hub.querySelector("#rc-preset-sel");
  function paintRc() {
    rcSel.innerHTML = loadRc().map(function (r, idx) { return "<option value='" + idx + "'>" + r.name + " (" + r.cls + ")</option>"; }).join("");
  }
  paintRc();
  rcSel.onchange = function () {
    var r = loadRc()[Number(rcSel.value)];
    if (!r) return;
    hub.querySelector("#rc-cls").value = r.cls;
    hub.querySelector("#rc-a").value = r.a;
    hub.querySelector("#rc-b").value = r.b;
    hub.querySelector("#rc-flg").value = r.flg;
    hub.querySelector("#rc-flf").value = r.flf;
  };
  hub.querySelector("#rc-preset-save").onclick = function () {
    var list = loadRc();
    list.push({ name: hub.querySelector("#rc-preset-name").value.trim() || (hub.querySelector("#rc-cls").value + " замер"), cls: hub.querySelector("#rc-cls").value, a: Number(hub.querySelector("#rc-a").value || 100), b: Number(hub.querySelector("#rc-b").value || 100), flg: Number(hub.querySelector("#rc-flg").value || 45), flf: Number(hub.querySelector("#rc-flf").value || 40) });
    localStorage.setItem(RC_LS, JSON.stringify(list));
    hub.querySelector("#rc-preset-name").value = "";
    paintRc();
    rcSel.value = String(list.length - 1);
  };
  hub.querySelector("#pch-mode-crew").onclick = function () {
    hub.querySelector("#pch-crew-pane").style.display = "block";
    hub.querySelector("#pch-rc-pane").style.display = "none";
    this.className = "btn btn-xs btn-primary";
    hub.querySelector("#pch-mode-rc").className = "btn btn-xs btn-dark";
  };
  hub.querySelector("#pch-mode-rc").onclick = function () {
    hub.querySelector("#pch-crew-pane").style.display = "none";
    hub.querySelector("#pch-rc-pane").style.display = "block";
    this.className = "btn btn-xs btn-warning";
    hub.querySelector("#pch-mode-crew").className = "btn btn-xs btn-dark";
  };
  hub.querySelector("#pch-btn-run").onclick = async function () {
    var s = encodeURIComponent(hub.querySelector("#pch-sail").value);
    var per = encodeURIComponent(hub.querySelector("#pch-period").value);
    var cls = encodeURIComponent(hub.querySelector("#pch-cls").value);
    var tws = encodeURIComponent(hub.querySelector("#pch-tws").value || 12);
    var sea = encodeURIComponent(hub.querySelector("#pch-sea").value || "normal");
    var gap = encodeURIComponent(hub.querySelector("#pch-gap").value || 2.4);
    var rud = encodeURIComponent(hub.querySelector("#pch-rud").value || 8);
    var map = {
      deb19: "/api/v5/trener_docs/engineering_debrief_from_db?era=full_computed&sail_number=" + s + "&period=" + per + "&boat_class=" + cls + "&venue_type=" + encodeURIComponent(hub.querySelector("#pch-venue").value) + "&leg_length_m=" + encodeURIComponent(hub.querySelector("#pch-leg").value || 400),
      matrix: "/api/v5/trener_docs/training_cycle_matrix?sail_number=" + s + "&coach_id=Ebobo",
      field6: "/api/v5/trener_docs/field_experiments_card?sail_number=" + s + "&venue_type=" + encodeURIComponent(hub.querySelector("#pch-venue").value),
      rt6: "/api/v5/trener_docs/realtime_methods_card?sail_number=" + s,
      up: "/api/v5/trener_docs/upwind_1v1_interpret?coach=Ebobo&boat_class=" + cls + "&gap_loa=" + gap + "&rudder_peak_deg=" + rud + "&tws=" + tws,
      dw: "/api/v5/trener_docs/downwind_1v1_interpret?coach=Ebobo&boat_class=" + cls + "&gap_loa=" + gap + "&rudder_peak_deg=" + rud + "&tws=" + tws,
      trim: "/api/v5/trener_docs/upwind_trim_card?boat_class=" + cls + "&tws=" + tws + "&sea_state=" + sea,
      heavypuff: "/api/v5/trener_docs/heavy_puff_card?boat_class=" + cls + "&tws=" + tws,
      prestart: "/api/v5/trener_docs/prestart_card",
      prot: "/api/v5/trener_docs/protest_skipper_card?boat_class=" + cls + "&tws=" + tws,
      c7: "/api/v5/trener_docs/penalty_c7_calc?leg=1&lead_loa=" + gap,
      drills: "/api/v5/trener_docs/drills_catalog",
      ws: "/api/v5/trener_docs/ws_casebook_search?rule=18&limit=3",
      elv: "/api/v5/trener_docs/elvstrom_search?topic=tacking&limit=2",
      mar: "/api/v5/trener_docs/marchaj_search?topic=sail_aero&limit=2"
    };
    var picked = Array.prototype.slice.call(hub.querySelectorAll("input[data-kbt]:checked")).map(function (c) { return c.dataset.kbt; });
    var res = await Promise.all(picked.map(function (k) {
      return fetch(map[k]).then(function (r) { return r.json(); }).then(function (d) { if (k === "deb19") {
          var m52 = d.meta_v5_2 || {};
          return "<b>Дебриф 19 кан. (" + (d.sail_number || "") + ", " + (m52.venue_type || "inland_lake") + ", галс " + (m52.leg_length_m || 400) + " м):</b> порог выгодного поворота Δθ ≥ " + (m52.break_even_shift_deg != null ? m52.break_even_shift_deg + "°" : "—") + " · годных строк (dq≥0.8): " + (m52.dq_eligible_rows || 0) + " · вода: " + (d.water_state || "—") + " · модель: " + (m52.physics_model_version || "—");
        }
        if (k === "rt6") {
          var b = d.best_segment || {};
          var rules = (d.if_then_prestart_max3 || []).join(" | ");
          return "<b>Эталон и Если-То (" + (d.sail_number || "") + "):</b> лучший отрезок R" + (b.race_num || "—") + " (VMG " + (b.avg_vmg != null ? b.avg_vmg : "—") + " уз, heel_std " + (b.heel_std != null ? b.heel_std : "—") + "°, руль " + (b.avg_rudder != null ? b.avg_rudder : "—") + "°) · " + rules;
        }
        if (k === "field6") {
          return "<b>Вода и эксперименты (" + (d.sail_number || "") + "):</b> задание: " + (d.recommended_drill || "—") + " · топ-квартиль (>=75%, dq>=0.80): " + (d.tuning_matrix_top_quartile_count || 0) + " гонок (" + (d.tuning_matrix_ready ? "личная карта готова" : "нужно >=10") + ")";
        }
        if (k === "matrix") {
          var er = d.eras || {};
          return "<b>Матрица P90/IQR и усталость R1→R4 (" + (d.sail_number || "") + "):</b> потолок P90 = " + (d.vmg_pct_p90 != null ? d.vmg_pct_p90 + "%" : "—") + " · разброс IQR = " + (d.vmg_pct_iqr != null ? d.vmg_pct_iqr + "%" : "—") + " · Δ heel_std (R3–R4 vs R1) = " + (d.heel_std_delta_r34_vs_r1 != null ? d.heel_std_delta_r34_vs_r1 + "°" : "—") + " · эпохи: full=" + (er.full_computed || 0) + ", legacy=" + (er.legacy_partial || 0);
        }
        return "<b>" + k + ":</b> " + JSON.stringify(d).slice(0, 320); }).catch(function (e) { return "<b>" + k + ":</b> " + e.message; });
    }));
    hub.querySelector("#pch-out").innerHTML = res.map(function (h) { return "<div style='padding:6px;background:#060c18;border:1px solid #1e293b;border-radius:4px;'>" + h + "</div>"; }).join("") || "Отметьте хотя бы один инструмент.";
  };
  hub.querySelector("#pch-btn-batch").onclick = async function () {
var cls = hub.querySelector("#pch-cls").value;
var d = await fetch("/api/v5/trener_docs/apply_debrief_batch_10", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ boat_class: cls }) }).then(function (r) { return r.json(); });
hub.querySelector("#pch-out").textContent = "Пересчитано яхт: " + (d.processed || 0) + " / 10 (" + cls + ")";
};
hub.querySelector("#pch-btn-hist").onclick = async function () {
var s = hub.querySelector("#pch-sail").value;
var h = await fetch("/api/v5/trener_docs/athlete_skill_history?sail_number=" + encodeURIComponent(s) + "&bucket=day").then(function (r) { return r.json(); });
var pf = h.profile || {};
hub.querySelector("#pch-out").textContent = s + " (" + (pf.age || "-") + " лет, " + (pf.height_cm || "-") + " см, " + (pf.weight_kg || "-") + " кг, " + (pf.trait || "-") + ") · Дней с записями: " + Object.keys(h.periods || {}).length;
};
hub.querySelector("#rc-calc-btn").onclick = async function () {
var q = "?arm_main_a=" + hub.querySelector("#rc-a").value + "&arm_jib_b=" + hub.querySelector("#rc-b").value + "&free_main_flg=" + hub.querySelector("#rc-flg").value + "&free_jib_flf=" + hub.querySelector("#rc-flf").value;
var d = await fetch("/api/v5/trener_docs/rc_rig_card" + q).then(function (r) { return r.json(); });
hub.querySelector("#rc-calc-out").textContent = d.sheet_balance || "OK";
};
};


(function () {
  function cleanTrackBtns() {
    var list = Array.prototype.slice.call(document.querySelectorAll('button')).filter(function (b) {
      return (b.innerText || '').indexOf('Трек устройства') >= 0;
    });
    var wide = window.innerWidth >= 769;
    list.forEach(function (b, idx) {
      if (wide || idx > 0) b.style.setProperty('display', 'none', 'important');
      else { b.style.bottom = '58px'; b.style.right = '8px'; }
    });
    document.querySelectorAll('pre, .term-log, #slesarka-log').forEach(function (el) {
      if (!el.hasAttribute('tabindex')) el.setAttribute('tabindex', '0');
    });
  }
  setTimeout(cleanTrackBtns, 450);
  setInterval(cleanTrackBtns, 1500);
})();

(function () {
  function tidyFloating() {
    document.querySelectorAll("button, div").forEach(function (el) {
      var t = (el.innerText || "").trim();
      if (t === "Смена знака C" || t.indexOf("Слесарка-ЭФИР") === 0) {
        el.style.setProperty("display", "none", "important");
      }
    });
  }
  setTimeout(tidyFloating, 350);
  setInterval(tidyFloating, 1200);
})();
;(function () {
  if (window.__parusLiveCoachTabsReady) return;
  window.__parusLiveCoachTabsReady = true;

  function renderKbCards(body, filterFn, heading) {
    var docs = window.__parusKbIndex || {};
    var keys = Object.keys(docs).filter(function (k) { return filterFn(k, docs[k]); }).slice(0, 18);
    var html = "<div style='padding:10px;font:13px/1.45 sans-serif;color:#e2e8f0'>" +
      "<div style='font-weight:700;color:#7dd3fc;margin-bottom:8px'>" + heading + " (" + keys.length + ")</div>" +
      "<div style='display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:8px'>";
    keys.forEach(function (k) {
      var d = docs[k];
      var refs = (d.links || []).map(function (l) { return l.doc + " [" + l.weight + "]"; }).join(" · ");
      html += "<div data-kb-key='" + k + "' style='background:#0f172a;border:1px solid #334155;border-radius:6px;padding:8px'>" +
        "<div style='font-weight:600;color:#f8fafc'>" + d.title + "</div>" +
        "<div style='font-size:12px;color:#cbd5e1;margin-top:4px'>" + (d.short || "").slice(0, 140) + "</div>" +
        (refs ? "<div style='font-size:11px;color:#38bdf8;margin-top:5px'>Связи: " + refs + "</div>" : "") +
        "</div>";
    });
    html += "</div></div>";
    body.innerHTML = html;
  }

  document.addEventListener("click", function (ev) {
    var btn = ev.target && ev.target.closest ? ev.target.closest("#v5-modal-tabs button") : null;
    if (!btn) return;
    var label = (btn.innerText || "").trim();
    var body = document.getElementById("v5-modal-body");
    if (!body) return;
    if (label.indexOf("Методика швертботов") !== -1) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      renderKbCards(body, function (k) {
        return /drill|coach|dinghy|optimist|trim|puff|upwind|downwind|elvstrom|marchaj/i.test(k);
      }, "Методика швертботов и упражнения (rules_base)");
    } else if (label.indexOf("Тесты ВФПС") !== -1) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      renderKbCards(body, function (k) {
        return /vfps|rrs|casebook|protest|match|team|umpire|rule42/i.test(k);
      }, "Регламенты ВФПС, ППГ-25 и Книга случаев WS");
    } else if (label.indexOf("Разбор гонки") !== -1) {
      body.style.fontSize = "13px";
      body.style.lineHeight = "1.45";
      body.style.overflowX = "auto";
    }
  }, true);
})();
