# Мастер-паспорт разделов, оболочек и схема проекта PaRUS v5.2 (V17)

Дата фиксации: 2026-12-27

## 1. Контур узлов и хранения
- ПК разработки: `C:\PaRUS_Clean\` (`server_backend\`, зеркальные `rules_base\`, `Documents\`, `trener_Docs\<nick>\`, архивы `C:\PaRUS_Backups\GOOD_V16\`, журналы `server_backend\logs\MASTER_AUDIT\`, репозиторий `SnzEbobo/PaRUS`, ветка `main`).
- Основной сервер (Infinix, Termux): `100.77.86.38:8000` (SSH `8022`, ADB `10978403C5101249`, `pydantic` v1 с веткой совместимости `PYDANTIC_V2` в `debrief_schemas_v52.py`).
- Горячий резерв (Meizu, Termux): `100.126.31.46` (SSH `8022`, ADB `411H2FF72237M`), удерживается в ожидании файлом `~/standby.flag`.

## 2. Рабочие пространства и инварианты
- Эфир (`index.html`, `style.css`, `app.js`, `v5_wake_trail.js`, `mobile_track_menu.js`): карта `CANVAS#.leaflet-zoom-animated`, верхняя кнопка `Старт / Стоп` управляет только стартовым таймером гонки (`/api/race/command`), `#parus-mob-trk-btn` видна только при ширине `<= 768 px`, кнопки симуляции и `Смена знака C` на Эфире запрещены.
- Судейка (`v5_workspace.js`, `v5_su_panel.js`, `v5_secretary_vfps.js`, `v5_secretary_stage12_ui.js`, `v5_measurer.js`): Стартовое судно ГК (`start_judge`, Протокол №2), Финишное судно ГК (`finish_judge`), Судья при участниках (пересадки), Секретарь ВФПС и Меритель.
- Тренерская (`#v5-modal-tabs` — ровно 2 кнопки в одном ряду):
  1. `Кабинет тренера` -> `coach_unified_shell.js` (`window.openUnifiedCoachShell`), 3 вкладки для 16 экипажных монотипов: `Разбор гонки и графики`, `Арсенал методов и БЗ`, `Личная карта настроек`.
  2. `Тренер РУ-Яхт` -> `rc_coach_standalone.js` (`window.openRcCoachWorkspace`), изолированный контур `MM`, `DF-65`, `F5-65`, `F5-E`, `F5-M`, `F5-10` (`A`, `B`, `FLG`, `FLF` в мм, `/api/v5/trener_docs/rc_rig_card`), не пересекается с `coach_telemetry_logs` и `Ebobo`.
- Слесарка (`v5_slesarka_sim.js`, `sim_fleet.py`): строго один экземпляр симуляции (`fcntl.flock` на `SIMULATION/sim_single.lock`, по умолчанию `Simulation_1`, выбор из `Simulation_1`, `Sim_10`, `ORIGINAL`), остановка во время работы сервера только кнопкой `Стоп` в Слесарке (`SIMULATION/stop.flag`).

## 3. Сквозная цепочка данных и контрактов
1. `rules_base/*.json` (`class_specs_v5.json`, `BASE_SAILING_MATH_1.json`, `drill_rules_matrix_v1.json`, `coach_field_experiments_v1.json`, `coach_realtime_methods_v1.json`, `rc_rig_tuning_dreyer_v1.json`, `kb_merilki_*.json`).
2. Python-ядро: `rules_class_specs.py` (не перезаписывает существующий `class_specs_v5.json`) -> `physics_telemetry_loop.py` (`build_full_telemetry_row`, мягкое насыщение `load_ratio > 1.4`, `sail_area_override` для Луч Мини `4.7 / 5.2 м²`) -> `sailing_physics_v2.py` (`classify_row_era`, `compute_dq_with_flags`, `diagnose_cohort_row`, `tack_break_even_shift_deg`, `attach_drills`, `build_engineering_debrief_response`) -> `debrief_schemas_v52.py` (`debrief_v5.2`, `DebriefRowItem`, `CoachNotes`, `GreenAnchor`).
3. SQLite `parus.db`: `coach_telemetry_logs` (22 столбца + 25 отсчётов крена), `coach_telemetry_meta`, `rig_ab_changes`, `post_finish_voice_notes`, `athlete_rpe_logs`, `prerace_wind_maps`, `stern_video_marks`.
4. Аудит и реестр ошибок: `server_backend\logs\MASTER_AUDIT\ERROR_HISTORY_REGISTRY.json` и `server_backend\logs\MASTER_AUDIT\AUDIT_TOTAL.JS`.
