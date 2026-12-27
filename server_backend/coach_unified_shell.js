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

  window.openUnifiedCoachShell = function (tabId) {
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
    else if (window._ucTab === "arsenal") renderArsenal(main);
    else if (window._ucTab === "tuning") renderTuning(main);
    else renderDebrief(main);
  };
  window.openCoachDebriefCabinet = window.openUnifiedCoachShell;
  window.openV5CoachZone = window.openUnifiedCoachShell;
})();
;(function () {
  var busy = false;
  function lockTwoCoachTabs() {
    if (busy) return;
    var bar = document.getElementById("v5-modal-tabs");
    if (!bar) return;
    var txt = bar.innerText || "";
    var isOld = txt.indexOf("17 риборов") !== -1 || txt.indexOf("оляры VMG") !== -1 || txt.indexOf("Тесты С") !== -1 || txt.indexOf("Ebobo") !== -1;
    if (!isOld) return;
    busy = true;
    bar.innerHTML = "";
    var b1 = document.createElement("button");
    b1.type = "button";
    b1.className = "btn btn-primary btn-sm";
    b1.textContent = "абинет тренера";
    b1.onclick = function () { if (typeof window.openUnifiedCoachShell === "function") window.openUnifiedCoachShell(); };
    var b2 = document.createElement("button");
    b2.type = "button";
    b2.className = "btn btn-secondary btn-sm";
    b2.textContent = "Тренер -Яхт";
    b2.onclick = function () { if (typeof window.openRcCoachWorkspace === "function") window.openRcCoachWorkspace(); };
    bar.appendChild(b1);
    bar.appendChild(b2);
    busy = false;
    if (typeof window.openUnifiedCoachShell === "function") window.openUnifiedCoachShell();
  }
  setInterval(lockTwoCoachTabs, 250);
})();
