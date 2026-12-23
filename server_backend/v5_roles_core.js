function buildPolarChartSvg(res) {
    const pol = (res && res.polar) || {}, twas = pol.twa_grid || [35,42,52,60,75,90,110,135,150,175], mat = pol.speed_matrix || [];
    const cols = [["#38bdf8", 2, "8 уз"], ["#22c55e", 4, "12 уз"], ["#f59e0b", 6, "16 уз"]];
    const maxV = 9.0, cx = 170, cy = 170, R = 138;
    const rings = [2, 4, 6, 8].map(v => `<circle cx="${cx}" cy="${cy}" r="${(v/maxV*R).toFixed(1)}" fill="none" stroke="#1e293b"/>`).join("");
    const curves = cols.map(([col, j]) => {
        const pts = [];
        twas.forEach((a, i) => { const v = Number((mat[i] || [])[j] || 0), r = Math.min(R, v/maxV*R), rad = a*Math.PI/180; pts.push(`${(cx+r*Math.sin(rad)).toFixed(1)},${(cy-r*Math.cos(rad)).toFixed(1)}`); });
        [...twas].reverse().forEach((a, ri) => { const i = twas.length-1-ri, v = Number((mat[i] || [])[j] || 0), r = Math.min(R, v/maxV*R), rad = a*Math.PI/180; pts.push(`${(cx-r*Math.sin(rad)).toFixed(1)},${(cy-r*Math.cos(rad)).toFixed(1)}`); });
        return `<polygon points="${pts.join(" ")}" fill="${col}" fill-opacity="0.08" stroke="${col}" stroke-width="2.2"/>`;
    }).join("");
    return `<div style="display:flex;align-items:center;gap:18px;background:#020617;border:1px solid #1e293b;border-radius:10px;padding:12px;margin-bottom:10px;"><svg width="340" height="340" viewBox="0 0 340 340">${rings}<line x1="${cx}" y1="22" x2="${cx}" y2="318" stroke="#334155" stroke-dasharray="4,4"/><line x1="22" y1="${cy}" x2="318" y2="${cy}" stroke="#334155" stroke-dasharray="4,4"/>${curves}<text x="${cx}" y="14" fill="#94a3b8" font-size="11" text-anchor="middle">0° ВЕТЕР (TWD)</text></svg><div style="font-size:12px;line-height:1.9;"><b style="color:#f8fafc;">Полярные кривые скорости (BS, уз)</b><br><span style="color:#38bdf8;">━━ 8 уз (слабый ветер)</span><br><span style="color:#22c55e;">━━ 12 уз (средний ветер)</span><br><span style="color:#f59e0b;">━━ 16 уз (свежий ветер)</span></div></div>`;
}

(function() {

    function enhanceEfirPanel() {

        document.querySelectorAll("div").forEach(el => {

            if (!document.getElementById("efir-tv-controls") && el.textContent && el.textContent.includes("\u0421\u043b\u0435\u0441\u0430\u0440\u043a\u0430-\u042d\u0424\u0418\u0420") && el.offsetWidth > 180 && el.offsetWidth < 450) {

                el.dataset.efirReady = "1";

                const body = document.createElement("div"); body.id = "efir-tv-controls";

                body.style.cssText = "padding:8px;background:#090d16;border-top:1px solid #1e293b;font-size:11px;display:grid;grid-template-columns:1fr 1fr;gap:6px;";

                body.innerHTML = `

                    <button class="btn btn-primary btn-xs" onclick="if(window.centerCourse)centerCourse()">\ud83c\udfaf \u0412\u0435\u0441\u044c \u0444\u043b\u043e\u0442</button>

                    <button class="btn btn-dark btn-xs" onclick="if(window.map&&window.lastState?.race?.marks?.mark_1)map.setView([lastState.race.marks.mark_1.lat,lastState.race.marks.mark_1.lon],18)">\ud83d\udea9 \u0417\u043d\u0430\u043a 1 (\u0417\u0443\u043c)</button>

                    <button class="btn btn-dark btn-xs" onclick="if(window.map&&window.lastState?.race?.marks?.rc_boat)map.setView([lastState.race.marks.rc_boat.lat,lastState.race.marks.rc_boat.lon],18)">\ud83c\udfc1 \u041b\u0438\u043d\u0438\u044f \u0441\u0442\u0430\u0440\u0442\u0430</button>

                    <button class="btn btn-green btn-xs" onclick="const m=document.getElementById('map');if(m)m.style.background=m.style.background==='rgb(0, 255, 0)'?'#0a2540':'#00ff00'">\ud83d\udfe9 \u0425\u0440\u043e\u043c\u0430\u043a\u0435\u0439</button>

                `;

                el.appendChild(body);

            }

            if (el.textContent && el.textContent.includes("\u041e\u0424\u0418\u0421 \u0420\u0415\u0413\u0410\u0422\u042b") && el.classList.contains("glass-card")) {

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

                    <strong style="color:#38bdf8;margin-right:8px;">\ud83c\udf93 \u0422\u0420\u0415\u041d\u0415\u0420\u0421\u041a\u0410\u042f</strong>

                    <button id="ct-1" class="btn btn-primary btn-sm">\ud83d\udcca \u0420\u0430\u0437\u0431\u043e\u0440 \u0433\u043e\u043d\u043a\u0438 (H5000)</button>

                    <button id="ct-2" class="btn btn-dark btn-sm">\ud83c\udf9b 17 \u041f\u0440\u0438\u0431\u043e\u0440\u043e\u0432</button>

                    <button id="ct-3" class="btn btn-dark btn-sm">\ud83d\udcd0 \u041f\u043e\u043b\u044f\u0440\u044b VMG</button>

                    <button id="ct-4" class="btn btn-dark btn-sm">\ud83d\udcda \u041c\u0435\u0442\u043e\u0434\u0438\u043a\u0430 \u0448\u0432\u0435\u0440\u0442\u0431\u043e\u0442\u043e\u0432</button>

                    <button id="ct-5" class="btn btn-dark btn-sm">\ud83d\udcd8 \u0422\u0435\u0441\u0442\u044b \u0412\u0424\u041f\u0421</button>

                `;

                const setAct = id => ["ct-1","ct-2","ct-3","ct-4","ct-5"].forEach(x => { const el=document.getElementById(x); if(el) el.className = x===id ? "btn btn-primary btn-sm" : "btn btn-dark btn-sm"; });

                document.getElementById("ct-1").onclick = () => { setAct("ct-1"); if(window.renderProAnalyticsInCoach) window.renderProAnalyticsInCoach(body); };

                document.getElementById("ct-2").onclick = () => { setAct("ct-2"); if(window.openSlesarkaGaugesBench) { window.openSlesarkaGaugesBench(); setTimeout(() => { if(window.updSl17) window.updSl17(); }, 50); } };

                document.getElementById("ct-3").onclick = () => { setAct("ct-3"); window.renderPolarTabInCoach(body); };

                document.getElementById("ct-4").onclick = () => { setAct("ct-4"); window.renderCoachDrillsTab(body); };

                document.getElementById("ct-5").onclick = () => { setAct("ct-5"); if(_origOffice) _origOffice("coach"); };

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

                b.textContent = "\ud83c\udf9b 7. \u0421\u0442\u0435\u043d\u0434 17 \u043f\u0440\u0438\u0431\u043e\u0440\u043e\u0432";

                b.onclick = () => { if (typeof window.openSlesarkaGaugesBench === "function") { window.openSlesarkaGaugesBench(); setTimeout(() => { if(window.updSl17) window.updSl17(); }, 50); } };

                tabs.appendChild(b);

            }

        }, 60);

    };



    window.renderPolarTabInCoach = async function(body) {

        body.innerHTML = `<div style="color:#38bdf8;padding:12px;">\u23f3 \u041f\u043e\u0441\u0442\u0440\u043e\u0435\u043d\u0438\u0435 \u043f\u043e\u043b\u044f\u0440\u043d\u043e\u0439 \u043c\u0430\u0442\u0440\u0438\u0446\u044b TWS \u00d7 * TWA...</div>`;

        const res = await (await fetch("/api/v5/polar/matrix")).json();

        const tRows = (res.targets || []).map(t => `<tr style="border-bottom:1px solid #1e293b;"><td><b>${t.tws} \u0443\u0437</b></td><td style="color:#22c55e;">TWA ${t.up_twa}\u00b0 \u00b7 * BS ${t.up_bs} \u0443\u0437 \u00b7 <b>VMG ${t.up_vmg} \u0443\u0437</b></td><td style="color:#38bdf8;">TWA ${t.dn_twa}\u00b0 \u00b7 * BS ${t.dn_bs} \u0443\u0437 \u00b7 <b>VMG ${t.dn_vmg} \u0443\u0437</b></td></tr>`).join("");

        body.innerHTML = `<div class="panel-section"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;"><h3>\ud83d\udcd0 \u041a\u0430\u043b\u0438\u0431\u0440\u043e\u0432\u043a\u0430 \u043f\u043e\u043b\u044f\u0440\u043d\u043e\u0439 \u0434\u0438\u0430\u0433\u0440\u0430\u043c\u043c\u044b \u0438 * Target VMG</h3><a href="/api/v5/polar/export_csv" class="btn btn-green btn-sm">\u2b07 \u0421\u043a\u0430\u0447\u0430\u0442\u044c CSV (Expedition)</a></div><table style="width:100%;border-collapse:collapse;font-size:12px;text-align:left;"><thead><tr style="background:#1e293b;color:#94a3b8;"><th>\u0412\u0435\u0442\u0435\u0440 (TWS)</th><th>\u041e\u043f\u0442\u0438\u043c\u0430\u043b\u044c\u043d\u0430\u044f \u043b\u0430\u0432\u0438\u0440\u043e\u0432\u043a\u0430 (Upwind VMG)</th><th>\u041e\u043f\u0442\u0438\u043c\u0430\u043b\u044c\u043d\u044b\u0439 \u0444\u043e\u0440\u0434\u0435\u0432\u0438\u043d\u0434 (Downwind VMG)</th></tr></thead><tbody>${tRows}</tbody></table></div>`.replace('<table ', buildPolarChartSvg(res) + '<table ');

    };



    window.renderCoachDrillsTab = async function(body) {

        const data = await (await fetch("/api/v5/coach/drills")).json();

        const html = (data.instruments || []).map(inst => `

            <div style="background:#0f172a;border:1px solid #1e293b;border-radius:8px;padding:12px;margin-bottom:10px;">

                <h4 * style="color:#38bdf8;margin:0 0 8px 0;">${inst.name}</h4>

                ${(inst.drills || []).filter(d => !window._drillFmt || window._drillFmt === 'all' || (d.formats || ['fleet']).includes(window._drillFmt)).map(d => `

                    <div style="background:#020617;border-left:3px solid #22c55e;padding:8px 10px;border-radius:6px;margin-bottom:6px;">

                        <b style="color:#f8fafc;font-size:12.5px;">\u041f\u0440\u0438\u0451\u043c ${d.id}: ${d.title}</b>

                        <div style="color:#94a3b8;font-size:11.5px;margin:3px 0;"><i>\u0421\u0443\u0442\u044c:</i> ${d.essence}</div>

                        <div style="color:#cbd5e1;font-size:11.5px;">${(d.steps || []).join("<br>")}</div>

                    </div>

                `).join("")}

            </div>

        `).join("");

        body.innerHTML = `<div class="panel-section"><h3>📚 ${data.title || ""}</h3><div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;"><button class="btn btn-dark btn-xs" onclick="window._drillFmt='all';window.renderCoachDrillsTab(document.getElementById('v5-modal-body'))">Все форматы</button><button class="btn btn-dark btn-xs" onclick="window._drillFmt='fleet';window.renderCoachDrillsTab(document.getElementById('v5-modal-body'))">Флот</button><button class="btn btn-dark btn-xs" onclick="window._drillFmt='team';window.renderCoachDrillsTab(document.getElementById('v5-modal-body'))">Командная</button><button class="btn btn-dark btn-xs" onclick="window._drillFmt='match';window.renderCoachDrillsTab(document.getElementById('v5-modal-body'))">Матч-рейс</button><button class="btn btn-dark btn-xs" onclick="window._drillFmt='swap';window.renderCoachDrillsTab(document.getElementById('v5-modal-body'))">Пересадка</button></div>${html}</div>`;

    };

})();



(function(){ const _o = window.openSlesarka; window.openSlesarka = function(t){ const ov = document.getElementById("v5-modal-overlay"); if(ov){ ov.classList.add("hidden"); ov.style.display="none"; } if(typeof openV5SlesarkaModal==="function") openV5SlesarkaModal(t); else if(typeof _o==="function") _o(t); }; })();
