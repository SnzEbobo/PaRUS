import urllib.request

# Собираем ссылки по частям, чтобы ничего не обрезалось
host = "https://cloudflare.com"
print("Скачиваю файлы карты...")
urllib.request.urlretrieve(host + "leaflet.css", "leaflet.css")
urllib.request.urlretrieve(host + "leaflet.js", "leaflet.js")

# Записываем правильный index.html со спутниковыми снимками оз. Синара
sat_url = "https://arcgisonline.com{z}/{y}/{x}"
osm_url = "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"

html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
    <title>PaRUS — Спутниковая карта регаты</title>
    <meta charset="utf-8" />
    <link rel="stylesheet" href="/leaflet.css" />
    <script src="/leaflet.js"></script>
    <style>
        body {{ margin: 0; font-family: sans-serif; display: flex; height: 100vh; background: #0f172a; color: white; }}
        #map {{ flex: 3; height: 100%; }}
        #sidebar {{ flex: 1; min-width: 300px; padding: 20px; background: #111827; overflow-y: auto; }}
        h2, h3 {{ margin-top: 0; color: #38bdf8; }}
        .panel-box {{ background: #1e293b; padding: 12px; border-radius: 8px; margin-bottom: 15px; }}
        input {{ width: 90%; padding: 6px; margin-top: 4px; background: #0f172a; border: 1px solid #475569; color: white; }}
        button {{ width: 100%; padding: 10px; margin-top: 10px; background: #0284c7; color: white; border: none; border-radius: 6px; cursor: pointer; font-weight: bold; }}
        .btn-red {{ background: #dc2626; }}
        .boat-card {{ background: #0f172a; padding: 12px; margin-top: 10px; border-radius: 6px; border-left: 4px solid #38bdf8; }}
    </style>
</head>
<body>
    <div id="map"></div>
    <div id="sidebar">
        <h2>PaRUS | Снежинск</h2>
        <div class="panel-box">
            <h3>Ветер и Лейнлайны</h3>
            <label>Направление ветра (°):</label>
            <input type="number" id="windDir" value="180">
            <button onclick="drawLaylines()">Обновить ветер</button>
        </div>
        <h3>Яхты на воде (<span id="boat-count">0</span>):</h3>
        <div id="boats-list">Ожидание данных...</div>
    </div>

    <script>
        const map = L.map('map').setView([56.0815, 60.7320], 15);
        const sat = L.tileLayer('{sat_url}', {{ attribution: 'Esri Satellite' }}).addTo(map);
        const osm = L.tileLayer('{osm_url}', {{ attribution: 'OpenStreetMap' }});
        L.control.layers({{ "Спутник": sat, "Схема": osm }}).addTo(map);

        const ws = new WebSocket(`ws://${{location.host}}/ws/coach/coach_pc`);
        const markers = {{}}, tracks = {{}};
        let laylines = L.layerGroup().addTo(map);
        const mark1 = [56.0845, 60.7320];

        L.circleMarker(mark1, {{ radius: 8, color: '#f59e0b', fillColor: '#fbbf24', fillOpacity: 1 }})
            .addTo(map).bindTooltip("ЗНАК 1", {{ permanent: true }});

        function destPoint(lat, lon, brng, dist) {{
            const R = 6371e3, p1 = lat*Math.PI/180, l1 = lon*Math.PI/180, t = brng*Math.PI/180;
            const p2 = Math.asin(Math.sin(p1)*Math.cos(dist/R) + Math.cos(p1)*Math.sin(dist/R)*Math.cos(t));
            const l2 = l1 + Math.atan2(Math.sin(t)*Math.sin(dist/R)*Math.cos(p1), Math.cos(dist/R)-Math.sin(p1)*Math.sin(p2));
            return [p2*180/Math.PI, l2*180/Math.PI];
        }}

        function drawLaylines() {{
            laylines.clearLayers();
            const dir = parseInt(document.getElementById('windDir').value) || 180;
            L.polyline([mark1, destPoint(mark1[0], mark1[1], (dir+135)%360, 800)], {{ color: '#ef4444', weight: 3, dashArray: '8,8' }}).addTo(laylines);
            L.polyline([mark1, destPoint(mark1[0], mark1[1], (dir+225)%360, 800)], {{ color: '#22c55e', weight: 3, dashArray: '8,8' }}).addTo(laylines);
        }}
        drawLaylines();

        function requestTrack(id) {{
            ws.send(JSON.stringify({{ type: "request_full_track", target_id: id }}));
            alert("Запрос на трек отправлен: " + id);
        }}

        ws.onmessage = (e) => {{
            const msg = JSON.parse(e.data);
            if (msg.type === "state_update") {{
                const boats = msg.data.boats;
                const list = document.getElementById("boats-list");
                const ids = Object.keys(boats);
                document.getElementById("boat-count").innerText = ids.length;
                list.innerHTML = ids.length ? "" : "Ожидание данных...";

                for (const [id, b] of Object.entries(boats)) {{
                    const pos = [b.lat, b.lon];
                    if (!markers[id]) {{
                        markers[id] = L.circleMarker(pos, {{ radius: 7, color: '#fff', fillColor: '#0284c7', fillOpacity: 1 }}).addTo(map).bindTooltip(id, {{ permanent: true }});
                        tracks[id] = L.polyline([pos], {{ color: '#38bdf8', weight: 3 }}).addTo(map);
                    }} else {{
                        markers[id].setLatLng(pos);
                        tracks[id].addLatLng(pos);
                    }}
                    list.innerHTML += `<div class="boat-card"><b>⛵ ${{id}}</b><br>Скорость: ${{b.sog}} узл. | Курс: ${{b.cog}}°<br>Крен: ${{b.heel}}° | Руль: ${{b.rudder}}°<button class="btn-red" onclick="requestTrack('${{id}}')">Скачать трек</button></div>`;
                }}
            }}
        }};
    </script>
</body>
</html>"""

with open("index.html", "w", encoding="utf-8") as f:
    f.write(html)

print("Готово! Файлы leaflet.css, leaflet.js и index.html успешно созданы.")