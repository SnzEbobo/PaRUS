(function() {
    function baseSetup(canvas) {
        if (!canvas) return null;
        const ctx = canvas.getContext("2d"), w = canvas.width, h = canvas.height, s = Math.min(w, h);
        ctx.clearRect(0, 0, w, h);
        ctx.save(); ctx.fillStyle = "#0c0f14"; ctx.fillRect(0, 0, w, h);
        ctx.translate(w / 2, h / 2); ctx.scale(s / 300, s / 300);
        ctx.strokeStyle = "#2d3746"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(0, 0, 140, 0, Math.PI * 2); ctx.stroke();
        ctx.textAlign = "center"; ctx.textBaseline = "middle";
        return ctx;
    }

    // 1. ВЕТРОУКАЗАТЕЛЬ (AWA / TWA / AWS / TWS)
    window.drawGauge1_Wind = function(c, d) {
        const p = baseSetup(c); if (!p) return;
        const awa = Number(d.awa||32), twa = Number(d.twa||42), aws = Number(d.aws||14.5), tws = Number(d.tws||11.0);
        p.lineWidth = 10; p.strokeStyle = "rgba(0,210,100,0.75)"; p.beginPath(); p.arc(0,0,132,(-90+20)*Math.PI/180,(-90+50)*Math.PI/180); p.stroke();
        p.strokeStyle = "rgba(235,50,65,0.75)"; p.beginPath(); p.arc(0,0,132,(-90-50)*Math.PI/180,(-90-20)*Math.PI/180); p.stroke();
        for (let g=0; g<360; g+=10) { p.save(); p.rotate(g*Math.PI/180); p.strokeStyle = g%30===0?"#fff":"#6e7887"; p.lineWidth = g%30===0?2:1; p.beginPath(); p.moveTo(0,-138); p.lineTo(0,g%30===0?-122:-130); p.stroke(); p.restore(); }
        p.save(); p.rotate(twa*Math.PI/180); p.fillStyle="#00aaff"; p.beginPath(); p.moveTo(0,-120); p.lineTo(-8,-138); p.lineTo(8,-138); p.fill(); p.restore();
        p.save(); p.rotate(awa*Math.PI/180); p.fillStyle="#ff9600"; p.beginPath(); p.moveTo(0,-125); p.lineTo(-7,20); p.lineTo(7,20); p.fill(); p.restore();
        p.fillStyle="#141820"; p.beginPath(); p.arc(0,0,58,0,Math.PI*2); p.fill();
        p.fillStyle="#ffa500"; p.font="bold 15px Consolas"; p.fillText(`AWA ${Math.abs(Math.round(awa))}°`,0,-32);
        p.fillStyle="#fff"; p.font="bold 28px Consolas"; p.fillText(aws.toFixed(1),0,2);
        p.fillStyle="#00b4ff"; p.font="bold 14px Consolas"; p.fillText(`TWS ${tws.toFixed(1)}`,0,32);
        p.restore();
    };

    // 2. КОМПАС (HDG / COG / TWD)
    window.drawGauge2_Compass = function(c, d) {
        const p = baseSetup(c); if (!p) return;
        const hdg = Number(d.hdg||45), cog = Number(d.cog||49), twd = Number(d.twd||88);
        p.save(); p.rotate(-hdg*Math.PI/180);
        const card = {0:"N",90:"E",180:"S",270:"W"}; p.font="bold 13px Arial";
        for (let g=0; g<360; g+=10) { p.save(); p.rotate(g*Math.PI/180); p.strokeStyle=g===0?"#eb3241":"#fff"; p.lineWidth=2; p.beginPath(); p.moveTo(0,-138); p.lineTo(0,g%30===0?-122:-130); p.stroke(); if(g%30===0){p.fillStyle=g===0?"#eb3241":"#cbd5e1";p.fillText(card[g]||String(g/10).padStart(2,"0"),0,-106);} p.restore(); }
        p.save(); p.rotate(twd*Math.PI/180); p.fillStyle="#00c8ff"; p.beginPath(); p.moveTo(0,-122); p.lineTo(-8,-138); p.lineTo(8,-138); p.fill(); p.restore();
        p.save(); p.rotate(cog*Math.PI/180); p.strokeStyle="#ffc800"; p.lineWidth=3; p.beginPath(); p.moveTo(0,-138); p.lineTo(0,-112); p.stroke(); p.restore();
        p.restore();
        p.strokeStyle="#ff5000"; p.lineWidth=4; p.beginPath(); p.moveTo(0,-145); p.lineTo(0,-118); p.stroke();
        p.fillStyle="#fff"; p.font="bold 34px Consolas"; p.fillText(`${String(Math.round(hdg)).padStart(3,"0")}°`,0,-8);
        p.fillStyle="#ffc800"; p.font="bold 16px Consolas"; p.fillText(`COG ${String(Math.round(cog)).padStart(3,"0")}°`,0,32);
        p.restore();
    };

    // 3. СПИДОМЕТР (BS / SOG / VMG)
    window.drawGauge3_Speed = function(c, d) {
        const p = baseSetup(c); if (!p) return;
        const bs = Number(d.bs||6.85), sog = Number(d.sog||7.12), vmg = Number(d.vmg||5.10), maxS = 15;
        p.lineCap="round"; p.lineWidth=14; p.strokeStyle="#283241"; p.beginPath(); p.arc(0,0,122,150*Math.PI/180,390*Math.PI/180); p.stroke();
        const r = Math.min(1, Math.max(0, bs/maxS));
        p.strokeStyle="#00e676"; p.beginPath(); p.arc(0,0,122,150*Math.PI/180,(150+240*r)*Math.PI/180); p.stroke();
        p.fillStyle="#8c9bb0"; p.font="bold 13px Arial"; p.fillText("BOAT SPEED",0,-65);
        p.fillStyle="#00e676"; p.font="bold 44px Consolas"; p.fillText(bs.toFixed(2),0,-10);
        p.fillStyle="#fff"; p.font="bold 16px Consolas"; p.fillText(`SOG ${sog.toFixed(2)} kt`,0,42);
        p.fillStyle="#00b4ff"; p.fillText(`VMG ${vmg.toFixed(2)} kt`,0,68);
        p.restore();
    };

    // 4. КРЕНОМЕР И ДИФФЕРЕНТ (HEEL & PITCH)
    window.drawGauge4_HeelPitch = function(c, d) {
        const p = baseSetup(c); if (!p) return;
        const heel = Number(d.heel||18.5), pitch = Number(d.pitch||-2.1);
        for (let g=-45; g<=45; g+=15) { p.save(); p.rotate(-g*Math.PI/180); p.strokeStyle=g===0?"#fff":"#788291"; p.lineWidth=2; p.beginPath(); p.moveTo(0,135); p.lineTo(0,118); p.stroke(); p.restore(); }
        p.save(); p.rotate(-heel*Math.PI/180);
        p.strokeStyle="#00c8ff"; p.fillStyle="rgba(0,200,255,0.2)"; p.lineWidth=3;
        p.beginPath(); p.moveTo(-55,-10); p.lineTo(55,-10); p.lineTo(40,25); p.lineTo(0,38); p.lineTo(-40,25); p.closePath(); p.fill(); p.stroke();
        p.beginPath(); p.moveTo(0,38); p.lineTo(0,112); p.stroke();
        p.strokeStyle="#fff"; p.beginPath(); p.moveTo(0,-10); p.lineTo(0,-108); p.stroke();
        p.restore();
        p.fillStyle=Math.abs(heel)>25?"#eb3241":"#00e676"; p.font="bold 20px Consolas"; p.fillText(`HEEL ${Math.abs(heel).toFixed(1)}°`,0,-112);
        p.fillStyle="#b4becd"; p.font="bold 15px Consolas"; p.fillText(`PITCH ${pitch>=0?'+':''}${pitch.toFixed(1)}°`,0,88);
        p.restore();
    };

    // 5. УКАЗАТЕЛЬ УГЛА РУЛЯ (RUDDER)
    window.drawGauge5_Rudder = function(c, d) {
        const p = baseSetup(c); if (!p) return;
        const rud = Number(d.rudder||4.5);
        p.lineWidth=12; p.strokeStyle="#00d264"; p.beginPath(); p.arc(0,0,120,(90-10)*Math.PI/180,(90+10)*Math.PI/180); p.stroke();
        p.strokeStyle="#eb3241"; p.beginPath(); p.arc(0,0,120,(90+25)*Math.PI/180,(90+85)*Math.PI/180); p.stroke();
        p.beginPath(); p.arc(0,0,120,(90-85)*Math.PI/180,(90-25)*Math.PI/180); p.stroke();
        p.save(); p.rotate(-rud*2.2*Math.PI/180); p.fillStyle="#ffa500";
        p.beginPath(); p.moveTo(-6,0); p.lineTo(6,0); p.lineTo(3,110); p.lineTo(-3,110); p.fill(); p.restore();
        p.fillStyle="#fff"; p.font="bold 32px Consolas"; p.fillText(`${Math.abs(rud).toFixed(1)}°`,0,-65);
        p.fillStyle="#ffa500"; p.font="bold 15px Consolas"; p.fillText(rud>0.2?"STBD":(rud<-0.2?"PORT":"CENTER"),0,-32);
        p.restore();
    };

    // 6. ЭХОЛОТ С РЕЛЬЕФОМ ДНА (DEPTH)
    const depthHist = [14.2,13.9,13.5,13.1,12.8,12.6,12.4,12.1,11.9,12.3,12.5,12.4];
    window.drawGauge6_Depth = function(c, d) {
        const p = baseSetup(c); if (!p) return;
        const dep = Number(d.depth||12.4), alarm = 3.0;
        if (Math.abs(depthHist[depthHist.length-1] - dep) > 0.05) { depthHist.push(dep); if (depthHist.length > 24) depthHist.shift(); }
        p.fillStyle="rgba(0,150,220,0.35)"; p.strokeStyle="#00c8ff"; p.lineWidth=2;
        p.beginPath(); p.moveTo(-105,95);
        const maxD = Math.max(...depthHist, 10);
        depthHist.forEach((v, i) => { p.lineTo(-105 + 210*(i/(depthHist.length-1)), -5 + 100*(v/maxD)); });
        p.lineTo(105,95); p.closePath(); p.fill(); p.stroke();
        p.fillStyle=dep<=alarm?"#eb3241":"#fff"; p.font="bold 42px Consolas"; p.fillText(`${dep.toFixed(1)}m`,0,-62);
        p.fillStyle="#8c9bb0"; p.font="bold 14px Consolas"; p.fillText(`ALARM < ${alarm.toFixed(1)}m`,0,-25);
        p.restore();
    };

    // 7. ВЕКТОР ТЕЧЕНИЯ (CURRENT SET & DRIFT)
    window.drawGauge7_Current = function(c, d) {
        const p = baseSetup(c); if (!p) return;
        const setD = Number(d.cur_set||135), drift = Number(d.cur_drift||0.65);
        p.save(); p.rotate(setD*Math.PI/180);
        p.strokeStyle="#00e5ff"; p.fillStyle="#00e5ff"; p.lineWidth=5;
        p.beginPath(); p.moveTo(0,75); p.lineTo(0,-75); p.stroke();
        p.beginPath(); p.moveTo(0,-92); p.lineTo(-14,-68); p.lineTo(14,-68); p.fill();
        p.restore();
        p.fillStyle="#141820"; p.beginPath(); p.arc(0,0,52,0,Math.PI*2); p.fill();
        p.fillStyle="#00e5ff"; p.font="bold 14px Consolas"; p.fillText(`SET ${Math.round(setD)}°`,0,-20);
        p.fillStyle="#fff"; p.font="bold 24px Consolas"; p.fillText(`${drift.toFixed(2)}kt`,0,14);
        p.restore();
    };

    // 8. ТЕНЗОМЕТР ШТАГА И POLAR % (LOAD & POLAR)
    window.drawGauge8_LoadPolar = function(c, d) {
        const p = baseSetup(c); if (!p) return;
        const load = Number(d.load_kg||165), pol = Number(d.polar_pct||94.5);
        p.lineCap="round"; p.lineWidth=14; p.strokeStyle="#283241"; p.beginPath(); p.arc(0,0,122,150*Math.PI/180,390*Math.PI/180); p.stroke();
        const r = Math.min(1.2, Math.max(0, pol/100));
        p.strokeStyle=pol>=95?"#00e676":(pol>=85?"#ffa500":"#eb3241");
        p.beginPath(); p.arc(0,0,122,150*Math.PI/180,(150+200*r)*Math.PI/180); p.stroke();
        p.fillStyle="#8c9bb0"; p.font="bold 13px Arial"; p.fillText("POLAR TARGET",0,-65);
        p.fillStyle="#fff"; p.font="bold 40px Consolas"; p.fillText(`${pol.toFixed(0)}%`,0,-10);
        p.fillStyle="#ffa500"; p.font="bold 16px Consolas"; p.fillText(`LOAD ${Math.round(load)} kg`,0,45);
        p.restore();
    };

    
    // 9. ????? ????????? ????? (START LINE RADAR: DTL / TIMER / TTB)
    window.drawGauge9_StartRadar = function(c, d) {
        if (!c) return;
        const p = c.getContext("2d"), w = c.width, h = c.height;
        p.clearRect(0, 0, w, h);
        p.fillStyle = "#0c0f14"; p.fillRect(0, 0, w, h);
        const pin = d.pin_xy || [-75, 8], boat = d.boat_xy || [75, -8], yxy = d.yacht_xy || [-12, -50];
        const cog = Number(d.cog || 12), sog = Number(d.sog || 5.4), sec = Number(d.sec_to_start || 35);

        const dx = boat[0] - pin[0], dy = boat[1] - pin[1], len = Math.hypot(dx, dy) || 1;
        const dtl = ((boat[0] - pin[0]) * (pin[1] - yxy[1]) - (pin[0] - yxy[0]) * (boat[1] - pin[1])) / len;
        let nx = -dy / len, ny = dx / len;
        if (nx * (-yxy[0]) + ny * (100 - yxy[1]) < 0) { nx = -nx; ny = -ny; }
        const vCl = sog * 0.5144 * (Math.sin(cog * Math.PI / 180) * nx + Math.cos(cog * Math.PI / 180) * ny);
        const ttl = vCl > 0.1 ? (dtl / vCl) : 999;
        const ttb = sec - ttl;

        p.save(); p.translate(w / 2, h * 0.43);
        const sc = Math.min(w, h) / 210; p.scale(sc, -sc);
        p.strokeStyle = "rgba(255,255,255,0.85)"; p.lineWidth = 2.5; p.setLineDash([5, 4]);
        p.beginPath(); p.moveTo(pin[0], pin[1]); p.lineTo(boat[0], boat[1]); p.stroke(); p.setLineDash([]);
        p.fillStyle = "#ff9600"; p.beginPath(); p.arc(pin[0], pin[1], 6, 0, Math.PI * 2); p.fill();
        p.fillStyle = "#00d264"; p.fillRect(boat[0] - 8, boat[1] - 4, 16, 8);

        const vx = sog * 0.5144 * Math.sin(cog * Math.PI / 180) * 15;
        const vy = sog * 0.5144 * Math.cos(cog * Math.PI / 180) * 15;
        p.strokeStyle = "#00c8ff"; p.lineWidth = 2; p.beginPath(); p.moveTo(yxy[0], yxy[1]); p.lineTo(yxy[0] + vx, yxy[1] + vy); p.stroke();

        p.save(); p.translate(yxy[0], yxy[1]); p.rotate(-cog * Math.PI / 180);
        p.fillStyle = "#ffffff"; p.beginPath(); p.moveTo(0, 10); p.lineTo(-4.5, -8); p.lineTo(4.5, -8); p.closePath(); p.fill();
        p.restore(); p.restore();

        p.fillStyle = "#141922"; p.fillRect(0, h * 0.74, w, h * 0.26);
        p.textAlign = "center"; p.textBaseline = "middle";
        p.fillStyle = dtl < 0 ? "#eb3241" : "#ffffff"; p.font = "bold 14px Consolas";
        p.fillText(`${dtl.toFixed(1)}m`, w * 0.18, h * 0.83);
        const mm = String(Math.floor(Math.max(0, sec) / 60)).padStart(2, "0"), ss = String(Math.floor(Math.max(0, sec) % 60)).padStart(2, "0");
        p.fillStyle = "#00c8ff"; p.font = "bold 15px Consolas";
        p.fillText(`${mm}:${ss}`, w * 0.5, h * 0.83);
        p.fillStyle = ttb > 2 ? "#eb3241" : (ttb < -2 ? "#ffb400" : "#00e676"); p.font = "bold 14px Consolas";
        p.fillText(`${ttb >= 0 ? "+" : ""}${ttb.toFixed(1)}s`, w * 0.82, h * 0.83);
        p.fillStyle = "#8c9bb0"; p.font = "bold 8px Arial";
        p.fillText("DTL", w * 0.18, h * 0.94); p.fillText("TIMER", w * 0.5, h * 0.94); p.fillText("TTB", w * 0.82, h * 0.94);
    };

    window.renderAll8Gauges = function(prefix, data) {
        if(window.drawGauge7_Current) window.drawGauge7_Current(document.getElementById(prefix+'-g7'), data);
        if(window.drawGauge8_LoadPolar) window.drawGauge8_LoadPolar(document.getElementById(prefix+'-g8'), data);
        window.drawGauge9_StartRadar(document.getElementById(prefix+'-g9'), data);
        window.drawGauge1_Wind(document.getElementById(prefix+"-g1"), data);
        window.drawGauge2_Compass(document.getElementById(prefix+"-g2"), data);
        window.drawGauge3_Speed(document.getElementById(prefix+"-g3"), data);
        window.drawGauge4_HeelPitch(document.getElementById(prefix+"-g4"), data);
        window.drawGauge5_Rudder(document.getElementById(prefix+"-g5"), data);
        window.drawGauge6_Depth(document.getElementById(prefix+"-g6"), data);
        window.drawGauge7_Current(document.getElementById(prefix+"-g7"), data);
        window.drawGauge8_LoadPolar(document.getElementById(prefix+"-g8"), data);
    };
})();
    // 7. ВЕКТОР ТЕЧЕНИЯ ОТНОСИТЕЛЬНО ЯХТЫ (CURRENT SET & DRIFT)
    window.drawGauge7_Current = function(c, d) {
        const p = baseSetup(c); if (!p) return;
        const setD = Number(d.cur_set||135), drift = Number(d.cur_drift||0.65), hdg = Number(d.hdg||45);
        p.strokeStyle = "#647387"; p.lineWidth = 2; p.beginPath(); p.ellipse(0, 0, 22, 65, 0, 0, Math.PI * 2); p.stroke();
        const relSet = ((setD - hdg) + 360) % 360;
        p.save(); p.rotate(relSet * Math.PI / 180);
        p.strokeStyle = "#00dcff"; p.fillStyle = "#00dcff"; p.lineWidth = 5;
        p.beginPath(); p.moveTo(0, 85); p.lineTo(0, -85); p.stroke();
        p.beginPath(); p.moveTo(0, -100); p.lineTo(-12, -75); p.lineTo(12, -75); p.closePath(); p.fill();
        p.restore();
        p.fillStyle = "rgba(12, 15, 20, 0.85)"; p.fillRect(-65, -28, 130, 56);
        p.fillStyle = "#00dcff"; p.font = "bold 20px Consolas"; p.fillText(`${drift.toFixed(2)} kt`, 0, -10);
        p.fillStyle = "#ffffff"; p.font = "bold 13px Consolas"; p.fillText(`SET ${String(Math.round(setD)).padStart(3,"0")}°`, 0, 14);
        p.restore();
    };

    // 8. ТЕНЗОМЕТР ШТАГА (ЛЕВАЯ ДУГА) И POLAR% (ПРАВАЯ ДУГА)
    window.drawGauge8_LoadPolar = function(c, d) {
        const p = baseSetup(c); if (!p) return;
        const load = Number(d.load_kg||185), maxLoad = Number(d.max_load||250), pol = Number(d.polar_pct||96.4);
        p.lineCap = "round"; p.lineWidth = 12; p.strokeStyle = "#2d3746";
        p.beginPath(); p.arc(0, 0, 122, 110*Math.PI/180, 250*Math.PI/180); p.stroke();
        p.beginPath(); p.arc(0, 0, 122, -70*Math.PI/180, 70*Math.PI/180); p.stroke();
        const lr = Math.min(1, Math.max(0, load / maxLoad));
        const lCol = lr > 0.85 ? "#eb3241" : "#ffa500";
        p.strokeStyle = lCol; p.beginPath(); p.arc(0, 0, 122, (250 - 140*lr)*Math.PI/180, 250*Math.PI/180); p.stroke();
        const pr = Math.min(1.1, Math.max(0, pol / 100)) / 1.1;
        p.strokeStyle = "#00e676"; p.beginPath(); p.arc(0, 0, 122, -70*Math.PI/180, (-70 + 140*pr)*Math.PI/180); p.stroke();
        p.fillStyle = "#00e676"; p.font = "bold 28px Consolas"; p.fillText(`${pol.toFixed(1)}%`, 0, -35);
        p.fillStyle = "#8c9bb0"; p.font = "bold 10px Arial"; p.fillText("POLAR TARGET", 0, -10);
        p.fillStyle = lCol; p.font = "bold 22px Consolas"; p.fillText(`${Math.round(load)} kg`, 0, 25);
        p.fillStyle = "#8c9bb0"; p.font = "bold 10px Arial"; p.fillText("FORESTAY LOAD", 0, 48);
        p.restore();
    };
