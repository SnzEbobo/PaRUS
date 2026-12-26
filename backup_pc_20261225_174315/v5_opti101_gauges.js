(function () {
    const twdHist = [], spdHist = [];
    window._selectedGaugeBoatId = window._selectedGaugeBoatId || "OPTI_101";
    function modeBadge(b, t) {
        const sm = String(t.session_mode || (String(b.client_id || "").startsWith("OPTI_") ? "RACE" : "ONLINE")).toUpperCase();
        return sm === "RACE" ? "🟢 В регате" : (sm === "TRAINING" ? "🔵 Тренировка" : "🟡 На связи");
    }
    setInterval(async () => {
        try {
            const st = window.lastState || await (await fetch("/api/race/state", { cache: "no-store" })).json();
            const map = st.boats || {}, list = Object.values(map);
            const h3 = Array.from(document.querySelectorAll("h3")).find(el => el.textContent.includes("Стенд 17 приборов"));
            if (h3 && !document.getElementById("sl-boat-picker")) {
                h3.innerHTML = '📟 Стенд 17 приборов <select id="sl-boat-picker" class="dark-input" style="max-width:520px;font-size:12px;margin-left:8px;"></select>';
                document.getElementById("sl-boat-picker").onchange = (ev) => { window._selectedGaugeBoatId = ev.target.value; };
            }
            const sel = document.getElementById("sl-boat-picker");
            if (sel && list.length) {
                if (!map[window._selectedGaugeBoatId]) window._selectedGaugeBoatId = list[0].client_id;
                sel.innerHTML = list.map(x => {
                    const tx = x.telemetry || {};
                    return `<option value="${x.client_id}" ${x.client_id === window._selectedGaugeBoatId ? "selected" : ""}>${x.boat_class || "Оптимист"} · ${x.sail_number || x.client_id} · ${x.helm_name || "-"} · ${modeBadge(x, tx)}</option>`;
                }).join("");
            }
            const raw = map[window._selectedGaugeBoatId] || list[0];
            if (!raw) return;
            const b = Object.assign({}, raw, raw.telemetry || {});
            const twd = Number(b.twd ?? st.race?.wind_dir_deg ?? 0), sog = Number(b.sog ?? 0);
            twdHist.push(twd); if (twdHist.length > 10) twdHist.shift();
            spdHist.push(sog); if (spdHist.length > 8) spdHist.shift();
            const d = { awa: Number(b.awa ?? 0), twa: Number(b.twa ?? 0), aws: Number(b.aws ?? 0), tws: Number(b.tws ?? 12), hdg: Number(b.hdg ?? 0), cog: Number(b.cog ?? 0), twd: twd, bs: Number(b.bs ?? sog), sog: sog, vmg: Number(b.vmg ?? 0), heel: Number(b.heel ?? 0), pitch: Number((sog * 0.4 - 1.2).toFixed(1)), rudder: Number(b.rudder ?? 0), depth: 12.4, cur_set: 135, cur_drift: 0.25, load_kg: Math.round(60 + Number(b.aws ?? 10) * 6.5), polar_pct: Number(b.polar_pct ?? 0), sec_to_start: Math.max(0, Math.round(Number(st.race?.start_timestamp || 0) - Date.now() / 1000)), twd_hist: twdHist, twd_mean: twdHist.reduce((a, v) => a + v, 0) / twdHist.length, leeway_deg: Number(b.leeway_deg ?? 2.8), delta_vmg: Number((Number(b.vmg ?? 0) - Number(b.vpp_target_kts ? b.vpp_target_kts * 0.68 : 2.6)).toFixed(2)), tack_curve: spdHist };
            if (document.getElementById("sl-g1") && window.renderAll8Gauges) window.renderAll8Gauges("sl", d);
            if (document.getElementById("sl-a1") && window.renderAllAdv8) window.renderAllAdv8("sl", d);
        } catch (e) {}
    }, 600);
})();
