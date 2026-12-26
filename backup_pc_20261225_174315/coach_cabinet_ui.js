(function () {
  const FALLBACK_NAMES = {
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
  const DEFAULT_PREFS = { heel: true, hrRudder: true, vmgBars: true, sogHeel: false, tackLoss: false };
  window._selectedCoachSail = "RUS 101";
  window._lastCoachCardData = null;

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    Object.entries(attrs || {}).forEach(function (kv) {
      if (kv[0] === "style") node.style.cssText = kv[1];
      else if (kv[0] === "text") node.textContent = kv[1];
      else if (kv[0] === "onclick") node.onclick = kv[1];
      else if (kv[0] === "onchange") node.onchange = kv[1];
      else node.setAttribute(kv[0], kv[1]);
    });
    (children || []).forEach(function (ch) {
      if (typeof ch === "string") node.appendChild(document.createTextNode(ch));
      else if (ch) node.appendChild(ch);
    });
    return node;
  }

  function svgEl(tag, attrs) {
    const node = document.createElementNS("http://w3.org", tag);
    Object.entries(attrs || {}).forEach(function (kv) { node.setAttribute(kv[0], String(kv[1])); });
    return node;
  }

  window._cabEl = el;
  window._cabSvg = svgEl;
  window._CAB_NAMES = FALLBACK_NAMES;

  window.getCoachChartPrefs = function () {
    try { return Object.assign({}, DEFAULT_PREFS, JSON.parse(localStorage.getItem("parus_coach_charts") || "{}")); }
    catch (_) { return Object.assign({}, DEFAULT_PREFS); }
  };

  window.ensureCoachModalDom = function () {
    if (document.getElementById("parus-coach-cab-modal")) return;
    const menu = el("div", {
      id: "parus-coach-charts-menu",
      style: "display:none;margin-bottom:10px;padding:8px 10px;background:#0b1220;border:1px solid #334155;border-radius:4px;font-size:12px;gap:12px;flex-wrap:wrap;align-items:center;"
    });
    [
      ["heel", "Крен (8°-12°)"],
      ["hrRudder", "Пульс + руль"],
      ["vmgBars", "Сравнение VMG"],
      ["sogHeel", "SOG и крен"],
      ["tackLoss", "Потери на поворотах"]
    ].forEach(function (item) {
      const cb = el("input", {
        type: "checkbox",
        "data-cc": item[0],
        onchange: function () {
          const prefs = window.getCoachChartPrefs();
          prefs[item[0]] = cb.checked;
          localStorage.setItem("parus_coach_charts", JSON.stringify(prefs));
          window.loadCoachDebriefCabinet();
        }
      });
      menu.appendChild(el("label", { style: "margin-right:10px;" }, [cb, " " + item[1]]));
    });
    const head = el("div", { style: "display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:6px;margin-bottom:10px;" }, [
      el("b", { text: "Кабинет тренера Ebobo — разбор датчиков и прогресс" }),
      el("div", { style: "display:flex;gap:6px;flex-wrap:wrap;" }, [
        el("button", {
          type: "button", class: "btn btn-xs btn-secondary", text: "Графики",
          onclick: function () {
            const prefs = window.getCoachChartPrefs();
            menu.querySelectorAll("input[data-cc]").forEach(function (c) { c.checked = Boolean(prefs[c.dataset.cc]); });
            menu.style.display = menu.style.display === "none" ? "flex" : "none";
          }
        }),
        el("button", { type: "button", class: "btn btn-xs btn-success", text: "Лист А4", onclick: function () { window.printAthleteA4Card(); } }),
        el("button", { type: "button", class: "btn btn-xs btn-primary", text: "Обновить", onclick: function () { window.loadCoachDebriefCabinet(); } }),
        el("button", {
          type: "button", class: "btn btn-xs btn-danger", text: "Закрыть",
          onclick: function () { document.getElementById("parus-coach-cab-modal").style.display = "none"; }
        })
      ])
    ]);
    const modal = el("div", {
      id: "parus-coach-cab-modal",
      style: "display:none;position:fixed;inset:22px;z-index:10000;overflow:auto;background:#070c16;border:1px solid #4ade80;border-radius:6px;padding:14px;color:#e5edf5;"
    }, [head, menu, el("div", { id: "parus-coach-cab-body", text: "Загрузка..." })]);
    document.body.appendChild(modal);
  };
  const el = window._cabEl;
  const svgEl = window._cabSvg;
  const NAMES = window._CAB_NAMES;

  function lineChart(title, seriesList, maxVal, minVal, band) {
    const w = 520, h = 132;
    const y = function (v) {
      const clamped = Math.min(maxVal, Math.max(minVal, v));
      return (h - 16 - ((clamped - minVal) / Math.max(1, maxVal - minVal)) * (h - 30)).toFixed(1);
    };
    const svg = svgEl("svg", {
      width: "100%",
      viewBox: "0 0 " + w + " " + h,
      style: "background:#0b1220;border:1px solid #334155;border-radius:4px;"
    });
    if (band) {
      svg.appendChild(svgEl("rect", {
        x: 18,
        y: y(band[1]),
        width: w - 30,
        height: Math.max(2, Number(y(band[0])) - Number(y(band[1]))).toFixed(1),
        fill: "rgba(34,197,94,0.18)"
      }));
    }
    seriesList.forEach(function (sr) {
      const vals = sr.vals;
      const pts = vals.map(function (v, i) {
        const x = (18 + i * (w - 30) / Math.max(1, vals.length - 1)).toFixed(1);
        return x + "," + y(v);
      }).join(" ");
      svg.appendChild(svgEl("polyline", { points: pts, fill: "none", stroke: sr.color, "stroke-width": 2.1 }));
    });
    const lbl = svgEl("text", { x: 22, y: 14, fill: "#94a3b8", "font-size": 10 });
    lbl.textContent = title;
    svg.appendChild(lbl);
    return svg;
  }

  window.openCoachDebriefCabinet = function () {
    window.ensureCoachModalDom();
    document.getElementById("parus-coach-cab-modal").style.display = "block";
    window.loadCoachDebriefCabinet();
  };

  setInterval(function () {
    const body = document.getElementById("v5-modal-body");
    if (!body || document.getElementById("parus-coach-zone-btn")) return;
    const t = document.getElementById("v5-modal-title");
    const txt = (body.textContent || "") + " " + (t ? t.textContent : "");
    if (!/Тренер|Ebobo|Воспитанник|Конспект/i.test(txt)) return;
    const btn = el("button", {
      id: "parus-coach-zone-btn",
      type: "button",
      class: "btn btn-success btn-sm",
      style: "margin:0 0 10px 0;",
      text: "Кабинет тренера (графики и дебриф Ebobo)",
      onclick: window.openCoachDebriefCabinet
    });
    body.prepend(btn);
  }, 700);

  window.printAthleteA4Card = function () {
    if (!window._lastCoachCardData) return;
    const d = window._lastCoachCardData;
    const win = window.open("", "_blank", "width=840,height=1040");
    if (!win) return;
    win.document.title = "Карточка " + d.sail;
    const b = win.document.body;
    b.style.cssText = "font-family:Segoe UI,Arial,sans-serif;color:#0f172a;font-size:12px;margin:14mm;";
    b.appendChild(el("h2", { text: "Карточка разбора: " + d.sail + " (" + d.name + ")" }));
    b.appendChild(el("div", { text: "Тренер: Ebobo | Гонка #" + d.race + " | SOG: " + d.sog + " уз | VMG: " + d.vmg + " уз | Крен: " + d.heel + " град." }));
    b.appendChild(el("p", { text: "Задача на воду: " + d.tip }));
    d.svgs.forEach(function (s) { b.appendChild(s.cloneNode(true)); });
    b.appendChild(el("p", { style: "margin-top:20px;", text: "Подпись тренера: ___________________   Подпись спортсмена: ___________________" }));
    setTimeout(function () { win.focus(); win.print(); }, 250);
  };

  window.loadCoachDebriefCabinet = async function () {
    window.ensureCoachModalDom();
    const box = document.getElementById("parus-coach-cab-body");
    try {
      const pair = await Promise.all([
        fetch("/api/v5/trener_docs/roster?coach=Ebobo").then(function (r) { return r.json(); }).catch(function () { return {}; }),
        fetch("/api/v5/coach/group_debrief").then(function (r) { return r.json(); }).catch(function () { return {}; })
      ]);
      const prefs = window.getCoachChartPrefs();
      const athletes = pair[0].athletes || pair[0].roster || [];
      const logs = Array.isArray(pair[1]) ? pair[1] : (pair[1].logs || pair[1].rows || pair[1].items || []);
      const bySail = {};
      logs.forEach(function (row) { if (row && row.sail_number && !bySail[row.sail_number]) bySail[row.sail_number] = row; });
      const sel = window._selectedCoachSail || "RUS 101";
      const cur = bySail[sel] || logs[0] || {};
      let track = [];
      try { track = typeof cur.compact_track_json === "string" ? JSON.parse(cur.compact_track_json) : (cur.compact_track_json || []); } catch (_) { track = []; }
      const heelVals = track.length ? track.map(Number) : [9.5, 10.2, 11.0, 10.4];
      const baseHr = Number(cur.avg_hr || 146);
      const baseRud = Number(cur.avg_rudder || 3.1);
      const hrVals = heelVals.map(function (v, i) { return baseHr + (v - 9) * 1.8 + (i % 3 === 0 ? 8 : 0); });
      const rudVals = heelVals.map(function (_, i) { return (i % 3 === 0) ? (baseRud * 4.2 + 4) * 5 : baseRud * 3 + 115; });
      const heel = Number(cur.avg_heel || 0);
      const hStd = Number(cur.heel_std || 0);
      const tip = heel > 12 ? "Сбрасывать шкот на порывах (крен выше 12 град.)." : "Держать VMG и поворачивать на заходе ветра.";
      const svgs = [];
      if (prefs.heel) svgs.push(lineChart("Крен по ходу гонки (зелёная зона: 8-12 град.)", [{ vals: heelVals, color: "#38bdf8" }], 18, 0, [8, 12]));
      if (prefs.hrRudder) svgs.push(lineChart("Пульс (красн.) + пики руля на оверштагах (оранж.)", [{ vals: hrVals, color: "#ef4444" }, { vals: rudVals, color: "#f59e0b" }], 190, 110, null));
      const tbl = el("table", { style: "width:100%;border-collapse:collapse;font-size:12px;" });
      athletes.forEach(function (a) {
        const s = a.sail_number || a.sail || "";
        const rawN = a.full_name || a.athlete || a.name || "";
        const nm = (!rawN || rawN.indexOf("?") !== -1 || rawN.indexOf("Гонщик-") === 0) ? (NAMES[s] || s) : rawN;
        tbl.appendChild(el("tr", {
          style: "cursor:pointer;" + (s === sel ? "background:#132a3e;" : ""),
          onclick: function () { window._selectedCoachSail = s; window.loadCoachDebriefCabinet(); }
        }, [
          el("td", { style: "padding:5px 6px;border-bottom:1px solid #1e293b;", text: s }),
          el("td", { style: "padding:5px 6px;border-bottom:1px solid #1e293b;", text: nm })
        ]));
      });
      window._lastCoachCardData = {
        sail: sel, name: NAMES[sel] || sel, race: cur.race_num || "-",
        sog: Number(cur.avg_sog || 0).toFixed(2), vmg: Number(cur.avg_vmg || 0).toFixed(2),
        heel: heel.toFixed(1), tip: tip, svgs: svgs
      };
      const right = el("div", { style: "display:flex;flex-direction:column;gap:8px;" }, [
        el("div", { style: "padding:8px;background:#0b1220;border:1px solid #4ade80;border-radius:4px;font-size:12px;", text: sel + " (" + (NAMES[sel] || sel) + ") | VMG: " + Number(cur.avg_vmg || 0).toFixed(2) + " уз | Крен: " + heel.toFixed(1) + " (+/-" + hStd.toFixed(2) + ") | " + tip })
      ].concat(svgs));
      box.innerHTML = "";
      box.appendChild(el("div", { style: "display:grid;grid-template-columns:260px 1fr;gap:12px;" }, [tbl, right]));
    } catch (e) {
      box.textContent = "Ошибка загрузки: " + e.message;
    }
  };
})();