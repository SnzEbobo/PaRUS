(function() {
    window.drawWindDialCanvas = function(canvas, d) {
        if (!canvas) return;
        const ctx = canvas.getContext("2d"), w = canvas.width, h = canvas.height, r = Math.min(w, h) * 0.44;
        const awa = Number(d.awa || 32), twa = Number(d.twa || 42), aws = Number(d.aws || 14.5), tws = Number(d.tws || 11.2);
        ctx.clearRect(0, 0, w, h);
        ctx.save(); ctx.translate(w / 2, h / 2);

        ctx.fillStyle = "#0c0f14"; ctx.beginPath(); ctx.arc(0, 0, r + 8, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = "#323c4b"; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.stroke();

        // Сектора бейдевинда (20..50 град)
        ctx.lineWidth = 8;
        ctx.strokeStyle = "rgba(0, 210, 100, 0.75)";
        ctx.beginPath(); ctx.arc(0, 0, r - 6, (-90 + 20) * Math.PI / 180, (-90 + 50) * Math.PI / 180); ctx.stroke();
        ctx.strokeStyle = "rgba(235, 50, 65, 0.75)";
        ctx.beginPath(); ctx.arc(0, 0, r - 6, (-90 - 50) * Math.PI / 180, (-90 - 20) * Math.PI / 180); ctx.stroke();

        // Шкала каждые 10 град
        ctx.font = "bold 9px Arial"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        for (let deg = 0; deg < 360; deg += 10) {
            ctx.save(); ctx.rotate(deg * Math.PI / 180);
            const maj = deg % 30 === 0;
            ctx.strokeStyle = maj ? "#ffffff" : "#6e7887"; ctx.lineWidth = maj ? 2 : 1;
            ctx.beginPath(); ctx.moveTo(0, -r); ctx.lineTo(0, -r + (maj ? 12 : 6)); ctx.stroke();
            if (maj && deg !== 0) {
                ctx.fillStyle = "#cbd5e1";
                ctx.fillText(String(deg <= 180 ? deg : 360 - deg), 0, -r + 20);
            }
            ctx.restore();
        }

        // Маркер TWA (синий треугольник)
        ctx.save(); ctx.rotate(twa * Math.PI / 180);
        ctx.fillStyle = "#00aaff"; ctx.beginPath(); ctx.moveTo(0, -r + 12); ctx.lineTo(-7, -r - 2); ctx.lineTo(7, -r - 2); ctx.closePath(); ctx.fill();
        ctx.restore();

        // Стрелка AWA (оранжевая)
        ctx.save(); ctx.rotate(awa * Math.PI / 180);
        ctx.fillStyle = "#ff9600"; ctx.beginPath(); ctx.moveTo(0, -r + 8); ctx.lineTo(-6, 16); ctx.lineTo(6, 16); ctx.closePath(); ctx.fill();
        ctx.restore();

        // Центральный дисплей
        ctx.fillStyle = "#141820"; ctx.beginPath(); ctx.arc(0, 0, r * 0.48, 0, Math.PI * 2); ctx.fill();
        ctx.strokeStyle = "#3c4655"; ctx.lineWidth = 1.5; ctx.stroke();

        ctx.fillStyle = "#ffa500"; ctx.font = "bold 11px Consolas, monospace";
        ctx.fillText(`AWA ${Math.abs(Math.round(awa))}°`, 0, -r * 0.22);
        ctx.fillStyle = "#ffffff"; ctx.font = "bold 18px Consolas, monospace";
        ctx.fillText(aws.toFixed(1), 0, 2);
        ctx.fillStyle = "#00b4ff"; ctx.font = "bold 10px Consolas, monospace";
        ctx.fillText(`TWS ${tws.toFixed(1)}`, 0, r * 0.24);
        ctx.restore();
    };

    window.drawNavDialCanvas = function(canvas, d) {
        if (!canvas) return;
        const ctx = canvas.getContext("2d"), w = canvas.width, h = canvas.height, r = Math.min(w, h) * 0.44;
        const hdg = Number(d.hdg || 0), cog = Number(d.cog || 0), twd = Number(d.twd || 0);
        const bs = Number(d.bs || 6.2), sog = Number(d.sog || 6.4), vmg = Number(d.vmg || 4.8), heel = Number(d.heel || 12);
        ctx.clearRect(0, 0, w, h);
        ctx.save(); ctx.translate(w / 2, h / 2);

        ctx.fillStyle = "#0c0f14"; ctx.beginPath(); ctx.arc(0, 0, r + 8, 0, Math.PI * 2); ctx.fill();

        // Вращающаяся картушка компаса
        ctx.save(); ctx.rotate(-hdg * Math.PI / 180);
        const card = { 0: "N", 90: "E", 180: "S", 270: "W" };
        ctx.font = "bold 9px Arial"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        for (let deg = 0; deg < 360; deg += 10) {
            ctx.save(); ctx.rotate(deg * Math.PI / 180);
            const maj = deg % 30 === 0;
            ctx.strokeStyle = deg === 0 ? "#eb3241" : (maj ? "#ffffff" : "#6e7887");
            ctx.lineWidth = maj ? 2 : 1;
            ctx.beginPath(); ctx.moveTo(0, -r); ctx.lineTo(0, -r + (maj ? 12 : 6)); ctx.stroke();
            if (maj) {
                ctx.fillStyle = deg === 0 ? "#eb3241" : "#cbd5e1";
                ctx.fillText(card[deg] || String(deg / 10).padStart(2, "0"), 0, -r + 20);
            }
            ctx.restore();
        }
        // TWD на картушке
        ctx.save(); ctx.rotate(twd * Math.PI / 180);
        ctx.fillStyle = "#00c8ff"; ctx.beginPath(); ctx.moveTo(0, -r + 12); ctx.lineTo(-6, -r - 2); ctx.lineTo(6, -r - 2); ctx.closePath(); ctx.fill();
        ctx.restore();
        // COG линия
        ctx.save(); ctx.rotate(cog * Math.PI / 180);
        ctx.strokeStyle = "#ffc800"; ctx.lineWidth = 2.5; ctx.beginPath(); ctx.moveTo(0, -r); ctx.lineTo(0, -r + 16); ctx.stroke();
        ctx.restore();
        ctx.restore();

        // Курсовая черта (Lubber line)
        ctx.strokeStyle = "#ff5000"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(0, -r - 5); ctx.lineTo(0, -r + 14); ctx.stroke();

        // Дуга креномера снизу
        const hr = r * 0.76;
        ctx.strokeStyle = "#283240"; ctx.lineWidth = 5; ctx.beginPath(); ctx.arc(0, 0, hr, 45 * Math.PI / 180, 135 * Math.PI / 180); ctx.stroke();
        ctx.save(); ctx.rotate(-heel * Math.PI / 180);
        ctx.fillStyle = Math.abs(heel) > 25 ? "#eb3241" : "#00e676";
        ctx.beginPath(); ctx.arc(0, hr, 5, 0, Math.PI * 2); ctx.fill();
        ctx.restore();

        // Цифры в центре
        ctx.fillStyle = "#ffffff"; ctx.font = "bold 13px Consolas, monospace";
        ctx.fillText(`${String(Math.round(hdg)).padStart(3, "0")}°`, 0, -r * 0.34);
        ctx.fillStyle = "#00e676"; ctx.font = "bold 22px Consolas, monospace";
        ctx.fillText(bs.toFixed(2), 0, -2);
        ctx.fillStyle = "#a0afc3"; ctx.font = "bold 9.5px Consolas, monospace";
        ctx.fillText(`SOG ${sog.toFixed(1)} | VMG ${vmg.toFixed(1)}`, 0, r * 0.24);
        ctx.fillStyle = "#8c9bb0"; ctx.font = "9px Consolas, monospace";
        ctx.fillText(`HEEL ${Math.abs(Math.round(heel))}°`, 0, r * 0.46);
        ctx.restore();
    };
})();
