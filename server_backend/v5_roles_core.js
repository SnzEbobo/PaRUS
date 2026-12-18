(function() {
    function enhanceEfirPanel() {
        document.querySelectorAll("div").forEach(el => {
            if (!el.dataset.efirReady && el.textContent && el.textContent.includes("????????-????") && el.offsetWidth > 180 && el.offsetWidth < 450) {
                el.dataset.efirReady = "1";
                const body = document.createElement("div");
                body.style.cssText = "padding:8px;background:#090d16;border-top:1px solid #1e293b;font-size:11px;display:grid;grid-template-columns:1fr 1fr;gap:6px;";
                body.innerHTML = `
                    <button class="btn btn-primary btn-xs" onclick="if(window.centerCourse)centerCourse()">?? ???? ????</button>
                    <button class="btn btn-dark btn-xs" onclick="if(window.map&&window.lastState?.race?.marks?.mark_1)map.setView([lastState.race.marks.mark_1.lat,lastState.race.marks.mark_1.lon],18)">?? ???? 1 (???)</button>
                    <button class="btn btn-dark btn-xs" onclick="if(window.map&&window.lastState?.race?.marks?.rc_boat)map.setView([lastState.race.marks.rc_boat.lat,lastState.race.marks.rc_boat.lon],18)">?? ????? ??????</button>
                    <button class="btn btn-green btn-xs" onclick="const m=document.getElementById('map');if(m)m.style.background=m.style.background==='rgb(0, 255, 0)'?'#0a2540':'#00ff00'">?? ????????</button>
                `;
                el.appendChild(body);
            }
            if (el.textContent && el.textContent.includes("???? ?????? ? PaRUS v5.0") && el.classList.contains("glass-card")) {
                el.style.display = "none";
            }
        });
    }
    setInterval(enhanceEfirPanel, 1200);

    const _origOffice = window.openV5OfficeModal;
    window.openV5OfficeModal = function(zone) {
        if (_origOffice) _origOffice(zone);
        if (zone === "coach") {
            setTimeout(() => {
                const tabs = document.getElementById("v5-modal-tabs");
                const body = document.getElementById("v5-modal-body");
                if (!tabs || !body) return;
                tabs.innerHTML = `
                    <strong style="color:#38bdf8;margin-right:8px;">?? ??????????</strong>
                    <button id="ct-1" class="btn btn-primary btn-sm">?? ?????? ????? (H5000)</button>
                    <button id="ct-2" class="btn btn-dark btn-sm">?? 17 ????????</button>
                    <button id="ct-3" class="btn btn-dark btn-sm">?? ?????? VMG</button>
                    <button id="ct-4" class="btn btn-dark btn-sm">?? ??????? ????? ????</button>
                `;
                const setAct = id => ["ct-1","ct-2","ct-3","ct-4"].forEach(x => { const el=document.getElementById(x); if(el) el.className = x===id ? "btn btn-primary btn-sm" : "btn btn-dark btn-sm"; });
                document.getElementById("ct-1").onclick = () => { setAct("ct-1"); if(window.renderProAnalyticsInCoach) window.renderProAnalyticsInCoach(body); };
                document.getElementById("ct-2").onclick = () => { setAct("ct-2"); if(window.openSlesarkaGaugesBench) window.openSlesarkaGaugesBench(); };
                document.getElementById("ct-3").onclick = () => { setAct("ct-3"); window.renderPolarTabInCoach(body); };
                document.getElementById("ct-4").onclick = () => { setAct("ct-4"); if(_origOffice) _origOffice("coach"); };
                if(window.renderProAnalyticsInCoach) window.renderProAnalyticsInCoach(body);
            }, 60);
        }
    };

    const _origSles = window.openSlesarka;
    window.openSlesarka = function() {
        if (_origSles) _origSles();
        setTimeout(() => {
            const tabs = document.getElementById("v5-modal-tabs");
            if (tabs && !document.getElementById("sl-btn-17")) {
                const b = document.createElement("button");
                b.id = "sl-btn-17";
                b.className = "btn btn-primary btn-sm";
                b.innerHTML = "?? 7. ????? 17 ????????";
                b.onclick = () => { if (typeof window.openSlesarkaGaugesBench === "function") window.openSlesarkaGaugesBench(); };
                tabs.appendChild(b);
            }
        }, 60);
    };

    window.renderPolarTabInCoach = async function(body) {
        body.innerHTML = `<div style="color:#38bdf8;padding:12px;">? ?????????? ???????? ??????? TWS ? TWA (95-? ??????????)...</div>`;
        const res = await (await fetch("/api/v5/polar/matrix")).json();
        const tRows = (res.targets || []).map(t => `<tr style="border-bottom:1px solid #1e293b;"><td><b>${t.tws} ??</b></td><td style="color:#22c55e;">TWA ${t.up_twa}? ? BS ${t.up_bs} ?? ? <b>VMG ${t.up_vmg} ??</b></td><td style="color:#38bdf8;">TWA ${t.dn_twa}? ? BS ${t.dn_bs} ?? ? <b>VMG ${t.dn_vmg} ??</b></td></tr>`).join("");
        body.innerHTML = `
            <div class="panel-section">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
                    <h3>?? ?????????? ???????? ????????? ? Target VMG (????????????? ?????: ${res.steady_samples || 0})</h3>
                    <a href="/api/v5/polar/export_csv" class="btn btn-green btn-sm">? ??????? CSV (Expedition / OpenCPN)</a>
                </div>
                <table style="width:100%;border-collapse:collapse;font-size:12px;text-align:left;">
                    <thead><tr style="background:#1e293b;color:#94a3b8;"><th>????? (TWS)</th><th>??????????? ????????? (Upwind VMG)</th><th>??????????? ????????? (Downwind VMG)</th></tr></thead>
                    <tbody>${tRows || '<tr><td colspan="3" style="padding:10px;">?????????? ?????????????? ??????...</td></tr>'}</tbody>
                </table>
            </div>`;
    };
})();
