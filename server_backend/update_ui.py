import os

BASE = r"C:\PaRUS\server_backend"

html_code = """<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PaRUS — Центр управления регатой</title>
    <link rel="stylesheet" href="/leaflet.css">
    <link rel="stylesheet" href="/style.css">
</head>
<body>
    <header class="topbar">
        <div class="brand">
            <span class="logo-dot" id="ws-dot"></span>
            <strong>PaRUS</strong>
            <span class="badge" id="fleet-count">Флот: 0</span>
        </div>

        <div class="control-group wind-box">
            <span>Ветер:</span>
            <select id="wind-mode" onchange="updateWind()">
                <option value="AUTO">АВТО (Знак 1→2)</option>
                <option value="MANUAL">РУЧНОЙ</option>
            </select>
            <input type="number" id="wind-dir" min="0" max="359" value="0" onchange="updateWind()">°
            <input type="number" id="wind-spd" min="0" max="50" step="0.5" value="8" onchange="updateWind()">уз
        </div>

        <div class="control-group timer-box">
            <span id="race-timer" class="timer-display">05:00</span>
            <button class="btn btn-primary" onclick="sendRaceCmd('START_TIMER', {seconds: 300})">Старт 5м</button>
            <button class="btn btn-warn" onclick="sendRaceCmd('SYNC_TIMER')">SYNC</button>
            <button class="btn btn-secondary" onclick="sendRaceCmd('RESET_RACE')">Сброс</button>
        </div>

        <div class="control-group">
            <button class="tab-btn active" data-tab="coach" onclick="switchTab('coach')">Тренер</button>
            <button class="tab-btn" data-tab="judge" onclick="switchTab('judge')">Судья / ППГ</button>
            <button class="tab-btn" data-tab="replay" onclick="switchTab('replay')">Разбор (Replay)</button>
            <button class="btn btn-secondary" onclick="toggleMapLayer()">Спутник / Карта</button>
        </div>
    </header>

    <div class="workspace">
        <aside class="sidebar">
            <div id="tab-coach" class="tab-content active">
                <div class="panel-section">
                    <h3>Управление флотом (4G)</h3>
                    <div class="btn-row">
                        <button class="btn btn-success" onclick="sendRaceCmd('REQUEST_ALL_TRACKS')">Выгрузить все треки</button>
                        <button class="btn btn-secondary" onclick="sendRaceCmd('WAKE_ALL_BOATS')">Разбудить</button>
                    </div>
                    <label class="checkbox-row">
                        <input type="checkbox" id="show-laylines" checked onchange="redrawCourse()"> Показывать лейнлайны (±45°)
                    </label>
                </div>
                <div class="panel-section">
                    <h3>Рейтинг по VMG и статус яхт</h3>
                    <div id="fleet-list" class="fleet-list"><div class="empty-hint">Ожидание подключения яхт...</div></div>
                </div>
            </div>

            <div id="tab-judge" class="tab-content">
                <div class="panel-section">
                    <h3>Установка дистанции (клик по карте)</h3>
                    <div class="mark-buttons">
                        <button class="btn btn-mark" id="pick-rc_boat" onclick="startPickMark('rc_boat')">Судно ГК</button>
                        <button class="btn btn-mark" id="pick-start_pin" onclick="startPickMark('start_pin')">Старт. буй</button>
                        <button class="btn btn-mark" id="pick-mark_1" onclick="startPickMark('mark_1')">Знак 1 (Верх)</button>
                        <button class="btn btn-mark" id="pick-mark_2" onclick="startPickMark('mark_2')">Знак 2 (Низ)</button>
                    </div>
                    <div id="pick-status" class="pick-hint">Нажмите кнопку знака и кликните на карте</div>
                </div>

                <div class="panel-section">
                    <h3>Инспектор ППГ (RRS 2025–2028)</h3>
                    <div class="rrs-selectors">
                        <select id="rrs-boat-a" onchange="updateRrsAnalysis()"><option value="">Яхта А...</option></select>
                        <select id="rrs-boat-b" onchange="updateRrsAnalysis()"><option value="">Яхта Б...</option></select>
                    </div>
                    <div id="rrs-output" class="rrs-box">Выберите две яхты для замера дистанции в корпусах (2.3м), галсов (Пр. 10) и зоны знака (Пр. 18).</div>
                </div>

                <div class="panel-section">
                    <div class="section-header">
                        <h3>Протокол ВФПС</h3>
                        <a href="/api/export_vfps" class="btn btn-primary btn-sm" download>CSV ВФПС</a>
                    </div>
                    <div class="table-wrap">
                        <table class="vfps-table">
                            <thead><tr><th>Парус</th><th>Рулевой / ID</th><th>Код</th><th>Место</th></tr></thead>
                            <tbody id="vfps-tbody"></tbody>
                        </table>
                    </div>
                </div>
            </div>

            <div id="tab-replay" class="tab-content">
                <div class="panel-section">
                    <div class="section-header">
                        <h3>Архив треков</h3>
                        <button class="btn btn-secondary btn-sm" onclick="loadTrackList()">Обновить</button>
                    </div>
                    <div id="tracks-archive" class="tracks-archive">Нажмите обновить...</div>
                    <button class="btn btn-primary full-width" onclick="loadSelectedTracks()">Загрузить выбранные в плеер</button>
                </div>
            </div>
        </aside>

        <main class="map-container">
            <div id="map"></div>
            <div id="replay-bar" class="replay-bar hidden">
                <button class="btn btn-primary" id="replay-play-btn" onclick="toggleReplayPlay()">Старт</button>
                <select id="replay-speed">
                    <option value="1">1x</option>
                    <option value="2">2x</option>
                    <option value="5" selected>5x</option>
                    <option value="10">10x</option>
                </select>
                <input type="range" id="replay-slider" min="0" max="100" value="0" oninput="seekReplay(this.value)">
                <span id="replay-time" class="replay-time">00:00:00</span>
                <button class="btn btn-secondary btn-sm" onclick="closeReplay()">X</button>
            </div>
        </main>
    </div>

    <script src="/leaflet.js"></script>
    <script src="/app.js"></script>
</body>
</html>
"""

with open(os.path.join(BASE, "index.html"), "w", encoding="utf-8") as f:
    f.write(html_code)

print("HTML успешно записан!")