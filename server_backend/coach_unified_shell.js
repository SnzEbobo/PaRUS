(function () {
  var TABS = [
    ["debrief", "Разбор гонки и графики"],
    ["arsenal", "Арсенал методов и БЗ"],
    ["tuning", "Личная карта настроек"]
  ];
  var SAILS = ["RUS 101","RUS 102","RUS 103","RUS 104","RUS 105","RUS 106","RUS 107","RUS 108","RUS 109","RUS 110"];
  window._ucSail = window._ucSail || "RUS 110";
  window._ucTab = window._ucTab || "debrief";

  function el(tag, css, text) {
    var n = document.createElement(tag);
    if (css) n.style.cssText = css;
    if (text != null) n.textContent = text;
    return n;
  }

  function renderDebrief(pane) {
    pane.textContent = "Загрузка debrief_v5.2 (только full_computed и dq_score >= 0.80)...";
    fetch("/api/v5/trener_docs/engineering_debrief_from_db?era=full_computed&sail_number=" + encodeURIComponent(window._ucSail) + "&period=last_regatta")
      .then(function (r) { return r.json(); })
      .then(function (d) {
        pane.innerHTML = "";
        var m = d.meta_v5_2 || {};
        var head = el("div", "padding:10px;background:#0b1324;border:1px solid #38bdf8;border-radius:6px;margin-bottom:10px;",
          window._ucSail + " · Акватория: " + (m.venue_type || "inland_lake") +
          " · Порог поворота: " + (m.break_even_shift_deg != null ? m.break_even_shift_deg + "°" : "—") +
          " · Годных строк (dq>=0.8): " + (m.dq_eligible_rows || 0) +
          " · Модель: " + (m.physics_model_version || "v5.2_hiking_arms"));
        pane.appendChild(head);
        var drills = d.recommended_drills || [];
        if (!drills.length) {
          pane.appendChild(el("div", "padding:10px;background:#0a1f16;border:1px solid #22c55e;border-radius:6px;", "Отклонений выше порога нет — рабочий эталон."));
          return;
        }
        drills.forEach(function (dr) {
          pane.appendChild(el("div", "padding:9px;margin-bottom:6px;background:#09111f;border-left:3px solid #f59e0b;border-radius:4px;",
            "[" + dr.source_type + "] " + dr.drill + " (" + dr.duration_min + " мин) · Приёмка: " + dr.pass_criteria));
        });
      })
      .catch(function (e) { pane.textContent = "Ошибка загрузки: " + e.message; });
  }
  function renderArsenal(pane) {
    pane.textContent = "Загрузка карточек Базы знаний...";
    Promise.all([
      fetch("/api/v5/trener_docs/field_experiments_card?sail_number=" + encodeURIComponent(window._ucSail)).then(function (r) { return r.json(); }),
      fetch("/api/v5/trener_docs/realtime_methods_card?sail_number=" + encodeURIComponent(window._ucSail)).then(function (r) { return r.json(); })
    ]).then(function (pair) {
      pane.innerHTML = "";
      pane.appendChild(el("div", "padding:9px;margin-bottom:8px;background:#0b1324;border:1px solid #22c55e;border-radius:6px;",
        "Триггерное задание (10-15 мин): " + (pair[0].recommended_drill || "—")));
      (pair[1].if_then_prestart_max3 || []).forEach(function (rule, idx) {
        pane.appendChild(el("div", "padding:8px;margin-bottom:6px;background:#09111f;border:1px solid #334155;border-radius:4px;",
          "Правило Если-То #" + (idx + 1) + ": " + rule));
      });
      var b = pair[1].best_segment || {};
      pane.appendChild(el("div", "padding:9px;background:#0a1f16;border:1px solid #4ade80;border-radius:6px;",
        "Зелёный эталон: гонка R" + (b.race_num || "—") + " · VMG " + (b.avg_vmg != null ? b.avg_vmg : "—") + " уз · heel_std " + (b.heel_std != null ? b.heel_std : "—") + "°"));
    }).catch(function (e) { pane.textContent = "Ошибка БЗ: " + e.message; });
  }

  function renderTuning(pane) {
    pane.textContent = "Загрузка матрицы P90/IQR и 16 монотипов...";
    fetch("/api/v5/trener_docs/training_cycle_matrix?sail_number=" + encodeURIComponent(window._ucSail) + "&coach_id=Ebobo")
      .then(function (r) { return r.json(); })
      .then(function (d) {
        pane.innerHTML = "";
        pane.appendChild(el("div", "padding:10px;background:#0b1324;border:1px solid #38bdf8;border-radius:6px;",
          window._ucSail + " · Потолок VMG P90: " + (d.vmg_pct_p90 != null ? d.vmg_pct_p90 + "%" : "—") +
          " · Разброс IQR: " + (d.vmg_pct_iqr != null ? d.vmg_pct_iqr + "%" : "—") +
          " · Сдвиг heel_std (R3-R4 vs R1): " + (d.heel_std_delta_r34_vs_r1 != null ? d.heel_std_delta_r34_vs_r1 + "°" : "—")));
      })
      .catch(function (e) { pane.textContent = "Ошибка карты настроек: " + e.message; });
  }

  function renderRc(pane) {
    pane.innerHTML = "";
    pane.appendChild(el("div", "margin-bottom:8px;color:#fbbf24;", "Изолированный раздел РУ-яхт (MM, DF-65, F5-65, F5-E, F5-M, F5-10 · Дрейер)"));
    var btn = el("button", "padding:6px 10px;background:#d97706;color:#fff;border:none;border-radius:4px;cursor:pointer;", "Рассчитать баланс шкотов (A=100, B=100, FLG=45, FLF=40 мм)");
    var out = el("div", "margin-top:8px;padding:9px;background:#09111f;border:1px solid #334155;border-radius:4px;", "Нажмите расчёт.");
    btn.onclick = function () {
      fetch("/api/v5/trener_docs/rc_rig_card?arm_main_a=100&arm_jib_b=100&free_main_flg=45&free_jib_flf=40")
        .then(function (r) { return r.json(); })
        .then(function (d) { out.textContent = d.sheet_balance || "OK"; });
    };
    pane.appendChild(btn);
    pane.appendChild(out);
  }

  window.openUnifiedCoachShell = function (tabId) { if (typeof window.openCoachFullDeskV7 === 'function') return window.openCoachFullDeskV7(arguments[0] || '', arguments[1] || 'speed');
    if (tabId) window._ucTab = tabId;
    var ov = document.getElementById("parus-unified-coach");
    if (!ov) {
      ov = el("div", "position:fixed;inset:18px;z-index:10100;background:#070c16;border:1px solid #38bdf8;border-radius:8px;padding:14px;color:#e5edf5;display:flex;flex-direction:column;gap:10px;overflow:hidden;");
      ov.id = "parus-unified-coach";
      document.body.appendChild(ov);
    }
    ov.style.display = "flex";
    ov.innerHTML = "";
    var bar = el("div", "display:flex;flex-wrap:wrap;gap:6px;align-items:center;justify-content:space-between;");
    var tabRow = el("div", "display:flex;flex-wrap:wrap;gap:6px;");
    TABS.forEach(function (t) {
      var act = window._ucTab === t[0];
      var b = el("button", "padding:6px 10px;border-radius:5px;border:1px solid #334155;cursor:pointer;color:#f8fafc;background:" + (act ? "#0284c7" : "#0f172a") + ";", t[1]);
      b.onclick = function () { window.openUnifiedCoachShell(t[0]); };
      tabRow.appendChild(b);
    });
    var closeBtn = el("button", "padding:6px 10px;border-radius:5px;border:none;background:#dc2626;color:#fff;cursor:pointer;", "Закрыть");
    closeBtn.onclick = function () { ov.style.display = "none"; };
    bar.appendChild(tabRow);
    bar.appendChild(closeBtn);
    ov.appendChild(bar);

    var grid = el("div", "display:grid;grid-template-columns:150px 1fr;gap:12px;flex:1;min-height:0;overflow:auto;");
    var side = el("div", "display:flex;flex-direction:column;gap:4px;");
    SAILS.forEach(function (s) {
      var sb = el("button", "height:30px;text-align:left;padding:0 8px;border-radius:4px;border:1px solid #1e293b;cursor:pointer;color:#e2e8f0;background:" + (s === window._ucSail ? "#164e63" : "#0b1220") + ";", s);
      sb.onclick = function () { window._ucSail = s; window.openUnifiedCoachShell(); };
      side.appendChild(sb);
    });
    var main = el("div", "min-width:0;overflow:auto;padding-right:4px;");
    grid.appendChild(side);
    grid.appendChild(main);
    ov.appendChild(grid);
    if (window._ucTab === "debrief") renderDebrief(main);
    else if (window._ucTab === "tactics" && window._renderTacticsTab) window._renderTacticsTab(main);
    else if (window._ucTab === "arsenal") renderArsenal(main);
    else if (window._ucTab === "tuning") renderTuning(main);
    else renderDebrief(main);
  };
  window.openCoachDebriefCabinet = window.openUnifiedCoachShell;
  window.openV5CoachZone = window.openUnifiedCoachShell;
})();

;(function () {
  if (window.__parusKbTooltipReady) return;
  window.__parusKbTooltipReady = true;

  var KB_CORE = {
    "metric.vmg": {
      title: "VMG · Полезная скорость на ветер",
      short: "Проекция скорости сквозь воду на ось истинного ветра с учётом дрейфа: STW * cos(TWA - leeway).",
      usage: "Сочетай с процентилем когорты и длиной галса при dq_score >= 0.80.",
      expected: "Удержание >= 50-го процентиля без провала в зажим или уваливание.",
      refs: ["BASE_SAILING_MATH_1.json#vmg", "marchaj_aero_hydro_index_v1.json#upwind"]
    },
    "metric.tack_break_even": {
      title: "Порог окупаемости поворота · Δθ_min",
      short: "Минимальный заход ветра, при котором выигрыш на новом галсе перекрывает потерю метров на оверштаге.",
      usage: "Сравнивай с shift_deg и leg_length_m перед решением о повороте.",
      expected: "Меньше пустых поворотов и неотрицательный tack_vs_median_m.",
      refs: ["BASE_SAILING_MATH_1.json#tack_break_even", "drill_rules_matrix_v1.json#fleet_tack_loss_lag"]
    },
    "tool.compare_mn": {
      title: "Сравнение M vs N (1 vs 2, 3 vs N, группы)",
      short: "Сравнивает медиану P50, разброс IQR и потолок P90 двух произвольных наборов яхт.",
      usage: "Фильтруй внутри одной эпохи schema_era, venue_type и water_state при dq_score >= 0.80.",
      expected: "Точное разделение скорости корпуса, стабильности техники и тактики.",
      refs: ["BASE_SAILING_MATH_1.json#cohorts", "coach_field_experiments_v1.json#rabbit_swap"]
    }
  };

  Promise.resolve(null)/*inline_kb*/.then(function (r) { return r.ok ? r.json() : null; }).then(function (idx) { if (idx && idx.docs) window.__parusKbIndex = idx.docs; }).catch(function () {});
  Promise.resolve(null)/*inline_math*/
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (d) { if (d && typeof d === "object") window.__parusBaseMath = d; })
    .catch(function () {});

  window._compareSailSetsMN_prev = function (rows, setA, setB, metricKey) {
    var pick = function (ids) {
      var map = {};
      ids.forEach(function (x) { map[String(x).trim().toUpperCase()] = true; });
      var vals = rows
        .filter(function (r) { return map[String(r.sail_number || "").trim().toUpperCase()] && r[metricKey] != null; })
        .map(function (r) { return Number(r[metricKey]); })
        .filter(function (v) { return isFinite(v); })
        .sort(function (a, b) { return a - b; });
      if (!vals.length) return { n: 0, p50: null, iqr: null, p90: null };
      var q = function (p) { return vals[Math.min(vals.length - 1, Math.floor((vals.length - 1) * p))]; };
      return { n: vals.length, p50: +q(0.5).toFixed(2), iqr: +(q(0.75) - q(0.25)).toFixed(2), p90: +q(0.9).toFixed(2) };
    };
    return { metric: metricKey, sideA: pick(setA), sideB: pick(setB) };
  };

  var tip = document.createElement("div");
  tip.id = "parus-kb-tooltip";
  tip.style.cssText = "display:none;position:fixed;z-index:99999;max-width:320px;padding:10px 12px;background:#0b1220;color:#e2e8f0;border:1px solid #38bdf8;border-radius:6px;font:12px/1.4 sans-serif;box-shadow:0 8px 24px rgba(0,0,0,.45);pointer-events:none;";
  var timer = null, sx = 0, sy = 0;

  function hideTip() {
    if (timer) { clearTimeout(timer); timer = null; }
    tip.style.display = "none";
  }

  function showTip(el, x, y) {
    var key = el.getAttribute("data-kb-key") || "";
    var idxDoc = (window.__parusKbIndex && (window.__parusKbIndex[key] || Object.values(window.__parusKbIndex).find(function (d) {
      return d.title && el.innerText && el.innerText.toLowerCase().indexOf(d.title.toLowerCase().slice(0, 8)) !== -1;
    }))) || null;
    var card = KB_CORE[key] || (idxDoc ? {
      title: idxDoc.title,
      short: idxDoc.short || "Документ базы знаний rules_base.",
      usage: "Термины: " + (idxDoc.terms || []).slice(0, 5).join(", "),
      expected: "Сверка решения с нормативным документом PaRUS v5.2.",
      refs: (idxDoc.links || []).map(function (l) { return l.doc + " (" + l.weight + ")"; })
    } : {
      title: (el.getAttribute("data-kb-title") || el.innerText || key || "Элемент").trim().slice(0, 64),
      short: el.getAttribute("title") || "Элемент рабочего пространства PaRUS v5.2.",
      usage: "Используй внутри активной когорты при dq_score >= 0.80.",
      expected: "Согласованная работа с выбранным разделом и rules_base.",
      refs: key ? [key] : []
    });
    if (!tip.parentNode) document.body.appendChild(tip);
    tip.innerHTML =
      "<div style='font-weight:700;color:#7dd3fc;margin-bottom:4px'>" + card.title + "</div>" +
      "<div>" + card.short + "</div>" +
      "<div style='margin-top:4px;color:#cbd5e1'><b>Как применять:</b> " + card.usage + "</div>" +
      "<div style='color:#86efac'><b>Результат:</b> " + card.expected + "</div>" +
      (card.refs.length ? "<div style='margin-top:4px;font-size:11px;color:#94a3b8'>БЗ: " + card.refs.join(" · ") + "</div>" : "");
    tip.style.left = Math.min(window.innerWidth - 336, Math.max(8, x + 12)) + "px";
    tip.style.top = Math.min(window.innerHeight - 160, Math.max(8, y + 12)) + "px";
    tip.style.display = "block";
  }

  document.addEventListener("pointerdown", function (ev) {
    var el = ev.target && ev.target.closest ? ev.target.closest("[data-kb-key], button, th") : null;
    if (!el) return;
    hideTip();
    sx = ev.clientX; sy = ev.clientY;
    timer = setTimeout(function () { showTip(el, sx, sy); }, 1500);
  }, true);

  document.addEventListener("pointerover", function (ev) {
    if (ev.pointerType === "touch") return;
    var el = ev.target && ev.target.closest ? ev.target.closest("[data-kb-key], button, th") : null;
    if (!el) return;
    hideTip();
    sx = ev.clientX; sy = ev.clientY;
    timer = setTimeout(function () { showTip(el, sx, sy); }, 1500);
  }, true);

  document.addEventListener("pointermove", function (ev) {
    if (timer && Math.hypot(ev.clientX - sx, ev.clientY - sy) > 8) hideTip();
  }, true);
  document.addEventListener("pointerout", hideTip, true);
  document.addEventListener("pointerup", hideTip, true);
  document.addEventListener("scroll", hideTip, true);
})();

/* PARUS_SHELL_UNIFIED_CLEAN */
window.__parusTacticsMode = "coach";

window.renderCleanBalanceBars = function (cb, mode) {
  var c = (cb && cb.components_m) ? cb.components_m : { hull_m: 0, technique_m: 0, tactics_m: 0 };
  var h = Number(c.hull_m || 0), t = Number(c.technique_m || 0), ta = Number(c.tactics_m || 0);
  var tot = Number((cb && cb.clean_balance_m != null) ? cb.clean_balance_m : (h + t + ta));
  var S = Math.ceil(Math.max(10, Math.abs(h), Math.abs(t), Math.abs(ta), Math.abs(tot)) / 5) * 5;
  var kid = mode === "kid";
  var rows = [
    [kid ? "Лодка и парус" : "Корпус (hull_m)", h],
    [kid ? "Управление и повороты" : "Техника (technique_m)", t],
    [kid ? "Выбор пути и ветра" : "Тактика (tactics_m)", ta],
    [kid ? "Итого чистый баланс" : "Чистый баланс (сумма)", tot]
  ];
  var wrap = document.createElement("div");
  wrap.style.cssText = "background:#0f172a;border:1px solid #334155;border-radius:6px;padding:10px;margin-bottom:8px";
  var head = document.createElement("div");
  head.style.cssText = "display:flex;justify-content:space-between;font-size:11px;color:#94a3b8;margin:0 74px 6px 154px";
  [-S, -(S / 2), 0, S / 2, S].forEach(function (v) {
    var sp = document.createElement("span");
    sp.textContent = (v > 0 ? "+" : "") + v.toFixed(1).replace(".0", "") + " м";
    head.appendChild(sp);
  });
  wrap.appendChild(head);
  rows.forEach(function (r) {
    var v = r[1], half = Math.min(50, Math.abs(v) / S * 50);
    var left = v >= 0 ? 50 : (50 - half), col = v >= 0 ? "#22c55e" : "#f97316";
    var line = document.createElement("div");
    line.style.cssText = "display:flex;align-items:center;gap:8px;margin:5px 0;font-size:12px";
    var lbl = document.createElement("div");
    lbl.style.cssText = "width:146px;flex:0 0 146px;color:#e2e8f0";
    lbl.textContent = r[0];
    var track = document.createElement("div");
    track.style.cssText = "position:relative;flex:1;height:14px;background:#1e293b;border-radius:3px;border:1px solid #334155";
    var zero = document.createElement("div");
    zero.style.cssText = "position:absolute;left:50%;top:0;bottom:0;width:1px;background:#e2e8f0";
    var bar = document.createElement("div");
    bar.style.cssText = "position:absolute;left:" + left.toFixed(2) + "%;width:" + half.toFixed(2) + "%;top:2px;bottom:2px;background:" + col + ";border-radius:2px";
    var num = document.createElement("b");
    num.style.cssText = "width:68px;text-align:right;color:" + col;
    num.textContent = (v >= 0 ? "+" : "") + v.toFixed(2) + " м";
    track.append(zero, bar);
    line.append(lbl, track, num);
    wrap.appendChild(line);
  });
  return wrap.outerHTML;
};

window.compareSailSetsMN = function (rows, setA, setB, metricKey) {
  var pick = function (ids) {
    var map = {};
    ids.forEach(function (x) { map[String(x).trim().toUpperCase()] = true; });
    var vals = rows
      .filter(function (r) { return map[String(r.sail_number || "").trim().toUpperCase()] && r[metricKey] != null; })
      .map(function (r) { return Number(r[metricKey]); })
      .filter(function (v) { return isFinite(v); })
      .sort(function (a, b) { return a - b; });
    if (!vals.length) return { n: 0, p50: null, iqr: null, p90: null };
    var q = function (p) { return vals[Math.min(vals.length - 1, Math.floor((vals.length - 1) * p))]; };
    return { n: vals.length, p50: +q(0.5).toFixed(2), iqr: +(q(0.75) - q(0.25)).toFixed(2), p90: +q(0.9).toFixed(2) };
  };
  return { metric: metricKey, sideA: pick(setA), sideB: pick(setB) };
};
window.__parusKbIndex = {"abc_cruising_basics_part1.json":{"title":"abc cruising basics part1","short":"Ваше маленькое путешествие в мир парусов завершено, можно переходить к другим разделам и частям курса. © Стекольщиков Андрей Борисович, Маслов Андрей Олегович Учебное пособие Ч. 2 ","terms":["ветра","фордевинд","стаксель","ветер","курс","гика","бакштаг","галса"],"links":[{"doc":"kb_teory_iskusstvo_plavanja_pod_parusami.json","weight":73},{"doc":"kb_teory_nastroika_yacht_Томас_Дрейер_Thomas_Dreyer.json","weight":61},{"doc":"kb_teory_1_Teoria_plavania_pod_parusami.json","weight":57}]},"BASE_SAILING_MATH.txt":{"title":"BASE SAILING MATH","short":"Часть 2. Математическое ядро: как из «грязных» сигналов получают физику Главная ловушка новичка — считать показания ветра и скорости на экране прямой истиной. Если скорость через в","terms":["ветра","скорость","угол","circ","каналы","cdot","скорости","расчётные"],"links":[{"doc":"kb_teory_1_Teoria_plavania_pod_parusami.json","weight":50},{"doc":"Rules_Base_race_analyzer_Full.json","weight":30},{"doc":"ws_rule42_420_guide.json","weight":22}]},"BASE_SAILING_MATH_1.json":{"title":"BASE SAILING MATH 1","short":"Проскальзывание стопоров шкота и оттяжки Водоросли и налёт на шверте и передней кромке днища Целостность и натяжение ремней откренивания Люфт пера руля и вертлюга гика Сразу после ","terms":["heel_std","avg_heel","крена","measured","avg_rudder","avg_vmg","compact_track_json","avg_tack_loss_m"],"links":[{"doc":"BASE_SAILING_MATH_1.txt","weight":64},{"doc":"coach_field_experiments_v1.json","weight":38},{"doc":"Rules_Base_race_analyzer_Full.json","weight":33}]},"BASE_SAILING_MATH_1.txt":{"title":"BASE SAILING MATH 1","short":"\"id\": 2524, \"race_num\": 1, \"sail_number\": \"RUS 110\", \"coach_id\": \"Ebobo\", \"athlete_name\": \"Попова Алиса\", \"avg_sog\": 5.85, \"max_sog\": null, \"avg_vmg\": 4.15, \"avg_heel\": 9.8, \"heel_","terms":["compact_track_json","avg_heel","heel_std","avg_rudder","avg_tack_loss_m","avg_sog","avg_vmg","tacks_count"],"links":[{"doc":"BASE_SAILING_MATH_1.json","weight":64},{"doc":"Rules_Base_race_analyzer_Full.json","weight":10},{"doc":"coach_field_experiments_v1.json","weight":6}]},"BASE_SAILING_MATH_2.txt":{"title":"BASE SAILING MATH 2","short":"Какие важные инструменты и возможности ещё упущены 1. Прослеживаемость версии модели (physics_model_version и spec_hash). Сейчас строки делятся только на legacy_partial и full_comp","terms":["physics_model_version","строки","full_computed","старт","если","версии","start_penalty_m","spec_hash"],"links":[{"doc":"ws_rule42_interpretations.json","weight":12},{"doc":"ws_offshore_special_regs_2026.json","weight":12},{"doc":"rrs_2025_2028_complete.json","weight":12}]},"class_specs_v5.json":{"title":"class specs v5","short":"coach_telemetry_logs_dq_ge_080 min_dry_platform_appendages_rig_rule_C_6_4 international_olympic Nacra 17 nominal_hull_mass ru_and_international 49erFX nominal_hull_mass ru_and_inte","terms":["ru_and_international","nominal_hull_mass","ilca","вфпс","international","shared_ilca_hull_nominal","ru_national","vfps_class_recognition"],"links":[{"doc":"vfps_skipper_qualification.json","weight":5},{"doc":"vfps_online_registration_guide.json","weight":5},{"doc":"vfps_national_prescriptions_2025.json","weight":5}]},"coach_dinghy_drills_v5.json":{"title":"coach dinghy drills v5","short":"2. Состав жюри: 5 (<90 яхт), 6 (90-220), 10 (>220). 1. Для участников младше 12 лет проверять отборочный допуск. Проверка допуска до 15 лет, минимум 3 гонки в серии и квоты по полу","terms":["team","fleet","swap","match","прил","ioda","сезинги","оттяжка"],"links":[{"doc":"kb_northu_MRM-2018-January-6-2020.json","weight":18},{"doc":"kb_northu_MatchRacingPlaybook.json","weight":7},{"doc":"drill_rules_matrix_v1.json","weight":5}]},"coach_discovered_kb.json":{"title":"coach discovered kb","short":"2. Слияние датчиков (Sensor Fusion — фильтр Маджвика / Калмана): 1. Косвенное определение TWD (Wind Shift) по поворотам: 2. Вариант 1: Монотипы и швертботы (Автономный трекер-анали","terms":["documents","missing","внешний","документ","parus","xlsx","архитектура","парусного"],"links":[{"doc":"documents_compliance_report.json","weight":126},{"doc":"kb_inventory_scan.json","weight":63},{"doc":"vfps_membership_reg.json","weight":10}]},"coach_field_experiments_v1.json":{"title":"coach field experiments v1","short":"delta heel_std (race_num=1 -> race_num>=3) <= 0.5 Удержать качество откренивания во второй половине дня Чек-лист воды, дыхания и посадки перед стартом 3-й гонки дня серия 3 и более","terms":["measured","vmg_vs_median_m","воды","корпуса","коридор","руля","heel_std","race_num"],"links":[{"doc":"drill_rules_matrix_v1.json","weight":49},{"doc":"BASE_SAILING_MATH_1.json","weight":38},{"doc":"marchaj_aero_hydro_index_v1.json","weight":10}]},"coach_kb_tactics_rig_bio.json":{"title":"coach kb tactics rig bio","short":"Поднят на 10 см Плотно выбрана Плотно > 13 уз 39–50 кг 100% вниз Умеренно выбрана Рабочее натяжение 8–13 уз 39–50 кг 100% вниз Свободна Полное пузо < 8 уз 39–50 кг Поднят на 16 см ","terms":["поднят","выбрана","плотно","вниз","свободна","лавировке","рабочее","натяжение"],"links":[{"doc":"prestart_guide_v1.json","weight":3},{"doc":"upwind_trim_guide_v1.json","weight":2},{"doc":"orc_ims_2026_rules.json","weight":2}]},"documents_compliance_report.json":{"title":"documents compliance report","short":"(текст не извлечён) Documents\\yf9ddxmzbxdzc2ptka9ot1w9s76k2omo.pdf MISSING (текст не извлечён) Documents\\yf06ed53mfdbmplkbduxdd724hwzekl4.pdf MISSING (текст не извлечён) Documents\\","terms":["documents","missing","текст","извлечён","xlsx","wntvvbciejg132wvuf4z69ltt92isces","rules_base","yf9ddxmzbxdzc2ptka9ot1w9s76k2omo"],"links":[{"doc":"coach_discovered_kb.json","weight":126},{"doc":"kb_inventory_scan.json","weight":58}]},"downwind_1v1_guide_v1.json":{"title":"downwind 1v1 guide v1","short":"Направление атаки: к центру дистанции (верно) или к краю (открывает коридор) Синхронность приведения и добора парусов на выходе Come Out Hot Выполнение поворота открениванием/весом","terms":["парусов","come","краю","приведения","весом","соперника","фордевинд","jibe"],"links":[{"doc":"kb_teory_1_Teoria_plavania_pod_parusami.json","weight":4},{"doc":"kb_northu_One-on-One-DOWNWIND.json","weight":4},{"doc":"kb_teory_nastroika_yacht_Томас_Дрейер_Thomas_Dreyer.json","weight":3}]},"drill_rules_matrix_v1.json":{"title":"drill rules matrix v1","short":"delta heel_std (race_num=1 -> race_num>=3) <= 0.5 Удержать качество откренивания во второй половине дня Чек-лист воды, дыхания и посадки перед стартом 3-й гонки дня серия 3 и более","terms":["measured","vmg_vs_median_m","воды","heel_std","model_estimated","ветер","avg_vmg_pct","корпуса"],"links":[{"doc":"coach_field_experiments_v1.json","weight":49},{"doc":"BASE_SAILING_MATH_1.json","weight":30},{"doc":"marchaj_aero_hydro_index_v1.json","weight":5}]},"elvstrom_technique_index_v1.json":{"title":"elvstrom technique index v1","short":"ФИЗИЧЕСКАЯ ПОДГО ТОВКА Откренивание яхты на лавировке в сильный ветер всегда было и оста­ ется наиболее трудным для новичка, особенно если ему больше двадцати лет. В этом возрасте ","terms":["спинакер","рулевой","чтобы","может","если","когда","швертбот","трапеции"],"links":[{"doc":"kb_teory_iskusstvo_plavanja_pod_parusami.json","weight":64},{"doc":"abc_cruising_basics_part1.json","weight":45},{"doc":"kb_teory_nastroika_yacht_Томас_Дрейер_Thomas_Dreyer.json","weight":30}]},"good_seamanship_anchoring.json":{"title":"good seamanship anchoring","short":"На якорной стоянке, течения, приливы и отливы Учитывать и знать хотя бы по лоции особенности якорной стоянки и судовождения в зоне нагонных ветровых течений. Изучить особенности як","terms":["якорной","якорь","стоянке","цепи","ветра","стоянки","якорную","якоря"],"links":[{"doc":"kb_teory_1_Teoria_plavania_pod_parusami.json","weight":26},{"doc":"abc_cruising_basics_part1.json","weight":26},{"doc":"ws_rule42_420_guide.json","weight":21}]},"heavy_puff_guide_v1.json":{"title":"heavy puff guide v1","short":"Vang Sheeting (оттяжка гика держит твист, гика-шкот регулирует угол атаки) Мощный добор ахтерштага Работа гика-шкотом и изменением твиста Каретка гика-шкота (Traveler) уменьшает уг","terms":["гика","твист","угол","атаки","каретку","вымпельный","ветер","response"],"links":[{"doc":"abc_cruising_basics_part1.json","weight":7},{"doc":"upwind_trim_guide_v1.json","weight":6},{"doc":"kb_teory_1_Teoria_plavania_pod_parusami.json","weight":6}]},"iceboat_dn_class_rules.json":{"title":"iceboat dn class rules","short":"lif4qo375w5fsqgk47d9f1se1yp9mgmt.pdf Оранжевый Красный Дерево или алюминий (углеволокно в гике запрещено). Только дерево (+ стеклопластик снаружи); углеволокно, пена и соты внутри ","terms":["дерево","углеволокно","только","стеклопластик","запрещены","кевлар","lif4qo375w5fsqgk47d9f1se1yp9mgmt","оранжевый"],"links":[{"doc":"ws_offshore_special_regs_2026.json","weight":3},{"doc":"BASE_SAILING_MATH_2.txt","weight":3},{"doc":"BASE_SAILING_MATH_1.json","weight":3}]},"ioda_northsails_optimist_2026.json":{"title":"ioda northsails optimist 2026","short":"До 31 декабря года исполнения 15 лет (младше 12 лет — подтверждённый отбор) Физическая и ментальная подготовка Тактика Управление корпусом Техника и трим Steve Irish & Phil Slater ","terms":["loose","slightly","medium","irish","slater","шпринт","оттяжка","гика"],"links":[{"doc":"upwind_trim_guide_v1.json","weight":4},{"doc":"coach_dinghy_drills_v5.json","weight":4},{"doc":"heavy_puff_guide_v1.json","weight":3}]},"kb_inventory_scan.json":{"title":"kb inventory scan","short":"ws_wingfoil_appendix_wf_2025.json ws_team_racing_callbook_2025.json ws_rule42_interpretations.json ws_rule42_420_guide.json ws_rule42_29er_guide.json ws_offshore_special_regs_2026.","terms":["documents","xlsx","docx","ws_wingfoil_appendix_wf_2025","ws_team_racing_callbook_2025","ws_rule42_interpretations","ws_rule42_420_guide","ws_rule42_29er_guide"],"links":[{"doc":"coach_discovered_kb.json","weight":63},{"doc":"documents_compliance_report.json","weight":58},{"doc":"manifest.json","weight":9}]},"kb_merilki_Meas_cert_DF-65_22.json":{"title":"kb merilki Meas cert DF-65 22","short":"Условие 1 Корпус 1.1 Используется яхта «DragonForce 65 Joysway Hobby (HK) Ltd.» с возможными модификациями Изготовителя. Все детали, кроме рангоута и парусов,должны быть оригинальн","terms":["мачта","парусов","соответствует","размерам","паруса","яхта","быть","рангоут"],"links":[{"doc":"kb_merilki_Meas_cert_F5-E_22.json","weight":21},{"doc":"kb_merilki_Meas_sert_F5-65_22.json","weight":16},{"doc":"kb_merilki_Meas_cert_F5-65_AUTOCALC.json","weight":16}]},"kb_merilki_Meas_cert_F5-10_22.json":{"title":"kb merilki Meas cert F5-10 22","short":"Измерено мерителем Паруса Стаксель Грот Площадь Главные размеры Передняя шкаторина Ширина парусаПлощадь треугольника фаловой доски высота ширина константа Площадь задней шкаторины ","terms":["площадь","длина","высота","константа","ширина","дополнительная","эскизу","комплекты"],"links":[{"doc":"orc_ims_2026_rules.json","weight":28},{"doc":"orc_ims_2025_rules.json","weight":28},{"doc":"kb_merilki_Meas_cert_F5-M_22.json","weight":22}]},"kb_merilki_Meas_cert_F5-65_AUTOCALC.json":{"title":"kb merilki Meas cert F5-65 AUTOCALC","short":"Измерено мерителем Пункт правил Условие 1 Корпус 1.1 Лодка с одним корпусом? 1.2 Длина корпуса не больше 66,1 см? 1.3 Имеется носовой кранец, 0,4 см длиной, 03 см шириной, закреплё","terms":["площадь","паруса","парусов","корпуса","управление","дополнительная","руль","пределы"],"links":[{"doc":"kb_merilki_Meas_sert_F5-65_22.json","weight":52},{"doc":"kb_merilki_Meas_cert_F5-10_22.json","weight":16},{"doc":"kb_merilki_Meas_cert_DF-65_22.json","weight":16}]},"kb_merilki_Meas_cert_F5-E_22.json":{"title":"kb merilki Meas cert F5-E 22","short":"Правило Условие 9.97 Корпус 3 a Длина корпуса ( Max. 100cм) 3 c Носовой кранец, 1 см шириной, закрепленный на плоской поверхности. 3 d Неподвижный киль и балласт 3 e Длина киля ( m","terms":["рангоут","паруса","измерено","размерам","допуск","длина","корпуса","киля"],"links":[{"doc":"kb_merilki_Meas_cert_DF-65_22.json","weight":21},{"doc":"kb_merilki_Meas_sert_F5-65_22.json","weight":14},{"doc":"kb_merilki_Meas_cert_F5-65_AUTOCALC.json","weight":14}]},"kb_merilki_Meas_cert_F5-M_22.json":{"title":"kb merilki Meas cert F5-M 22","short":"Расчет РАНГОУТ имеется должно быть Высота постановки грота H Высота крепления стакселя I ГРОТ B имеется должно быть превы- шение площадь Передняя шкаторина A Ширина B Ширина на выс","terms":["ширина","площадь","высоте","быть","рангоут","имеется","должно","высота"],"links":[{"doc":"orc_ims_2026_rules.json","weight":55},{"doc":"orc_ims_2025_rules.json","weight":55},{"doc":"kb_merilki_Meas_cert_F5-10_22.json","weight":22}]},"kb_merilki_Meas_sert_F5-65_22.json":{"title":"kb merilki Meas sert F5-65 22","short":"Измерено мерителем Пункт правил Условие 1 Корпус 1.1 Лодка с одним корпусом? 1.2 Длина корпуса не больше 66,1 см? 1.3 Имеется носовой кранец, 0,4 см длиной, 03 см шириной, закреплё","terms":["площадь","паруса","парусов","корпуса","управление","дополнительная","руль","пределы"],"links":[{"doc":"kb_merilki_Meas_cert_F5-65_AUTOCALC.json","weight":52},{"doc":"kb_merilki_Meas_cert_F5-10_22.json","weight":16},{"doc":"kb_merilki_Meas_cert_DF-65_22.json","weight":16}]},"kb_merilki_Mes_MM_2024.json":{"title":"kb merilki Mes MM 2024","short":"Схема маркировки паруса Правило Условие Корпус, палуба, киль, руль 1 Длина корпуса не более 535 мм (измеренная величина) 2 Ширина палубы в миделе не менее 166 мм (изм.) 4 Высота ко","terms":["паруса","более","класса","длина","корпуса","палубы","киля","мачты"],"links":[{"doc":"orc_ims_2026_rules.json","weight":16},{"doc":"orc_ims_2025_rules.json","weight":16},{"doc":"kb_merilki_Meas_sert_F5-65_22.json","weight":14}]},"kb_northu_MatchRacingPlaybook.json":{"title":"kb northu MatchRacingPlaybook","short":"NOTES MATCH RACING RESOURCES FOR MATCH RACING INFORMATION IN NORTH AMERICA US SAILING Match Racing webpage: ussailing.org – select: Competition > Adult > Racing > Match Racing Ther","terms":["boat","tack","buoy","mark","both","tacks","port","match"],"links":[{"doc":"upwind_1v1_guide_v1.json","weight":47},{"doc":"kb_northu_One-on-One-post.json","weight":47},{"doc":"kb_northu_MRM-2018-January-6-2020.json","weight":47}]},"kb_northu_MRM-2018-January-6-2020.json":{"title":"kb northu MRM-2018-January-6-2020","short":"CALENDARS World Sailing Upcoming Events Under “Discipline” select “Match Racing” North American Master Calendar Oakcliff Sailing Women’s International Match Racing Association (WIM","terms":["your","match","racing","team","will","some","they","sponsor"],"links":[{"doc":"kb_northu_north_u-How_to_Prepare_a_Protest_and_a_Defense-v2.json","weight":108},{"doc":"kb_northu_One-on-One-DOWNWIND.json","weight":48},{"doc":"kb_northu_MatchRacingPlaybook.json","weight":47}]},"kb_northu_north-u-trim-simulator-user-guide.json":{"title":"kb northu north-u-trim-simulator-user-guide","short":"northu.com p. 4 of 4 northu.com p. 3 of 4 QUIZ After your initial familiarization use the simulator for training: Change conditions and ask: How can we improve performance? What to","terms":["trim","simulator","change","controls","sail","speed","wind","northu"],"links":[{"doc":"kb_northu_Puff-Response-Heavy.json","weight":35},{"doc":"kb_northu_One-on-One-post.json","weight":16},{"doc":"upwind_1v1_guide_v1.json","weight":10}]},"kb_northu_north_u-How_to_Prepare_a_Protest_and_a_Defense-v2.json":{"title":"kb northu north u-How to Prepare a Protest and a Defense-v2","short":"northu.com p. 6 of 6 © This article is reprinted from Dave Perry’s 100 Best Racing Rules Quizzes with the author’s permission. How to deal with suspected lying Although protests ca","terms":["your","that","hearing","protest","jury","will","testimony","have"],"links":[{"doc":"kb_northu_MRM-2018-January-6-2020.json","weight":108},{"doc":"kb_northu_One-on-One-DOWNWIND.json","weight":44},{"doc":"kb_northu_MatchRacingPlaybook.json","weight":14}]},"kb_northu_One-on-One-DOWNWIND.json":{"title":"kb northu One-on-One-DOWNWIND","short":"© Bill Gladstone, North U. Bill.Gladstone@NorthU.com Clear Air The Cross Over can be tricky in light air or high- performance boats as you must avoid the windshadow of the windward","terms":["jibe","bill","gladstone","rival","over","they","attack","north"],"links":[{"doc":"upwind_1v1_guide_v1.json","weight":69},{"doc":"kb_northu_One-on-One-post.json","weight":69},{"doc":"kb_northu_MRM-2018-January-6-2020.json","weight":48}]},"kb_northu_One-on-One-post.json":{"title":"kb northu One-on-One-post","short":"© Bill Gladstone, North U. Bill.Gladstone@NorthU.com Summary: So, for a short hitch to the layline a Delayed Tack pays big dividends. For a longer hitch the Lee- Bow Tack would be ","terms":["tack","layline","boat","rival","bill","gladstone","would","this"],"links":[{"doc":"upwind_1v1_guide_v1.json","weight":176},{"doc":"kb_northu_One-on-One-DOWNWIND.json","weight":69},{"doc":"kb_northu_Puff-Response-Heavy.json","weight":49}]},"kb_northu_pre-start-dos-and-donts.json":{"title":"kb northu pre-start-dos-and-donts","short":"northu.com p. 5 of 5 Final Approach – Leader DO • Lead from Low in the starting area • Skipper look aft at Pusher’s bow at all times! • Stay in phase with Pusher’s Ups and Downs, e","terms":["blue","tack","yellow","close","leader","when","gybe","right"],"links":[{"doc":"upwind_1v1_guide_v1.json","weight":24},{"doc":"kb_northu_One-on-One-post.json","weight":24},{"doc":"kb_northu_MatchRacingPlaybook.json","weight":17}]},"kb_northu_Puff-Response-Heavy.json":{"title":"kb northu Puff-Response-Heavy","short":"© Bill Gladstone, North U. Bill.Gladstone@NorthU.com likely be a combination of both trim and feathering. Feathering alone will not be fast or sufficient in most conditions. Why us","terms":["response","puff","wind","trim","heavy","bill","gladstone","angle"],"links":[{"doc":"kb_northu_One-on-One-post.json","weight":49},{"doc":"upwind_1v1_guide_v1.json","weight":43},{"doc":"kb_northu_north-u-trim-simulator-user-guide.json","weight":35}]},"kb_teory_1_Teoria_plavania_pod_parusami.json":{"title":"kb teory 1 Teoria plavania pod parusami","short":"Можно принять за правило, что скорость Ук вымпель­ ного ветра в верхней части паруса больше, а направление полнее, чем в нижней его части. Таким образом, при лег­ ких ветрах, когда","terms":["ветра","яхты","скорость","паруса","скорости","можно","будет","парусов"],"links":[{"doc":"marchaj_aero_hydro_index_v1.json","weight":95},{"doc":"abc_cruising_basics_part1.json","weight":57},{"doc":"kb_teory_iskusstvo_plavanja_pod_parusami.json","weight":50}]},"kb_teory_BritNavDic3_1.json":{"title":"kb teory BritNavDic3 1","short":"mlzici] Dera) / 12 my aye ld genre: Qe Chrroiece TE a ois, s Ss bed = LN: a — «PyccKUN AXTeHHbIN LIEHTp» MockBa, BOPOHUOBCKNe NpyAbl, OM 7. +7 (916) 229-63-47 (©) +7 (916) 229-63-4","terms":["betpa","bonh","bbicota","mope","betep","gale","betpy","nehbi"],"links":[{"doc":"marine_glossary_ru_en.json","weight":12}]},"kb_teory_iskusstvo_plavanja_pod_parusami.json":{"title":"kb teory iskusstvo plavanja pod parusami","short":"Яа а/иол* $ото грот слишком сильно затянут по задней шкаторине. Нижняя лата имеет почти то же направление что и осевая линия судна. Задняя шкаторина генуи должна быть также паралле","terms":["можно","чтобы","ветер","если","будет","слишком","паруса","более"],"links":[{"doc":"kb_teory_nastroika_yacht_Томас_Дрейер_Thomas_Dreyer.json","weight":87},{"doc":"abc_cruising_basics_part1.json","weight":73},{"doc":"elvstrom_technique_index_v1.json","weight":64}]},"kb_teory_Kniga2020_2018-02-15.json":{"title":"kb teory Kniga2020 2018-02-15","short":"Ответ 2 Да. Если яхта разумно полагала, что стартовала правильно, и не была оповещена об обратном способом, предписанным правилом 29.1, а затем была отмечена в результатах как OCS,","terms":["яхта","правило","была","правила","комитет","гонке","права","право"],"links":[{"doc":"kb_teory_Kniga_sluchaev_WS_2021-2024.json","weight":152},{"doc":"ws_casebook_index_v1.json","weight":111},{"doc":"vfps_official_forms_album.json","weight":96}]},"kb_teory_Kniga_sluchaev_WS_2021-2024.json":{"title":"kb teory Kniga sluchaev WS 2021-2024","short":"образом должны располагаться рулевой и члены экипажа, и в отсутствие преднамеренного злоупотребления их положением не происходит нарушения правила 2. GBR 1993/2 СЛУЧАЙ 75 Определен","terms":["правило","яхта","гонке","правила","яхты","случай","если","правилу"],"links":[{"doc":"kb_teory_Kniga2020_2018-02-15.json","weight":152},{"doc":"ws_casebook_index_v1.json","weight":86},{"doc":"vfps_official_forms_album.json","weight":80}]},"kb_teory_nastroika_yacht_Томас_Дрейер_Thomas_Dreyer.json":{"title":"kb teory nastroika yacht Томас Дрейер Thomas Dreyer","short":"Томас Дрейер «Настройка яхт» (RUBIN и MICRO MAGIC) 36 В тексте использованы следующие сокращения: ММ – яхта Micro Magic ДП – диаметральная плоскость ЦБС – центр бокового сопротивле","terms":["стаксель","грота","стакселя","если","слишком","шкота","гика","грот"],"links":[{"doc":"kb_teory_iskusstvo_plavanja_pod_parusami.json","weight":87},{"doc":"abc_cruising_basics_part1.json","weight":61},{"doc":"elvstrom_technique_index_v1.json","weight":30}]},"manifest.json":{"title":"manifest","short":"ws_team_racing_callbook_2025.json ws_rule42_interpretations.json ws_rule42_420_guide.json ws_rule42_29er_guide.json ws_offshore_special_regs_2026.json ws_match_racing_callbook_2025","terms":["ws_team_racing_callbook_2025","ws_rule42_interpretations","ws_rule42_420_guide","ws_rule42_29er_guide","ws_offshore_special_regs_2026","ws_match_racing_callbook_2025","sailing_math_and_polars_v5","meteo_wind_analytics_2026"],"links":[{"doc":"kb_inventory_scan.json","weight":9}]},"marchaj_aero_hydro_index_v1.json":{"title":"marchaj aero hydro index v1","short":"Несение спинакера сводится к нахождению опти­ мального положения фалового, галсового и шкотового углов. Последние меняются ролями при поворотах фор­ девинд. Желательное расстояние ","terms":["яхты","паруса","силы","сила","угол","будет","если","сопротивление"],"links":[{"doc":"kb_teory_1_Teoria_plavania_pod_parusami.json","weight":95},{"doc":"ws_rule42_interpretations.json","weight":44},{"doc":"ws_casebook_index_v1.json","weight":41}]},"marine_glossary_ru_en.json":{"title":"marine glossary ru en","short":"Крупное волнение Very rough 4.0-6.0 Значительное волнение Rough 2.5-4.0 Умеренное волнение Moderate 1.25-2.5 Лёгкое волнение Slight 0.5-1.25 Слабое волнение Smooth wavelets 0.1-0.5","terms":["kypc","betep","napyca","avia","704ku","touka","волнение","breeze"],"links":[{"doc":"kb_teory_BritNavDic3_1.json","weight":12}]},"match_playbook_4ed_v1.json":{"title":"match playbook 4ed v1","short":"Penalty Kill Continuous Up/Down No-Spinnaker (1:30) Race Downwind (<=2 LOA) Windward Mark Approach (8-10 LOA) Living to Windward Slam Dunk / Tack & Pin (2s) Lee-Bow Drill (20s) Con","terms":["work","dial","windward","penalty","mark","spinnaker","downwind","tack"],"links":[{"doc":"kb_northu_MatchRacingPlaybook.json","weight":17},{"doc":"kb_northu_pre-start-dos-and-donts.json","weight":8},{"doc":"upwind_1v1_guide_v1.json","weight":2}]},"match_racing_guide_v1.json":{"title":"match racing guide v1","short":"Penalty Killing Area Зона сброса штрафа penalty_killing Upwind & Downwind Legs Лавировка и полные курсы upwind_downwind Prestart Предстарт prestart Boat Speed Скорость лодки boat_s","terms":["prestart","boat","запасные","2018","penalty","killing","area","зона"],"links":[{"doc":"kb_northu_One-on-One-DOWNWIND.json","weight":3},{"doc":"upwind_1v1_guide_v1.json","weight":2},{"doc":"orc_rating_systems_2026.json","weight":2}]},"meteo_wind_analytics_2026.json":{"title":"meteo wind analytics 2026","short":"Current Delta Gain/Loss vs Fleet (VMC) Cross Margin (m & LOA) Overstand Distance Distance to Layline (DTLay) Foil Ride Height / Cant Forestay Load Optimal Heel & Pitch RMS Rudder A","terms":["angle","delta","loss","distance","wind","shift","tack","line"],"links":[{"doc":"kb_northu_Puff-Response-Heavy.json","weight":5},{"doc":"upwind_1v1_guide_v1.json","weight":4},{"doc":"kb_northu_One-on-One-post.json","weight":4}]},"minsport_vfps_program_642.json":{"title":"minsport vfps program 642","short":"ПРИЛОЖЕНИЕ Л№ 2 Перечень мероприятий к программе «Развитие парусного спорта в Российской Федерации до 2020 года» Совершенствование Наличие современной нормативного обеспечения норм","terms":["спорта","парусного","развития","парусному","подготовки","спорту","программы","мероприятий"],"links":[{"doc":"vfps_athlete_transfers_reg.json","weight":52},{"doc":"minsport_vrvs_inclusion.json","weight":39},{"doc":"vfps_accreditation_reg.json","weight":35}]},"minsport_vrvs_inclusion.json":{"title":"minsport vrvs inclusion","short":"ш. 1\\. ых 6. количество проведенных в Российской Федерации спортивных соревнований, 7. перспективы развития вида спорта. копии протоколов всероссийских спортивных соревнований, а д","terms":["спорта","вида","спортивных","федерации","документов","российской","соревнований","общероссийской"],"links":[{"doc":"minsport_vfps_program_642.json","weight":39},{"doc":"vfps_membership_reg.json","weight":31},{"doc":"vfps_athlete_transfers_reg.json","weight":30}]},"orc_ims_2025_rules.json":{"title":"orc ims 2025 rules","short":"42 Аббревиатуры обмерных величин парусов до и после 01.01.2016 года. Старая Новая Величина аббревиатура |аббревиатура Грот Ширина грота на 1/4 высоты МС!, МО\\ Средняя ширина грота ","terms":["ширина","длина","быть","шкаторины","переднего","бизань","мачты","грота"],"links":[{"doc":"orc_ims_2026_rules.json","weight":259},{"doc":"kb_merilki_Meas_cert_F5-M_22.json","weight":55},{"doc":"vfps_official_forms_album.json","weight":34}]},"orc_ims_2026_rules.json":{"title":"orc ims 2026 rules","short":"42 Аббревиатуры обмерных величин парусов до и после 01.01.2016 года. Старая Новая Величина аббревиатура |аббревиатура Грот Ширина грота на 1/4 высоты МС!, МО\\ Средняя ширина грота ","terms":["ширина","длина","быть","шкаторины","переднего","бизань","мачты","грота"],"links":[{"doc":"orc_ims_2025_rules.json","weight":259},{"doc":"kb_merilki_Meas_cert_F5-M_22.json","weight":55},{"doc":"kb_merilki_Meas_cert_F5-10_22.json","weight":28}]},"orc_rating_systems_2026.json":{"title":"orc rating systems 2026","short":"‹ < — 551 [Ф [а @) НЫ = = Н ›= © ©. И = © Н 5 < [Ф Список обозначений АА АРН В1ГВ! ВТЕ СГ С1 СМ ОА РО5РМ Р5Р5 ВА ЕЕ СРН МНВ! 1М 1М5Т, 1Р5 15МО-4 Р1РА КА 90 ЕМ ЕМС 51 УССО УССМ Попр","terms":["2025","время","2026","времени","дистанции","зрасе","поправка","гандикапа"],"links":[{"doc":"kb_teory_1_Teoria_plavania_pod_parusami.json","weight":17},{"doc":"abc_cruising_basics_part1.json","weight":17},{"doc":"good_seamanship_anchoring.json","weight":16}]},"prestart_guide_v1.json":{"title":"prestart guide v1","short":"Сходить со стартовой линии одновременно; не стартовать на одном галсе, кроме позиции наветреннее с чистым зазором или плотного зажима Вести из низкой зоны, постоянно смотреть на но","terms":["blue","идти","после","yellow","линии","hook","вниз","наветреннее"],"links":[{"doc":"kb_northu_pre-start-dos-and-donts.json","weight":15},{"doc":"upwind_trim_guide_v1.json","weight":7},{"doc":"rrs_2025_2028_complete.json","weight":7}]},"protest_prep_guide_v1.json":{"title":"protest prep guide v1","short":"ППГ-25 / RRS 2025–2028 Прил. R (чек-лист схемы и фактов для апелляции) R2.2(c) ППГ-25 / RRS 2025–2028 Пр. 64 (наказание по фактически нарушенному правилу) 64.1 ППГ-25 / RRS 2025–20","terms":["2025","2028","фактов","протест","свидетелей","заявление","члена","право"],"links":[{"doc":"vfps_judges_vk_mk_2026.json","weight":16},{"doc":"orc_rating_systems_2026.json","weight":8},{"doc":"ws_team_racing_callbook_2025.json","weight":5}]},"rc_rig_tuning_dreyer_v1.json":{"title":"rc rig tuning dreyer v1","short":"SWF = SWG при FLF = FLG и B = A; оптимум — SWF чуть меньше SWG Задняя шкаторина не должна заворачиваться на ветер; при крене 70° на полощущих парусах — уходить с воды 25-50% хорды ","terms":["ветер","вперёд","изгиб","назад","стаксель","меньше","шкаторина","слабый"],"links":[{"doc":"abc_cruising_basics_part1.json","weight":9},{"doc":"kb_teory_iskusstvo_plavanja_pod_parusami.json","weight":7},{"doc":"elvstrom_technique_index_v1.json","weight":7}]},"rrs_2025_2028_complete.json":{"title":"rrs 2025 2028 complete","short":"(5) (е) (Э возможно, увалиться на курс, составляющий более 90 градусов к направлению истинного ветра; В правило 2 добавить: «Во время гонки яхте не нужно выполнять наказание, если ","terms":["яхта","флаг","наказание","должна","после","если","линии","правило"],"links":[{"doc":"ws_casebook_index_v1.json","weight":124},{"doc":"kb_teory_Kniga2020_2018-02-15.json","weight":88},{"doc":"ws_match_racing_callbook_2025.json","weight":83}]},"Rules_Base_race_analyzer_Full.json":{"title":"Rules Base race analyzer Full","short":"прикладной инженерный регламент по Части 4 для полного набора из 19 каналов и контекстных флагов (SOG, STW, COG, HDG, VMG, TWD, TWS, TWA, AWA, AWS, gust_pct, shift_deg, heel, pitch","terms":["circ","хорошо","плохо","heel","wind_shadow","ветра","gust_pct","shift_deg"],"links":[{"doc":"BASE_SAILING_MATH_1.json","weight":33},{"doc":"BASE_SAILING_MATH.txt","weight":30},{"doc":"kb_teory_1_Teoria_plavania_pod_parusami.json","weight":25}]},"sailing_math_and_polars_v5.json":{"title":"sailing math and polars v5","short":"Математическое ядро PaRUS v5.0 (Expedition / SAP Sailing / LiveLine AR)","terms":["математическое","ядро","parus","expedition","sailing","liveline"],"links":[{"doc":"kb_northu_MRM-2018-January-6-2020.json","weight":1},{"doc":"coach_discovered_kb.json","weight":1}]},"upwind_1v1_guide_v1.json":{"title":"upwind 1v1 guide v1","short":"Удержание стороны следующего захода ветра и чистого ветра без попадания в спутную струю Число лишних оверштагов: каждый поворот без тактической цели стоит 1.5–2.5 корпуса Подветрен","terms":["tack","layline","boat","rival","bill","gladstone","this","would"],"links":[{"doc":"kb_northu_One-on-One-post.json","weight":176},{"doc":"kb_northu_One-on-One-DOWNWIND.json","weight":69},{"doc":"kb_northu_MatchRacingPlaybook.json","weight":47}]},"upwind_trim_guide_v1.json":{"title":"upwind trim guide v1","short":"Идти полнее Foot Идти круче Pinch Каннингем Cunningham Оттяжка гика Boom Vang Погон стаксель-шкота Lead Ахтерштаг Backstay Каретка Traveler Сделать профиль глубже, добавить твист и","terms":["идти","traveler","полнее","гика","каретку","foot","каннингем","cunningham"],"links":[{"doc":"prestart_guide_v1.json","weight":7},{"doc":"kb_teory_nastroika_yacht_Томас_Дрейер_Thomas_Dreyer.json","weight":7},{"doc":"abc_cruising_basics_part1.json","weight":7}]},"vfps_accreditation_reg.json":{"title":"vfps accreditation reg","short":"Приложение 1 к Положению «О порядке предоставления согласования в рамках процедуры получения региональными федерациями государственной аккредитации» Структура программы развития па","terms":["спорт","спорта","аккредитации","рфпс","программы","развития","период","вфпс"],"links":[{"doc":"minsport_vfps_program_642.json","weight":35},{"doc":"vfps_committees_reg.json","weight":30},{"doc":"vfps_membership_reg.json","weight":24}]},"vfps_athlete_transfers_reg.json":{"title":"vfps athlete transfers reg","short":"Редакция 2 от «15» декабря 2016г. 4.3. ВФПС в порядке, установленном настоящим Положением, согласовывает и ведёт учет переходов спортсменов, включенных на предстоящий спортивный се","terms":["федерации","российской","спортивной","спорту","парусному","субъекта","спортсмена","спортсмен"],"links":[{"doc":"minsport_vfps_program_642.json","weight":52},{"doc":"vfps_membership_reg.json","weight":47},{"doc":"minsport_vrvs_inclusion.json","weight":30}]},"vfps_calendar_2026.json":{"title":"vfps calendar 2026","short":"ФПС Краснодарского края МС (Календарь ВФПС) Оптимист, Зум 8, Кадет, Луч-мини, Луч-радиал, Луч, Лазер 4.7, 420, 29-й, Техно, IQF Краснодарский край, г. Геленджик 05.11.2026 29.10.20","terms":["2026","области","оптимист","лазер","челябинской","челябинская","кадет","радиал"],"links":[{"doc":"orc_rating_systems_2026.json","weight":14},{"doc":"vfps_athlete_transfers_reg.json","weight":13},{"doc":"vfps_umpires_2026.json","weight":12}]},"vfps_class_recognition.json":{"title":"vfps class recognition","short":"2.8. Факс 2.9. Сайт .10. ФИО, контакты руководителей: Контактный тел. Руководитель редседатель технического комитета Офицер класса (при наличии) — .11. Устав Ассоциации когда и кем","terms":["класса","ассоциации","вфпс","классов","статуса","ассоциация","признанной","ассоциаций"],"links":[{"doc":"vfps_measurers_reg.json","weight":83},{"doc":"vfps_athlete_transfers_reg.json","weight":27},{"doc":"vfps_insurance_rules.json","weight":25}]},"vfps_commissions_reg.json":{"title":"vfps commissions reg","short":"компетенцию входит данный вопрос согласно Уставу ВФИС. Исполком вправе направить документы комиссии на доработку. 6. Состав и порядок формирования комиссии 6.1.Создание комиссий — ","terms":["комиссии","вфис","исполкома","вфпс","своей","исполком","вправе","комиссий"],"links":[{"doc":"vfps_committees_reg.json","weight":32},{"doc":"vfps_membership_reg.json","weight":15},{"doc":"vfps_accreditation_reg.json","weight":13}]},"vfps_committees_reg.json":{"title":"vfps committees reg","short":"если эти направления не пересекаются с функциями/полномочиями членов ВФИС, делегировавших своих представителей в Комитет. 6.5.Состав комитета утверждается Исполкомом. 6.6.Любой чле","terms":["комитета","комитетов","вфис","вфпс","своей","рамках","парусного","спорта"],"links":[{"doc":"vfps_commissions_reg.json","weight":32},{"doc":"vfps_membership_reg.json","weight":31},{"doc":"vfps_accreditation_reg.json","weight":30}]},"vfps_day_skipper_22sqm.json":{"title":"vfps day skipper 22sqm","short":"#> ю мо Список литературы для подготовки яхтенных рулевых. Григорьев И.В., Лобач-Жученко Б.М. «Парусный спорт. Учебное пособие для секций парусного спорта». — М., Физкультура и спо","terms":["яхты","правила","основные","общие","понятия","яхтой","плавания","средства"],"links":[{"doc":"vfps_skipper_qualification.json","weight":72},{"doc":"ws_rule42_interpretations.json","weight":53},{"doc":"ws_casebook_index_v1.json","weight":44}]},"vfps_id_registry_guide.json":{"title":"vfps id registry guide","short":"Приложите сопутствующие документы, если они требуются по Положению о регате (например, антидопинговую декларацию — бланки по возрасту для всероссийских и международных стартов выло","terms":["вфпс","если","свой","нажмите","кабинет","заполните","федерации","разделе"],"links":[{"doc":"vfps_class_recognition.json","weight":15},{"doc":"vfps_licensing_rules.json","weight":14},{"doc":"vfps_athlete_transfers_reg.json","weight":14}]},"vfps_insurance_rules.json":{"title":"vfps insurance rules","short":"1.3.7. 1.4. г. Москва Всероссийская Федерация парусного спорта соответствии со своими календарями, согласованными и опубликованными на сайте ВФПС. Время участия в соревнованиях — н","terms":["вфпс","соревнований","случая","страхового","соответствии","страхование","страхования","своими"],"links":[{"doc":"vfps_measurers_reg.json","weight":32},{"doc":"vfps_class_recognition.json","weight":25},{"doc":"vfps_athlete_transfers_reg.json","weight":19}]},"vfps_judges_vk_mk_2026.json":{"title":"vfps judges vk mk 2026","short":"55. | СОЗЫКИН Челябинская обл., Вк 94-нг; Валерий Александрович Челябинск 08.07.2016 -01.03.2024/Пр.№6/1; 01.03.2028 56. | СОЛОХИНА Севастополь Вк 83-нг; Лилия Владимировна 29.05.2","terms":["2028","2023","2016","2024","край","2025","2029","краснодарский"],"links":[{"doc":"vfps_umpires_2026.json","weight":23},{"doc":"vfps_national_prescriptions_2025.json","weight":21},{"doc":"protest_prep_guide_v1.json","weight":16}]},"vfps_licensing_rules.json":{"title":"vfps licensing rules","short":"5.2 — Финансовые условия для аккредитованных региональных ФПС - операторов лицензирования:50% от суммы, указанной в п. 6.1. 6 — Переходные условия на 2025 год 6.1 — Физические член","terms":["вфпс","лицензии","лицензия","условия","2025","физические","лица","финансовые"],"links":[{"doc":"vfps_class_recognition.json","weight":20},{"doc":"vfps_athlete_transfers_reg.json","weight":19},{"doc":"vfps_id_registry_guide.json","weight":14}]},"vfps_measurers_reg.json":{"title":"vfps measurers reg","short":"Всероссийская федерация парусного спорта КАРТОЧКА-ПРЕДСТАВЛЕНИЕ на присвоение звания\"Меритель ВФПС класса......... 1. Общие сведения \" Фамилия Имя Отчество Дата рождения Образовани","terms":["вфпс","класса","мерителей","меритель","обмера","классов","яхты","мерителя"],"links":[{"doc":"vfps_class_recognition.json","weight":83},{"doc":"vfps_insurance_rules.json","weight":32},{"doc":"vfps_official_forms_album.json","weight":21}]},"vfps_membership_reg.json":{"title":"vfps membership reg","short":"Всероссийская федерация парусного спорта 4.3.4. Активно содействовать развитию и популяризации парусного спорта, парусного яхтинга, укреплению традиций российских яхтсменов; 4.3.5.","terms":["федерации","члены","кандидата","исполкома","членов","президиума","парусного","лица"],"links":[{"doc":"vfps_athlete_transfers_reg.json","weight":47},{"doc":"vfps_committees_reg.json","weight":31},{"doc":"minsport_vrvs_inclusion.json","weight":31}]},"vfps_multi_class_8x10_16r_ops.json":{"title":"vfps multi class 8x10 16r ops","short":"\u041f\u043e\u0432\u043e\u0440\u043e\u0442\u044b? \u041d\u0430\u0432\u044b\u043a \u043a\u0433 \u041f\u043e\u0440\u044b\u0432\u044b? A -> B -> C; \u0412\u0440\u0435\u043c\u044f. H: 8.0 \u043a\u0433 (STD) ? 10.0 \u043a\u0433 (DRY_H3). \u041f\u043e\u0432\u043e\u0440\u043e\u0442\u044b \u043a\u0433? \u041e\u0442\u043a\u0440\u0435\u043d\u0438\u0432\u0430\u043d\u0438\u0435? ? ?\u0424\u0430\u0437\u0430 \u0432\u0435\u0442\u0440\u0430 ARB 30%; \u041f\u043e\u0432\u043e\u0440\u043e\u0442\u044b RRS 62 \u041d\u0430\u0432\u044b\u043a /api/v5/pk/rrs62_card/{rid}.","terms":["4720","ilca","dry_h3","rrs62_card","course","check_drift","m1_470","m1_luch"],"links":[{"doc":"class_specs_v5.json","weight":2},{"doc":"kb_northu_north_u-How_to_Prepare_a_Protest_and_a_Defense-v2.json","weight":1},{"doc":"kb_northu_MatchRacingPlaybook.json","weight":1}]},"vfps_national_prescriptions_2025.json":{"title":"vfps national prescriptions 2025","short":"35. | Самойленко Дмитрий Валерьевич 1 Владивосток 36. | Сидоров Петр Николаевич ССВК Нижегородская обл., Сокольское 37. | Суслова Татьяна Александровна 2 Москва 38. | Токарева Ольг","terms":["ссвк","вфпс","москва","екатеринбург","владимирович","ампайр","краснодарский","край"],"links":[{"doc":"vfps_umpires_2026.json","weight":76},{"doc":"vfps_judges_vk_mk_2026.json","weight":21},{"doc":"vfps_measurers_reg.json","weight":17}]},"vfps_official_forms_album.json":{"title":"vfps official forms album","short":"80 Седьмое 7 За каждое Добавить по 1 очку следующее место А5$ ° ОЧКИ ЗА ГОНКУ, НАЗНАЧАЕМЫЕ ГОНОЧНЫМ КОМИТЕТОМ А5.1 БЕсли яхта не стартовала, не прошла дистанцию или не финишировала","terms":["если","быть","комитет","соревновании","правила","гонки","правило","организация"],"links":[{"doc":"ws_casebook_index_v1.json","weight":97},{"doc":"kb_teory_Kniga2020_2018-02-15.json","weight":96},{"doc":"ws_wingfoil_appendix_wf_2025.json","weight":85}]},"vfps_online_registration_guide.json":{"title":"vfps online registration guide","short":"Календарь соревнований 10. 11. умистиЬ Восенние СТарты Кадет Гп+жи Фипта лазер радивл нОдарСвуМй #ай, Г АмаПуе лота Акваторма: Асавлтосеа +р Нажав «подробнее» вы перейдете на стран","terms":["регистрации","соревнований","нажмите","также","вфпс","календарь","классе","кнопку"],"links":[{"doc":"vfps_insurance_rules.json","weight":13},{"doc":"vfps_id_registry_guide.json","weight":11},{"doc":"vfps_rusada_antidoping.json","weight":7}]},"vfps_rusada_antidoping.json":{"title":"vfps rusada antidoping","short":"Интеграции РУСАДА Синхронизировать сертификаты с РУСАДА Сертификат действует РУСАПЁ до: 31.12.2026 Сертификат: Скачать сертификат Для чего это нужно: Федерация парусного спорта пос","terms":["русада","спортсмена","интеграции","сертификат","профиль","появившемся","нажмите","пароль"],"links":[{"doc":"vfps_athlete_transfers_reg.json","weight":12},{"doc":"vfps_id_registry_guide.json","weight":10},{"doc":"vfps_accreditation_reg.json","weight":9}]},"vfps_skipper_qualification.json":{"title":"vfps skipper qualification","short":"от ©о — Мордвинов Б.Г. Справочник по малотоннажному судостроению. — Л.: 1987. — 576 с., ил. Гладстоун Б. Настройка гоночной яхты. — М.: Аякс-пресс, 2009. — 216 с. Ларин Ю.А. Спорти","terms":["яхты","плавания","помощи","использование","яхтой","эксплуатации","действия","экипажа"],"links":[{"doc":"vfps_day_skipper_22sqm.json","weight":72},{"doc":"ws_rule42_interpretations.json","weight":36},{"doc":"ws_casebook_index_v1.json","weight":29}]},"vfps_umpires_2026.json":{"title":"vfps umpires 2026","short":"Екатеринбург 1 Ампайр-ассистент Фролов Вячеслав Владимирович С-Петербург 1 Ампайр-ассистент Федорова Наталья Борисовна Калининград 2 Ампайр-ассистент Токарева Ольга Игоревна Москва","terms":["ампайр","ссвк","ассистент","москва","россии","екатеринбург","владимирович","краснодарский"],"links":[{"doc":"vfps_national_prescriptions_2025.json","weight":76},{"doc":"vfps_judges_vk_mk_2026.json","weight":23},{"doc":"vfps_calendar_2026.json","weight":12}]},"ws_casebook_index_v1.json":{"title":"ws casebook index v1","short":"Когда после общего отзыва яхта узнаёт, видя показанный гоночным комитетом свой номер на парусе, что она дисквалифицирована гоночным комитетом по второму предложению правила 30.4, н","terms":["яхта","если","определения","яхты","чисто","правила","правило","когда"],"links":[{"doc":"rrs_2025_2028_complete.json","weight":124},{"doc":"ws_wingfoil_appendix_wf_2025.json","weight":116},{"doc":"kb_teory_Kniga2020_2018-02-15.json","weight":111}]},"ws_match_racing_callbook_2025.json":{"title":"ws match racing callbook 2025","short":"Решение МВ 12 Правило 70.1 Апелляции и запросы в национальную организацию Правило Сб.6 Решения протестового комитета Правило С9.1 Требования об исправлении результата или повторном","terms":["правило","синяя","знака","место","наказание","правилу","решение","право"],"links":[{"doc":"ws_wingfoil_appendix_wf_2025.json","weight":100},{"doc":"rrs_2025_2028_complete.json","weight":83},{"doc":"ws_casebook_index_v1.json","weight":76}]},"ws_offshore_special_regs_2026.json":{"title":"ws offshore special regs 2026","short":"СПЕЦИАЛЬНЫЕ ПРАВИЛА \\/МОВКЕР 5АШМС Рис 2. Шесть ступеней подъёма человека из воды при малочисленном экипаже Ветер Воспроизводится с любезного разрешения П5 5айтда 74 СПЕЦИАЛЬНЫЕ ПР","terms":["если","пострадавшего","пострадавший","строп","якорь","остановка","может","якоря"],"links":[{"doc":"ws_rule42_interpretations.json","weight":26},{"doc":"elvstrom_technique_index_v1.json","weight":20},{"doc":"ws_wingfoil_appendix_wf_2025.json","weight":18}]},"ws_rule42_29er_guide.json":{"title":"ws rule42 29er guide","short":"регт!кеа 1# 1 15 с1еаг +Леу аге Бе!прв йопе {0 ге1еасе {Пе БаНкеп5. 5ее 5ТАВТ5 5есПоп Рог регт!{еа апа ргоЫ!6неа асПопб5. случае неудачной попытки. Такие действия разрешены до тех ","terms":["действия","ритр","яхту","ветра","латы","запрещенные","чтобы","разрешенные"],"links":[{"doc":"ws_rule42_420_guide.json","weight":55},{"doc":"ws_rule42_interpretations.json","weight":28},{"doc":"abc_cruising_basics_part1.json","weight":27}]},"ws_rule42_420_guide.json":{"title":"ws rule42 420 guide","short":"Кететрбег, *пе тоге 1трогкап{ &Ле емеп, {Пе МеЛег +Пе гаПо о? |ийве5 То сотре!!ог5, 50 усиг 5аЙтпв теспт!дие уу Бе ипаег 5сгиНпу \\уПеп 16 геаПу таКегс. 4. Помните, чем крупнее соре","terms":["действия","ветра","яхты","ритр","ромр","яхта","движения","когда"],"links":[{"doc":"ws_rule42_interpretations.json","weight":64},{"doc":"ws_rule42_29er_guide.json","weight":55},{"doc":"kb_teory_1_Teoria_plavania_pod_parusami.json","weight":38}]},"ws_rule42_interpretations.json":{"title":"ws rule42 interpretations","short":"(1) для начала сёрфинга или глиссирования каждый парус разрешается подобрать только один раз на каждой волне или при каждом порыве ветра, или (2) для начала фойлинга каждый парус р","terms":["яхты","паруса","движения","правилом","яхта","если","действия","разрешается"],"links":[{"doc":"ws_rule42_420_guide.json","weight":64},{"doc":"vfps_official_forms_album.json","weight":64},{"doc":"ws_casebook_index_v1.json","weight":59}]},"ws_team_racing_callbook_2025.json":{"title":"ws team racing callbook 2025","short":"Ошибка в номере протестуемой яхты не делает протест недействительным; протест после подсказки партнёра недействителен. Оправка на финише завершается при выходе на курс после второг","terms":["после","если","курс","протест","только","яхта","курса","связанность"],"links":[{"doc":"ws_rule42_interpretations.json","weight":12},{"doc":"rrs_2025_2028_complete.json","weight":12},{"doc":"kb_teory_Kniga_sluchaev_WS_2021-2024.json","weight":9}]},"ws_wingfoil_appendix_wf_2025.json":{"title":"ws wingfoil appendix wf 2025","short":"\\УЕ9 ИЗМЕНЕНИЯ В ПРИЛОЖЕНИИ С Приложение С заменено на: Приложение С — Обозначения С1 Каждый вингфойл должен быть обозначен как указано ниже: (а) (5) (©) Каждому спортсмену должна ","terms":["правило","вингфойл","если","должен","заменено","когда","право","быть"],"links":[{"doc":"ws_casebook_index_v1.json","weight":116},{"doc":"ws_match_racing_callbook_2025.json","weight":100},{"doc":"vfps_official_forms_album.json","weight":85}]}};
(function () {
  var COLS19 = [
    "avg_sog", "max_sog", "avg_vmg", "avg_heel", "heel_std",
    "avg_rudder", "tacks_count", "avg_tack_loss_m",
    "avg_hr", "max_hr", "avg_power_w", "stamina_end_pct",
    "pumping_count", "sail_camber_pct", "sail_twist_deg",
    "clean_balance_m", "hull_m", "technique_m", "tactics_m"
  ];
  var HINTS19 = {
    avg_sog: "Средний ход по грунту (уз)", max_sog: "Пик хода на порыве (уз)",
    avg_vmg: "Полезная скорость на ветер (уз)", avg_heel: "Средний угол крена (°)",
    heel_std: "Раскачка крена (норма <= 2.0°)", avg_rudder: "Рабочий угол руля (норма 2–4°)",
    tacks_count: "Число оверштагов за гонку", avg_tack_loss_m: "Потеря за 1 оверштаг (м)",
    avg_hr: "Средний пульс [model_estimated]", max_hr: "Пиковый пульс [model_estimated]",
    avg_power_w: "Средняя мощность откренивания (Вт)", stamina_end_pct: "Остаток выносливости на финише (%)",
    pumping_count: "Эпизоды пампинга (контроль ППГ 42)", sail_camber_pct: "Глубина пуза грота (%)",
    sail_twist_deg: "Открытие твиста шкаторины (°)", clean_balance_m: "Итоговый чистый баланс (м)",
    hull_m: "Вклад корпуса и настройки (м)", technique_m: "Вклад техники и руления (м)",
    tactics_m: "Вклад тактики и выбора пути (м)"
  };
  function mkEl(tag, css, text) {
    var el = document.createElement(tag);
    if (css) el.style.cssText = css;
    if (text != null) el.textContent = text;
    return el;
  }
  function coachName() {
    var u = window.currentCoachProfile || window.currentUser || {};
    return u.full_name || u.name || localStorage.getItem("parus_coach_name") || "Кабинет тренера";
  }
  function cellVal(it, k) {
    var comp = (it.clean_balance && it.clean_balance.components_m) || {};
    if (k === "clean_balance_m") return it.clean_balance ? it.clean_balance.clean_balance_m : null;
    if (comp[k] != null) return comp[k];
    return it[k] != null ? it[k] : null;
  }
  function buildTopBar(curSail, tab) {
    var bar = mkEl("div", "display:flex;justify-content:space-between;align-items:center;gap:6px;padding:6px 8px;background:#070c16;border:1px solid #334155;border-radius:6px;margin-bottom:8px;flex-wrap:wrap");
    var left = mkEl("div", "display:flex;gap:6px;align-items:center");
    left.appendChild(mkEl("b", "color:#7dd3fc", coachName()));
    var bSpeed = mkEl("button", null, "Скорость, настройка и техника");
    bSpeed.type = "button";
    bSpeed.className = "btn btn-xs " + (tab === "speed" ? "btn-primary" : "btn-secondary");
    bSpeed.onclick = function () { window.openCoachFullDeskV7(curSail, "speed"); };
    left.appendChild(bSpeed);
    var bTac = mkEl("button", null, "ТАКТИКА");
    bTac.type = "button";
    bTac.className = "btn btn-xs " + (tab === "tactics" ? "btn-primary" : "btn-secondary");
    bTac.onclick = function () { window.openTacticsBranchView(curSail); };
    var bBoard = mkEl("button", null, "Доска");
    bBoard.type = "button";
    bBoard.className = "btn btn-xs btn-secondary";
    bBoard.onclick = function () { window.toggleMagneticBoard("coach"); };
    var bCycle = mkEl("button", null, "\u041f\u0440\u043e\u0433\u043d\u0430\u0442\u044c \u0446\u0438\u043a\u043b \u0434\u0435\u0431\u0440\u0438\u0444 \u2192 \u043d\u0430\u0432\u044b\u043a\u0438");
    bCycle.type = "button"; bCycle.className = "btn btn-xs btn-success";
    bCycle.onclick = async function () {
      bCycle.disabled = true;
      await fetch("/api/v5/trener_docs/apply_debrief_batch_10", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      window.openCoachFullDeskV7(curSail, "speed");
    };
    bar.append(left, bCycle, bTac, bBoard);
    return bar;
  }
  window.openCoachFullDeskV7 = async function (sail, subTab) {
    var body = document.getElementById("v5-modal-body");
    if (!body) return;
    if (subTab === "tactics") return window.openTacticsBranchView(sail || "");
    var defSails = ["RUS 101","RUS 102","RUS 103","RUS 104","RUS 105","RUS 106","RUS 107","RUS 108","RUS 109","RUS 110"];
    var data = await fetch("/api/v5/trener_docs/engineering_debrief_from_db?era=full_computed").then(function (r) { return r.json(); }).catch(function () { return {}; });
    var items = Array.isArray(data.items) ? data.items : [];
    if (!items.length) {
      var parts = await Promise.all(defSails.map(function (sn) { return fetch("/api/v5/trener_docs/engineering_debrief_from_db?era=full_computed&sail_number=" + encodeURIComponent(sn)).then(function (r) { return r.json(); }).catch(function () { return {}; }); }));
      parts.forEach(function (d) { if (Array.isArray(d.items)) items = items.concat(d.items); });
    }
    var sails = defSails.slice();
    items.forEach(function (it) { if (it.sail_number && sails.indexOf(it.sail_number) === -1) sails.push(it.sail_number); });
    var curSail = sail || sails[0] || "RUS 101";
    var mine = items.filter(function (it) { return !curSail || it.sail_number === curSail; });
    body.innerHTML = "";
    body.appendChild(buildTopBar(curSail, "speed"));
    var grid = mkEl("div", "display:flex;gap:8px;align-items:flex-start");
    var roster = mkEl("div", "width:190px;flex:0 0 190px;background:#0b1220;border:1px solid #334155;border-radius:6px;padding:6px;max-height:460px;overflow-y:auto");
    sails.forEach(function (sn) {
      var ath = (items.find(function (x) { return x.sail_number === sn; }) || {}).athlete_name || "";
      var row = mkEl("div", "padding:5px 6px;margin-bottom:3px;border-radius:4px;cursor:pointer;font-size:12px;background:" + (sn === curSail ? "#1e3a8a" : "#0f172a"));
      row.append(mkEl("b", null, sn + " "), document.createTextNode(ath));
      row.onclick = function () { window.openCoachFullDeskV7(sn, "speed"); };
      roster.appendChild(row);
    });
    var tblWrap = mkEl("div", "flex:1;min-width:0;overflow-x:auto;border:1px solid #334155;border-radius:6px;background:#0f172a");
    var tbl = mkEl("table", "border-collapse:collapse;font-size:12px;color:#e2e8f0;width:max-content");
    var thead = document.createElement("thead"), htr = document.createElement("tr");
    htr.appendChild(mkEl("th", "position:sticky;left:0;background:#070c16;padding:5px 6px", "Гонка"));
    COLS19.forEach(function (k) { htr.appendChild(mkEl("th", "padding:5px 6px;background:#070c16", k)); });
    htr.appendChild(mkEl("th", "padding:5px 8px;background:#070c16", "Полный разбор (19) и кадр доски"));
    thead.appendChild(htr);
    var tbody = document.createElement("tbody");
    mine.forEach(function (it, idx) {
      var tr = document.createElement("tr");
      var dq = (it.meta && it.meta.dq_score != null) ? it.meta.dq_score : 1;
      tr.appendChild(mkEl("td", "position:sticky;left:0;background:#0b1220;padding:4px 6px;border-right:1px solid #334155;white-space:nowrap", "R" + (it.race_num || (idx + 1)) + " · dq " + dq));
      COLS19.forEach(function (k) {
        var v = cellVal(it, k);
        tr.appendChild(mkEl("td", "padding:4px 6px;border-bottom:1px solid #1e293b;white-space:nowrap", v != null ? String(v) : "—"));
      });
      var noteTd = mkEl("td", "min-width:270px;padding:4px 8px;border-bottom:1px solid #1e293b;font-size:11px");
      var cbVal = cellVal(it, "clean_balance_m");
      noteTd.appendChild(document.createTextNode("Баланс: " + (cbVal != null ? cbVal : 0) + " м · Кадр К" + ((idx % 8) + 1) + " "));
      var det = document.createElement("details"), sum = mkEl("summary", "cursor:pointer;color:#7dd3fc", "Развернуть все 19");
      var list = mkEl("div", "margin-top:4px;color:#cbd5e1");
      COLS19.forEach(function (k, j) {
        var v = cellVal(it, k);
        list.appendChild(mkEl("div", null, (j + 1) + ". " + k + " = " + (v != null ? v : "—") + " — " + HINTS19[k]));
      });
      det.append(sum, list);
      noteTd.appendChild(det);
      tr.appendChild(noteTd);
      tbody.appendChild(tr);
    });
    tbl.append(thead, tbody);
    tblWrap.appendChild(tbl);
    grid.append(roster, tblWrap);
    body.appendChild(grid);
    var hBox = mkEl("div", "margin-top:8px;padding:8px;background:#0b1220;border:1px solid #334155;border-radius:6px;font-size:12px;color:#e2e8f0");
    var bSel = document.createElement("select");
    [["hour", "\u041f\u043e \u0447\u0430\u0441\u0430\u043c"], ["day", "\u041f\u043e \u0434\u043d\u044f\u043c"], ["month", "\u041f\u043e \u043f\u0435\u0440\u0438\u043e\u0434\u0430\u043c"]].forEach(function (x) { bSel.add(new Option(x[1], x[0], x[0] === "day", x[0] === "day")); });
    var hOut = mkEl("div", "margin-top:6px;color:#7dd3fc", "...");
    function loadSkillH() {
      fetch("/api/v5/trener_docs/athlete_skill_history?sail_number=" + encodeURIComponent(curSail) + "&bucket=" + encodeURIComponent(bSel.value))
        .then(function (r) { return r.json(); })
        .then(function (hd) { var SK = {hike_efficiency:"\u041e\u0442\u043a\u0440\u0435\u043d\u0438\u0432\u0430\u043d\u0438\u0435?",tack_precision:"\u041f\u043e\u0440\u044b\u0432\u044b?",gust_trim:"\u041d\u0430\u0432\u044b\u043a",wind_phase_iq:"\u043a\u0433? \u041d\u0430\u0432\u044b\u043a",fatigue_resistance:"\u041e\u0442\u043a\u0440\u0435\u043d\u0438\u0432\u0430\u043d\u0438\u0435?"};
var sk = hd.skills || {}, pr = hd.profile || {}, per = hd.periods || {};
var badges = Object.keys(SK).map(function (k) { return "<span style=\"padding:3px 7px;background:#0f172a;border:1px solid #334155;border-radius:4px\">" + SK[k] + ": <b>" + (sk[k] != null ? Number(sk[k]).toFixed(2) : "-") + "</b></span>"; }).join(" ");
var trs = [];
Object.keys(per).sort().reverse().forEach(function (pk) {
  (per[pk] || []).forEach(function (ev) {
    var dl = ev.deltas || {};
    Object.keys(dl).forEach(function (dk) { trs.push("<tr><td style=\"padding:4px 8px;border-top:1px solid #1e293b\">" + (ev.ts || pk) + "</td><td style=\"padding:4px 8px;border-top:1px solid #1e293b\">" + (SK[dk] || dk) + "</td><td style=\"padding:4px 8px;border-top:1px solid #1e293b;color:#4ade80\">" + dl[dk] + "</td></tr>"); });
  });
});
var lastR = mine[0] || {};
var raceInfo = lastR.avg_vmg != null ? ("R" + (lastR.race_num || 1) + " ? VMG " + lastR.avg_vmg + " ? SOG " + lastR.avg_sog) : "-";
hOut.innerHTML = "<div style=\"margin-bottom:6px\"><b>" + curSail + "</b> ? " + (pr.weight_kg != null ? pr.weight_kg : "-") + " \u043a\u0433 ? " + (pr.trait || "") + " ? " + raceInfo + "</div><div style=\"display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px\">" + badges + "</div>" + (trs.length ? "<table style=\"width:100%;border-collapse:collapse;font-size:12px\"><thead><tr><th style=\"text-align:left;padding:4px 8px\">\u0412\u0440\u0435\u043c\u044f</th><th style=\"text-align:left;padding:4px 8px\">\u0412\u0440\u0435\u043c\u044f</th><th style=\"text-align:left;padding:4px 8px\">\u041f\u043e\u0432\u043e\u0440\u043e\u0442\u044b ? \u041d\u0430\u0432\u044b\u043a \u041f\u043e\u0440\u044b\u0432\u044b?</th></tr></thead><tbody>" + trs.join("") + "</tbody></table>" : "<div>-</div>"); });
    }
    bSel.onchange = loadSkillH; hBox.append(bSel, hOut); body.appendChild(hBox); loadSkillH();
  };
  window.openTacticsBranchView = async function (sail, modFilter, polFilter) {
    var body = document.getElementById("v5-modal-body");
    if (!body) return;
    var data = await fetch("/api/v5/trener_docs/engineering_debrief_from_db?era=full_computed").then(function (r) { return r.json(); }).catch(function () { return {}; });
    var items = Array.isArray(data.items) ? data.items : [];
    var sails = [];
    items.forEach(function (it) { if (it.sail_number && sails.indexOf(it.sail_number) === -1) sails.push(it.sail_number); });
    var curSail = sail || sails[0] || "RUS 101";
    var item = items.find(function (it) { return it.sail_number === curSail; }) || items[0] || {};
    var mode = window.__parusTacticsMode || "coach";
    var curMod = modFilter || "";
    var curPol = polFilter || "";
    body.innerHTML = "";
    body.appendChild(buildTopBar(curSail, "tactics"));

    var ctrl = mkEl("div", "display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:8px");
    var sel = document.createElement("select");
    sel.id = "tac-sail-sel"; sel.className = "dark-input"; sel.style.cssText = "height:24px;font-size:11px";
    sails.forEach(function (sn) { sel.add(new Option(sn, sn, sn === curSail, sn === curSail)); });
    sel.onchange = function () { window.openTacticsBranchView(sel.value, curMod, curPol); };

    var modSel = document.createElement("select");
    modSel.id = "tac-mod-sel"; modSel.className = "dark-input"; modSel.style.cssText = "height:24px;font-size:11px";
    ["", "start", "shifts", "laylines", "upwind_downwind", "marks_gates", "finish", "team_match"].forEach(function (m) {
      modSel.add(new Option(m || "Все модули (7)", m, m === curMod, m === curMod));
    });
    modSel.onchange = function () { window.openTacticsBranchView(curSail, modSel.value, curPol); };

    var polSel = document.createElement("select");
    polSel.id = "tac-pol-sel"; polSel.className = "dark-input"; polSel.style.cssText = "height:24px;font-size:11px";
    [["", "Все знаки"], ["good", "good (+)"], ["risk", "risk (-)"]].forEach(function (pair) {
      polSel.add(new Option(pair[1], pair[0], pair[0] === curPol, pair[0] === curPol));
    });
    polSel.onchange = function () { window.openTacticsBranchView(curSail, curMod, polSel.value); };

    var bCoach = mkEl("button", null, "Тренер");
    bCoach.type = "button"; bCoach.className = "btn btn-xs " + (mode === "coach" ? "btn-primary" : "btn-secondary");
    bCoach.onclick = function () { window.__parusTacticsMode = "coach"; window.openTacticsBranchView(curSail, curMod, curPol); };
    var bKid = mkEl("button", null, "Детский экран");
    bKid.type = "button"; bKid.className = "btn btn-xs " + (mode === "kid" ? "btn-primary" : "btn-secondary");
    bKid.onclick = function () { window.__parusTacticsMode = "kid"; window.openTacticsBranchView(curSail, curMod, curPol); };
    ctrl.append(sel, modSel, polSel, bCoach, bKid);
    body.appendChild(ctrl);

    body.insertAdjacentHTML("beforeend", window.renderCleanBalanceBars(item.clean_balance, mode));

    var rawEps = Array.isArray(item.tactical_episodes) ? item.tactical_episodes : [];
    var eps = rawEps.filter(function (e) {
      return (!curMod || e.module === curMod) && (!curPol || e.polarity === curPol);
    });
    if (mode === "kid") eps = eps.slice(0, 1);

    var epWrap = mkEl("div", "display:flex;flex-direction:column;gap:6px;margin-bottom:8px");
    if (!eps.length) {
      epWrap.appendChild(mkEl("div", "font-size:12px;color:#94a3b8;padding:6px;background:#0f172a;border-radius:4px", "Нет тактических эпизодов по выбранному фильтру."));
    } else {
      eps.forEach(function (ep) {
        var isGood = ep.polarity === "good";
        var col = isGood ? "#22c55e" : "#f97316";
        var dm = Number(ep.delta_m || 0);
        var card = mkEl("div", "background:#0f172a;border:1px solid #334155;border-left:4px solid " + col + ";border-radius:5px;padding:7px 9px;font-size:12px;color:#e2e8f0");
        var top = mkEl("div", "display:flex;justify-content:space-between;gap:8px;font-weight:700");
        top.append(
          mkEl("span", "color:#7dd3fc", String(ep.module || "") + " [" + String(ep.polarity || "") + "]"),
          mkEl("span", "color:" + col, (dm >= 0 ? "+" : "") + dm.toFixed(2) + " м (ожид. " + Number(ep.expected_delta_m || 0).toFixed(2) + " м)")
        );
        card.appendChild(top);
        if (mode === "coach") {
          card.appendChild(mkEl("div", "font-size:11px;color:#cbd5e1;margin-top:3px", "Факт: " + (ep.evidence || "—") + " · Эквив.: " + (ep.delta_kts_equiv != null ? ep.delta_kts_equiv : "—") + " уз · Упражнение: " + (ep.drill_code || "—")));
          card.appendChild(mkEl("div", "font-size:11px;color:#86efac;margin-top:2px", "Правила: " + (ep.rrs_ref || "—") + " · БЗ: " + (ep.kb_doc || "—") + " · Случаи: " + (ep.casebook_doc || "—")));
        }
        epWrap.appendChild(card);
      });
    }
    body.appendChild(epWrap);

    var mnBox = mkEl("div", "background:#0b1220;border:1px solid #334155;border-radius:6px;padding:8px;font:12px/1.4 sans-serif;color:#e2e8f0");
    mnBox.id = "tac-mn-box";
    var mnRow = mkEl("div", "display:flex;flex-wrap:wrap;gap:5px;align-items:center;margin-bottom:6px");
    var inA = document.createElement("input");
    inA.id = "mn-a"; inA.className = "dark-input"; inA.style.cssText = "width:155px;height:24px;font-size:11px";
    inA.value = sails.slice(0, 2).join(", ");
    var inB = document.createElement("input");
    inB.id = "mn-b"; inB.className = "dark-input"; inB.style.cssText = "width:230px;height:24px;font-size:11px";
    inB.value = sails.slice(2).join(", ");
    var runBtn = mkEl("button", null, "Сравнить");
    runBtn.id = "mn-run"; runBtn.type = "button"; runBtn.className = "btn btn-xs btn-primary";
    var mnOut = mkEl("div", "color:#94a3b8", "Сравнение M vs N по avg_vmg_pct и tack_clean_pct.");
    mnOut.id = "mn-out";
    runBtn.onclick = function () {
      var splitList = function (v) { return String(v || "").split(",").map(function (x) { return x.trim(); }).filter(Boolean); };
      var setA = splitList(inA.value), setB = splitList(inB.value);
      var flat = items.map(function (x) {
        var fp = (x.diagnosis && x.diagnosis.fleet_percentiles) || {};
        return { sail_number: x.sail_number, avg_vmg_pct: fp.avg_vmg_pct, tack_clean_pct: fp.tack_clean_pct };
      });
      var rVmg = window.compareSailSetsMN(flat, setA, setB, "avg_vmg_pct");
      var rTack = window.compareSailSetsMN(flat, setA, setB, "tack_clean_pct");
      mnOut.style.color = "#e2e8f0";
      mnOut.textContent = "VMG% A(" + rVmg.sideA.n + "): P50=" + rVmg.sideA.p50 + " IQR=" + rVmg.sideA.iqr + " P90=" + rVmg.sideA.p90 +
        " | B(" + rVmg.sideB.n + "): P50=" + rVmg.sideB.p50 + " IQR=" + rVmg.sideB.iqr + " P90=" + rVmg.sideB.p90 +
        " || TACK% A P50=" + rTack.sideA.p50 + " | B P50=" + rTack.sideB.p50;
    };
    mnRow.append(mkEl("b", "color:#7dd3fc", "Сравнение M vs N:"), inA, mkEl("span", null, "vs"), inB, runBtn);
    mnBox.append(mnRow, mnOut);
    body.appendChild(mnBox);
  };

  window.toggleMagneticBoard = function (ctxName) {
    var box = document.getElementById("parus-mag-board");
    if (!box) {
      box = document.createElement("div");
      box.id = "parus-mag-board";
      box.style.cssText = "display:none;position:fixed;inset:52px 16px 16px 16px;z-index:2147483000;background:rgba(7,14,28,0.92);border:1px solid #38bdf8;border-radius:8px;flex-direction:column;overflow:hidden";
      var bar = document.createElement("div");
      bar.style.cssText = "display:flex;flex-wrap:wrap;gap:6px;align-items:center;padding:6px 8px;background:#0b1220;border-bottom:1px solid #334155;font:12px sans-serif;color:#e2e8f0";
      var st = document.createElement("div");
      st.style.cssText = "position:relative;flex:1;touch-action:none;overflow:hidden";
      var cv = document.createElement("canvas");
      cv.style.cssText = "position:absolute;inset:0;width:100%;height:100%";
      var cols = ["#ef4444","#f97316","#facc15","#22c55e","#06b6d4","#3b82f6","#6366f1","#ec4899","#f8fafc","#0f172a"];
      var activeCol = cols[0], tool = "pen", sz = 5, drawing = false;
      cols.forEach(function (c) {
        var sw = document.createElement("button");
        sw.type = "button";
        sw.style.cssText = "width:16px;height:16px;border-radius:50%;border:1px solid #cbd5e1;background:" + c + ";cursor:pointer";
        sw.onclick = function () { tool = "pen"; activeCol = c; };
        bar.appendChild(sw);
      });
      var mkB = function (t, cls, fn) {
        var b = document.createElement("button");
        b.type = "button"; b.className = "btn btn-xs " + cls; b.textContent = t; b.onclick = fn;
        return b;
      };
      var rng = document.createElement("input");
      rng.type = "range"; rng.min = "2"; rng.max = "36"; rng.value = "5"; rng.style.width = "64px";
      rng.oninput = function () { sz = Number(rng.value || 5); };
      bar.append(
        mkB("Ластик", "btn-secondary", function () { tool = "eraser"; }),
        rng,
        mkB("Весь экран", "btn-secondary", function () { box.style.inset = box.style.inset === "0px" ? "52px 16px 16px 16px" : "0px"; }),
        mkB("Закрыть", "btn-danger", function () { box.style.display = "none"; })
      );
      cv.onpointerdown = function (ev) {
        drawing = true;
        var r = cv.getBoundingClientRect(), ctx = cv.getContext("2d");
        ctx.beginPath(); ctx.moveTo(ev.clientX - r.left, ev.clientY - r.top);
      };
      cv.onpointermove = function (ev) {
        if (!drawing) return;
        var r = cv.getBoundingClientRect(), ctx = cv.getContext("2d");
        ctx.globalCompositeOperation = tool === "eraser" ? "destination-out" : "source-over";
        ctx.strokeStyle = activeCol; ctx.lineWidth = sz; ctx.lineCap = "round";
        ctx.lineTo(ev.clientX - r.left, ev.clientY - r.top); ctx.stroke();
      };
      window.addEventListener("pointerup", function () { drawing = false; });
      st.appendChild(cv);
      cols.slice(0, 6).forEach(function (c, idx) {
        var m = document.createElement('div');
        var ang = -35, x = 76 + idx * 68, y = 110;
        m.className = 'mag-yacht';
        m.style.cssText = 'position:absolute;left:' + x + 'px;top:' + y + 'px;width:32px;height:58px;margin:-29px 0 0 -16px;cursor:grab;transform:rotate(' + ang + 'deg);touch-action:none;';
        m.innerHTML = '<svg class="opti-boat" viewBox="0 0 64 116" width="32" height="58" aria-label="Оптимист" style="--opti-hull:#ffffff;--opti-stroke:#0f172a;--opti-sail:' + c + ';display:block;"><line x1="32" y1="100" x2="32" y2="112" stroke="var(--opti-stroke, #0f172a)" stroke-width="3" stroke-linecap="round" /><path d="M19 10 L45 10 C53 38 54 68 50 100 L14 100 C10 68 11 38 19 10 Z" fill="var(--opti-hull, #ffffff)" stroke="var(--opti-stroke, #0f172a)" stroke-width="2.5" stroke-linejoin="round" /><path d="M21.5 14 L42.5 14 C49 40 50 67 46.5 96 L17.5 96 C14 67 15 40 21.5 14 Z" fill="none" stroke="var(--opti-stroke, #0f172a)" stroke-width="1" opacity="0.3" /><line x1="14.5" y1="54" x2="49.5" y2="54" stroke="var(--opti-stroke, #0f172a)" stroke-width="2" opacity="0.2" /><line x1="16.5" y1="88" x2="47.5" y2="88" stroke="var(--opti-stroke, #0f172a)" stroke-width="2" opacity="0.2" /><rect x="30.5" y="42" width="3" height="22" rx="1.5" fill="var(--opti-stroke, #0f172a)" opacity="0.5" /><line x1="32" y1="100" x2="32" y2="84" stroke="var(--opti-stroke, #0f172a)" stroke-width="2" stroke-linecap="round" opacity="0.7" /><g class="opti-sail" transform="rotate(-25 32 22)"><path d="M32 22 C43 44 41 68 32 84 L32 22 Z" fill="var(--opti-sail, #0284c7)" fill-opacity="0.25" stroke="var(--opti-sail, #0284c7)" stroke-width="2.5" stroke-linejoin="round" /><line x1="32" y1="22" x2="32" y2="84" stroke="var(--opti-stroke, #0f172a)" stroke-width="2" stroke-linecap="round" /><line x1="32" y1="28" x2="39" y2="66" stroke="var(--opti-stroke, #0f172a)" stroke-width="1.2" stroke-dasharray="2.5 2" opacity="0.6" /></g><circle cx="32" cy="22" r="2.8" fill="var(--opti-stroke, #0f172a)" /></svg>';
        m.ondblclick = function () { ang = (ang + 15) % 360; m.style.transform = 'rotate(' + ang + 'deg)'; };
        m.onpointerdown = function (ev) {
          ev.stopPropagation();
          var sx = ev.clientX - x, sy = ev.clientY - y;
          m.setPointerCapture(ev.pointerId);
          m.onpointermove = function (mv) { x = mv.clientX - sx; y = mv.clientY - sy; m.style.left = x + 'px'; m.style.top = y + 'px'; };
          m.onpointerup = function () { m.onpointermove = null; };
        };
        st.appendChild(m);
      });
      var magCls = 'optimist', magSailAng = -22, magSpin = false;
      function paintMagYachts() {
        st.querySelectorAll('.mag-yacht').forEach(function (el, idx) {
          if (typeof window.renderBoatSvg === 'function') {
            var rk = typeof window.boatScaleRatio === 'function' ? window.boatScaleRatio(magCls) : 1;
            var mw = Math.round(32 * rk), mh = Math.round(56 * rk);
            el.style.width = mw + 'px'; el.style.height = mh + 'px';
            el.style.margin = (-Math.round(mh / 2)) + 'px 0 0 ' + (-Math.round(mw / 2)) + 'px';
            el.innerHTML = window.renderBoatSvg(magCls, { width: mw, height: mh, sail: cols[idx % cols.length], sailAngle: magSailAng, spinnaker: magSpin });
          }
        });
      }
      if (typeof window.createMagToolbar === 'function') {
        bar.appendChild(window.createMagToolbar({
          onClassChange: function (v) { magCls = v; if (v !== 'cadet' && v !== '420' && v !== '470') magSpin = false; paintMagYachts(); },
          onFlipTack: function () { magSailAng = -magSailAng; paintMagYachts(); },
          onToggleSpinnaker: function (on) { magSpin = Boolean(on); paintMagYachts(); }
        }));
      }
      if (typeof window.renderMarkSvg === 'function') {
        [['wind', 50, 12], ['windward', 50, 30], ['pin', 28, 76], ['startBoat', 72, 76], ['finishPin', 24, 88], ['finishBoat', 76, 88]].forEach(function (it) {
          var mk = document.createElement('div');
          mk.style.cssText = 'position:absolute;left:' + it[1] + '%;top:' + it[2] + '%;transform:translate(-50%,-50%);pointer-events:none;';
          mk.innerHTML = window.renderMarkSvg(it[0]);
          st.appendChild(mk);
        });
      }
      box.append(bar, st);
      document.body.appendChild(box);
      box._fit = function () { cv.width = Math.max(300, st.clientWidth); cv.height = Math.max(200, st.clientHeight); };
    }
    if (ctxName) box.setAttribute("data-role-ctx", String(ctxName));
    var show = box.style.display === "none";
    box.style.display = show ? "flex" : "none";
    if (show && box._fit) box._fit();
  };

  document.addEventListener("click", function (ev) {
    var b = ev.target && ev.target.closest ? ev.target.closest("#v5-modal-tabs button") : null;
    if (!b || (b.innerText || "").indexOf("Кабинет тренера") === -1) return;
    ev.preventDefault();
    ev.stopImmediatePropagation();
    window.openCoachFullDeskV7("", "speed");
  }, true);
})();

(function () {
  var KB_TIPS = {
    "metric.clean_balance": ["Чистый баланс · Clean Balance", "Полное отклонение от медианы чистой когорты в метрах: корпус + техника + тактика.", "Сверяй знак каждого слагаемого при dq_score >= 0.80.", "Точное разложение без скрытых игровых баллов (identity_check_err_m = 0)."],
    "metric.hull": ["Корпус и настройка · Hull & Trim", "Остаточный ход корпуса, парусов и немоделируемых порывов в метрах.", "Если минус держится 3-5 гонок в одном water_state, проведи парный тест 2x3 мин.", "Отделение скорости лодки от ошибок руления."],
    "metric.technique": ["Техника · Technique", "Сумма вклада оверштагов, устойчивости крена (heel_std / |avg_heel|) и руля.", "Сверяй с коридором руля 1.5-4.0 град. и порогом раскачки 0.20.", "Рост метража на каждом чистом галсе и повороте."],
    "metric.tactics": ["Тактика · Tactics", "Сумма подтверждённых тактических эпизодов по 7 модулям дистанции.", "Сравнивай фактическое delta_m с ожидаемым expected_delta_m.", "Защита верных решений на заходах от случайного ветра."]
  };
  var timer = null, startX = 0, startY = 0, card = null;
  function hideTip() {
    if (timer) { clearTimeout(timer); timer = null; }
    if (card) card.style.display = "none";
  }
  function showTip(key, x, y) {
    var row = KB_TIPS[key];
    if (!row) return;
    if (!card) {
      card = document.createElement("div");
      card.id = "parus-kb-tip-card";
      card.style.cssText = "display:none;position:fixed;z-index:10300;max-width:320px;padding:10px;background:#070c16;border:1px solid #38bdf8;border-radius:6px;color:#e5edf5;font-size:12px;line-height:1.4;";
      document.body.appendChild(card);
    }
    card.innerHTML = "";
    row.forEach(function (line, idx) {
      var d = document.createElement("div");
      d.style.cssText = idx === 0 ? "font-weight:700;color:#38bdf8;margin-bottom:4px;" : "margin-bottom:2px;";
      d.textContent = line;
      card.appendChild(d);
    });
    card.style.left = "auto";
    card.style.top = "auto";
    card.style.right = "14px";
    card.style.bottom = "14px";
    card.style.display = "block";
  }
  document.addEventListener("pointerenter", function (e) {
    var host = e.target && e.target.closest ? e.target.closest("[data-kb-key]") : null;
    if (!host) return;
    hideTip();
    startX = e.clientX; startY = e.clientY;
    timer = setTimeout(function () { showTip(host.getAttribute("data-kb-key"), startX, startY); }, 1500);
  }, true);
  document.addEventListener("pointermove", function (e) {
    if (timer && Math.hypot(e.clientX - startX, e.clientY - startY) > 8) hideTip();
  }, true);
  document.addEventListener("pointerleave", hideTip, true);
  document.addEventListener("scroll", hideTip, true);
})();

(function () {
  window._ucAudience = window._ucAudience || "coach";
  window._renderCleanBalanceCard = function (pane, d) {
    var cb = d.clean_balance || {};
    var cmp = cb.components_m || {};
    var box = document.createElement("div");
    box.style.cssText = "display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:6px;margin-bottom:10px;";
    var items = [
      ["metric.clean_balance", "Чистый баланс", cb.clean_balance_m],
      ["metric.hull", "Корпус", cmp.hull_m],
      ["metric.technique", "Техника", cmp.technique_m],
      ["metric.tactics", "Тактика", cmp.tactics_m]
    ];
    items.forEach(function (it) {
      var card = document.createElement("div");
      card.setAttribute("data-kb-key", it[0]);
      card.style.cssText = "padding:8px;background:#0b1324;border:1px solid #334155;border-radius:6px;";
      card.textContent = it[1] + ": " + (it[2] != null ? it[2] + " м" : "—");
      box.appendChild(card);
    });
    pane.appendChild(box);
  };
  window._renderTacticsTab = function (pane) {
    pane.textContent = "Загрузка тактических эпизодов (7 модулей)...";
    fetch("/api/v5/trener_docs/engineering_debrief_from_db?era=full_computed&sail_number=" + encodeURIComponent(window._ucSail) + "&period=last_regatta")
      .then(function (r) { return r.json(); })
      .then(function (d) {
        pane.innerHTML = "";
        window._renderCleanBalanceCard(pane, d);
        var eps = d.tactical_episodes || [];
        if (window._ucAudience === "kids") eps = eps.slice(0, 1);
        if (!eps.length) {
          var ok = document.createElement("div");
          ok.textContent = "Тактических потерь выше порога нет.";
          pane.appendChild(ok);
          return;
        }
        eps.forEach(function (ep) {
          var row = document.createElement("div");
          row.style.cssText = "padding:8px;margin-bottom:6px;background:#09111f;border-left:3px solid " + (ep.polarity === "good" ? "#22c55e" : "#f59e0b") + ";border-radius:4px;";
          row.textContent = "[" + ep.module + "] " + ep.label + ": " + ep.delta_m + " м (ожид. " + ep.expected_delta_m + " м) · " + ep.rrs_ref + " · " + ep.model_choice;
          pane.appendChild(row);
        });
      });
  };
})();


window._parusRuCol = function (k) {
  var m = {
    avg_sog: 'SOG ср., уз', max_sog: 'SOG макс., уз', avg_vmg: 'VMG ср., уз',
    avg_heel: 'Крен, °', heel_std: 'СКО крена, °', avg_rudder: 'Руль ср., °',
    tacks_count: 'Повороты, шт', avg_tack_loss_m: 'Потеря/пов., м',
    avg_hr: 'Пульс ср.', max_hr: 'Пульс макс.', avg_power_w: 'Мощность, Вт',
    stamina_end_pct: 'Запас сил, %', pumping_count: 'Пампинг, шт', pump: 'Пампинг, шт'
  };
  return m[k] || k;
};
(function () {
  function fixRawHeaders() {
    document.querySelectorAll('th').forEach(function (th) {
      var k = (th.textContent || '').trim();
      var ru = window._parusRuCol(k);
      if (ru !== k) th.textContent = ru;
    });
  }
  setTimeout(fixRawHeaders, 300);
  setInterval(fixRawHeaders, 900);
})();
(function(){
  var KEY='parus_uc_sail', sv=localStorage.getItem(KEY);
  if(sv && /^RUS\s*(10[1-9]|110)$/.test(sv)) window._ucSail=sv;
  document.addEventListener('click',function(e){var x=(e.target&&e.target.textContent||'').match(/RUS\s*(10[1-9]|110)/);if(x){window._ucSail='RUS '+x[1];localStorage.setItem(KEY,window._ucSail);}},true);
  var DM={heel:'trim_or_gust',pitch:'trim_or_gust',rudder:'boat_balance',shift_deg:'fleet_tack_loss_lag',leeway:'maneuver_technique',VMG:'technique_or_current',STW:'sensor_dq_warning'};
  var SK=[
    ['hike_efficiency','\u041e\u0442\u043a\u0440\u0435\u043d\u0438\u0432\u0430\u043d\u0438\u0435','\u0420\u043e\u0432\u043d\u044b\u0439 \u043a\u0440\u0435\u043d 8\u201312\u00b0 \u043d\u0430 \u043f\u043e\u0440\u044b\u0432\u0430\u0445'],
    ['tack_precision','\u0422\u043e\u0447\u043d\u043e\u0441\u0442\u044c \u043f\u043e\u0432\u043e\u0440\u043e\u0442\u043e\u0432','\u041f\u043e\u0442\u0435\u0440\u044f \u043d\u0430 \u043e\u0432\u0435\u0440\u0448\u0442\u0430\u0433\u0435 <= 2.0 \u043c'],
    ['gust_trim','\u0420\u0430\u0431\u043e\u0442\u0430 \u043d\u0430 \u043f\u043e\u0440\u044b\u0432\u0430\u0445','\u0428\u043a\u043e\u0442 \u0438 \u0432\u0435\u0441 \u043f\u0440\u0438 \u0441\u043a\u0430\u0447\u043a\u0435 TWS_3s'],
    ['wind_phase_iq','\u0427\u0442\u0435\u043d\u0438\u0435 \u0444\u0430\u0437\u044b \u0432\u0435\u0442\u0440\u0430','\u041f\u043e\u0432\u043e\u0440\u043e\u0442 \u043f\u0440\u0438 |shift_deg| >= \u043f\u043e\u0440\u043e\u0433\u0430'],
    ['fatigue_resistance','\u0412\u044b\u043d\u043e\u0441\u043b\u0438\u0432\u043e\u0441\u0442\u044c','\u0423\u0434\u0435\u0440\u0436\u0430\u043d\u0438\u0435 \u0442\u0435\u0445\u043d\u0438\u043a\u0438 \u043e\u0442 R1 \u043a R3\u2013R4']
  ];
  var busy=0, last='';
  async function tick(){
    document.querySelectorAll('table').forEach(function(t){if(t.id!=='uc-sym-applied'&&/\u041f\u043e\u0432\u043e\u0440\u043e\u0442\u044b \?/.test(t.textContent||'')){(t.parentElement||t).style.display='none';}});
    var tbl=[...document.querySelectorAll('table')].find(t=>t.offsetParent!==null&&t.id!=='uc-sym-applied'&&/SOG/.test(t.textContent||''));
    if(!tbl||busy)return;
    var sail=window._ucSail||'RUS 101';
    if(last===sail&&document.getElementById('uc-v52-charts'))return;
    busy=1;last=sail;var q=encodeURIComponent(sail);
    var res=await Promise.all([fetch('/api/v5/trener_docs/engineering_debrief_from_db?era=full_computed&period=last_regatta&sail_number='+q).then(r=>r.json()).catch(()=>({})),fetch('/api/v5/trener_docs/athlete_skill_history?sail_number='+q+'&bucket=day').then(r=>r.json()).catch(()=>({}))]);
    busy=0;var d=res[0]||{},sh=res[1]||{},it=(d.items||[])[0]||{},h=Math.abs(+it.avg_heel||0),hs=+it.heel_std||0,rud=Math.abs(+it.avg_rudder||0),tl=+it.avg_tack_loss_m||0;
    var hot=[];if(h>0&&hs/h>0.20)hot.push('heel');if(rud>4||(rud>0&&rud<1.5))hot.push('rudder');if(tl>1.8)hot.push('shift_deg');if(!hot.length)hot.push('VMG','STW');
    var byC=Object.fromEntries((d.symptoms_matrix_part4||[]).map(x=>[x.channel,x]));
    var sRows=hot.map(k=>byC[k]).filter(Boolean).map(function(x){var dc=DM[x.channel]||'technique_or_current';return '<tr><td style="padding:5px 7px;border-top:1px solid #1e293b;color:#fbbf24"><b>'+x.channel+'</b></td><td style="padding:5px 7px;border-top:1px solid #1e293b">'+x.boat_setup_hw+'</td><td style="padding:5px 7px;border-top:1px solid #1e293b">'+x.crew_technique+'</td><td style="padding:5px 7px;border-top:1px solid #1e293b">'+x.tactics_strategy+'</td><td style="padding:5px 7px;border-top:1px solid #1e293b"><button type="button" data-ch="'+x.channel+'" data-dc="'+dc+'" style="background:#0284c7;color:#fff;border:0;border-radius:4px;padding:3px 7px;cursor:pointer;font-size:10.5px">+ '+dc+'</button></td></tr>';}).join('');
    var sk=sh.skills||{},pr=sh.profile||{},ad=d.assigned_drills||[];
    var skHtml=SK.map(function(c){var v=sk[c[0]]!=null?+sk[c[0]]:0,pc=Math.max(0,Math.min(100,Math.round(v*100))),cl=v>=0.85?'#22c55e':(v>=0.70?'#f59e0b':'#ef4444');return '<div style="padding:7px 9px;background:#060c18;border:1px solid #1e293b;border-radius:6px"><div style="display:flex;justify-content:space-between;font-size:11.5px"><b>'+c[1]+'</b><span style="color:'+cl+';font-weight:700">'+v.toFixed(2)+'</span></div><div style="height:6px;background:#1e293b;border-radius:3px;margin:5px 0"><div style="width:'+pc+'%;height:6px;background:'+cl+';border-radius:3px"></div></div><div style="font-size:10.5px;color:#94a3b8">'+c[2]+'</div></div>';}).join('');
    var adHtml=ad.map(function(x){var cl=x.status==='PASSED'?'#22c55e':(x.status==='RETRY'?'#ef4444':'#94a3b8');return '<span style="padding:2px 7px;border-radius:4px;border:1px solid '+cl+';font-size:11px">'+x.code+': <b>'+x.status+'</b>'+(x.evidence?' ('+x.evidence+')':'')+'</span>';}).join(' ');
    document.querySelectorAll('#uc-v52-charts,#uc-sym-applied').forEach(function(n){n.remove();});
    var box=document.createElement('div');box.id='uc-v52-charts';box.style.cssText='grid-column:1/-1;width:100%;box-sizing:border-box;margin:8px 0;padding:10px;background:#0b1324;border:1px solid #38bdf8;border-radius:8px;color:#e2e8f0;font:12px/1.4 system-ui,sans-serif;';
    box.innerHTML='<div style="font-weight:700;margin-bottom:6px">'+sail+' &middot; Ebobo &middot; '+(pr.weight_kg!=null?pr.weight_kg+' \u043a\u0433':'')+(pr.trait?' &middot; '+pr.trait:'')+'</div><div style="display:grid;grid-template-columns:repeat(5,minmax(145px,1fr));gap:6px;margin-bottom:8px">'+skHtml+'</div>'+(adHtml?'<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px">'+adHtml+'</div>':'')+'<table id="uc-sym-applied" style="width:100%;border-collapse:collapse;background:#060c18;border:1px solid #334155;font-size:11.5px"><thead><tr style="color:#93c5fd;text-align:left"><th style="padding:5px 7px">\u041a\u0430\u043d\u0430\u043b</th><th style="padding:5px 7px">\u041b\u043e\u0434\u043a\u0430 \u0438 \u043d\u0430\u0441\u0442\u0440\u043e\u0439\u043a\u0430</th><th style="padding:5px 7px">\u0422\u0435\u0445\u043d\u0438\u043a\u0430</th><th style="padding:5px 7px">\u0422\u0430\u043a\u0442\u0438\u043a\u0430</th><th style="padding:5px 7px">\u041d\u0430 \u0441\u043b\u0435\u0434. \u0433\u043e\u043d\u043a\u0443</th></tr></thead><tbody>'+sRows+'</tbody></table>';
    box.querySelectorAll('button[data-dc]').forEach(function(b){b.onclick=async function(){var r=await fetch('/api/v5/trener_docs/assign_next_drill',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sail_number:sail,channel:b.dataset.ch,drill_code:b.dataset.dc})}).then(x=>x.json()).catch(()=>({}));if(r.ok){b.style.background='#16a34a';b.textContent='OK: '+b.dataset.dc;last='';}};});
    (tbl.parentElement||tbl).before(box);
  }
  setInterval(tick,500);
})();
