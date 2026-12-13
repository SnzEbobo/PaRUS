# ПАСПОРТ И КОНТЕКСТ ПРОЕКТА «PaRUS v3.0»
Локация: оз. Синара, г. Снежинск, Челябинская обл. | Стек: FastAPI + WebSockets + SQLite (WAL) + Leaflet AR + Flutter (Android)

## 1. АРХИТЕКТУРА И ФАЙЛОВАЯ СТРУКТУРА
- `C:\PaRUS\server_backend\server.py` — ядро FastAPI, WebSockets (`/ws/racer/{client_id}`, `/ws/judge/{judge_id}`), REST API Офиса регаты, управление таймером и знаками.
- `C:\PaRUS\server_backend\database.py` — SQLite (`regatta.db`) в режиме `PRAGMA journal_mode=WAL`, `timeout=30.0`.
- `C:\PaRUS\server_backend\scoring_engine.py` — расчёт очков по ППГ 2025–2028 (Приложение А), топологическая проверка «Правила верёвочки» (`check_string_rule` -> код `NSC`), экспорт в CSV (ВФПС / SailingRaces), HTML и MS Word (`.docx`).
- `C:\PaRUS\server_backend\sim_boat.py` — отказоустойчивый эмулятор гоночного дня (серии по 10 гонок, флаги Пр. 30 `P -> I -> Z -> U -> BLACK`, оправдание `OCS` по Пр. 29.1, автозапись протоколов).
- `C:\PaRUS\server_backend\index.html`, `style.css`, `app.js` — веб-терминал ГК с тактической картой, 3D-наклоном (`Pitch`), эфирной графикой SailGP LiveLine и 5-вкладочным Офисом регаты (аналог SailingRaces 1.13.96).
- `C:\PaRUS\mobile_flutter\lib\` — Android-клиент (`main.dart`, `services/telemetry_service.dart`, `ui/racer_screen.dart`, `ui/judge_coach_screen.dart`). Сборка APK через `.github/workflows/build.yml` (`compileSdk = 36`, `file_picker: ^13.6.1`, без `flutter_ringtone_player`).

## 2. ЖЁСТКИЕ ПРАВИЛА ЯДРА И ПРЕДОТВРАЩЕНИЯ ОШИБОК
1. **Правки кода:** Все изменения вносить только через локальные Python-скрипты (`repair.py` / `build_clean_app.py`) с обязательной проверкой `python -m py_compile` и `node --check app.js` до перезапуска.
2. **Порт 8000:** Перед запуском `server.py` принудительно освобождать порт: `Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }`.
3. **Маршруты FastAPI:** Статические пути (`/api/all_regattas`) объявлять строго выше параметрических (`/api/regattas/{regatta_id}`).
4. **Жизненный цикл треков:** Во время регаты треки хранятся в `live_trail_history` (передаются в `STATE_UPDATE.trails`, не пропадают при F5); при `POST /api/regatta/stop` очищаются с сервера; полные треки бессрочно хранятся на телефонах в `.jsonl` и подгружаются по запросу.
5. **PIN-код регаты:** Фиксируется на текущие календарные сутки (`YYYY-MM-DD`) и не меняется при сбоях/перезапусках сервера до 00:00.
6. **Габариты на карте (строгий масштаб `metersToPx`):** Суда ГК — `5.0 м × 2.0 м` (высота `2.5 м`); буи — диаметр `0.5 м` (высота `0.4 м`); яхты — по `LOA` класса («Оптимист» `2.31 м`); зона знака `3 × LOA` — по самой маленькой яхте, ближайшей к знаку.

## 3. ТЕКУЩИЙ БЭКЛОГ ИСПРАВЛЕНИЙ (СЛЕДУЮЩИЙ ШАГ)
1. **Сервер (`server.py`, `scoring_engine.py`):**
   - Суточный PIN-код (привязка к дате дня в БД, без перегенерации при рестарте).
   - Починка `PATCH /api/regattas/{id}` (кнопка «Применить и сохранить настройки»), `POST /api/regattas/{id}/entries/extended` («+ Добавить участника»), `GET /api/regattas/{id}/swap_table` («Таблица пересадки экипажей»).
   - Устранение `404 Not Found` на вкладке «3. Гонки и 4 Протокола» и пустой страницы при скачивании `.docx` (`export_standings_docx`).
   - Рабочий API архива треков дня и подгрузки треков с телефонов.
2. **Фронтенд (`app.js`, `style.css`):**
   - Фиксация плашки `RACE 1 · STARTING` и левого верхнего HUD (убрать съезжание вверх).
   - Сворачиваемые списки флотов в «Цепочке дистанций и Флот» с чекбоксом видимости на карте (скрытие с карты не отключает трекинг и подсчёт очков).
   - Точный масштаб судов ГК (`5×2×2.5 м`), буёв (`0.5×0.4 м`), яхт по `LOA` и динамический радиус зоны `3×LOA` по наименьшей яхте у знака.
   - Автовосстановление WS-соединения и дозапрос потерянных точек трека с клиентов при сбоях сети.
