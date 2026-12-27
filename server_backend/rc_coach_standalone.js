(function () {
  window.openRcCoachWorkspace = function () {
    var ov = document.getElementById('parus-rc-coach-modal');
    if (!ov) {
      ov = document.createElement('div');
      ov.id = 'parus-rc-coach-modal';
      ov.style.cssText = 'position:fixed;inset:24px;z-index:10200;background:#070c16;border:1px solid #f59e0b;border-radius:8px;padding:14px;color:#e5edf5;overflow:auto;';
      document.body.appendChild(ov);
    }
    ov.style.display = 'block';
    ov.innerHTML = '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;"><b style="color:#fbbf24;">Тренер РУ-Яхт (MM, DF-65, F5-65, F5-E, F5-M, F5-10 · Дрейер)</b><button type="button" id="rc-standalone-close" class="btn btn-danger btn-xs">Закрыть</button></div><div id="rc-standalone-body"></div>';
    document.getElementById('rc-standalone-close').onclick = function () { ov.style.display = 'none'; };
    var b = document.getElementById('rc-standalone-body');
    b.innerHTML = '<div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px;"><label>Класс <select id="rcs-cls" class="dark-input"><option>MM</option><option>DF-65</option><option>F5-65</option><option>F5-E</option><option>F5-M</option><option>F5-10</option></select></label><label>A мм <input id="rcs-a" type="number" value="100" class="dark-input" style="width:72px;"></label><label>B мм <input id="rcs-b" type="number" value="100" class="dark-input" style="width:72px;"></label><label>FLG мм <input id="rcs-flg" type="number" value="45" class="dark-input" style="width:72px;"></label><label>FLF мм <input id="rcs-flf" type="number" value="40" class="dark-input" style="width:72px;"></label><button type="button" id="rcs-calc" class="btn btn-warning btn-xs">Рассчитать</button></div><div id="rcs-out" style="padding:8px;background:#09111f;border:1px solid #334155;border-radius:4px;">Отдельный контур РУ-яхт.</div>';
    document.getElementById('rcs-calc').onclick = function () {
      var q = '?arm_main_a=' + document.getElementById('rcs-a').value + '&arm_jib_b=' + document.getElementById('rcs-b').value + '&free_main_flg=' + document.getElementById('rcs-flg').value + '&free_jib_flf=' + document.getElementById('rcs-flf').value;
      fetch('/api/v5/trener_docs/rc_rig_card' + q).then(function (r) { return r.json(); }).then(function (d) { document.getElementById('rcs-out').textContent = d.sheet_balance || 'OK'; });
    };
  };
})();
