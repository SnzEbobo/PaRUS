<!-- Aider Studio repo map — auto-generated. Do not edit by hand. -->
# Repository Map

_49 files indexed · 0 summarized. Summaries, outlines (with line numbers) and metadata only — NOT file contents. To work on a file's actual code, `/read` or `/add` it by the path shown._

## .github/workflows/build.yml
- name: Build PaRUS APK

## .gitignore
- **/venv/

## all_code.txt
- (large file, 76778 KB — not indexed)

## all.txt
- This file is a merged representation of the entire codebase, combined into a single document by R…

## app-release.apk
- (large file, 52288 KB — not indexed)

## firmware_esp32/firmware_esp32/main.cpp
- #include <WiFi.h>

## mobile_flutter/lib/main.dart
- import 'package:flutter/material.dart'; import 'services/telemetry_service.dart'; import 'ui/race…

## mobile_flutter/lib/math/sailing_math.dart
- import 'dart:math'; class SailingMath { static const double R = 6371000.0; static double toRad(do…

## mobile_flutter/lib/services/telemetry_service.dart
- import 'dart:async';

## mobile_flutter/lib/services/telemetry_service.dart.bak
- import 'dart:async';

## mobile_flutter/lib/ui/judge_coach_screen.dart
- import 'dart:async'; import 'dart:convert'; import 'package:flutter/material.dart'; import 'packa…

## mobile_flutter/lib/ui/racer_screen.dart
- import 'dart:async';

## mobile_flutter/lib/ui/racer_screen.dart.bak
- import 'dart:async';

## mobile_flutter/pubspec.yaml
- name: parus_app

## neponyatki
- (empty)

## PaRUS_V1.txt
- Сформируй сообщение с полноценным отчетом с  ключевые вводные  обсуждения (например, используемое…

## PaRUS_V2.txt
- Изучи все доступные материалы на тему парусных гонок и судейства парусных гонок. изучи все сто на…

## PaRUS.txt
- 1. Общая архитектура системы

## progarezultat.txt
- Инструкция по работе с программой подсчета результатов парусных гонок спортивных и крейсерских яхт.

## PROMT1.txt
- Ты — ведущий архитектор морских телеметрических систем, судейских платформ (уровня SailGP LiveLin…

## SailingRaces/БланкПротеста.doc
- (document — metadata only, not loaded)
- Word document (legacy) · 70 KB · process with code, not by reading into context

## SailingRaces/МерительнаяДекларация.doc
- (document — metadata only, not loaded)
- Word document (legacy) · 79 KB · process with code, not by reading into context

## SailingRaces/languages.ini
- (binary or non-text file — not indexed)

## SailingRaces/SailingRacesFAQ.htm
- (binary or non-text file — not indexed)

## SailingRaces/SailingRacesPkg.htm
- (binary or non-text file — not indexed)

## SailingRaces/SailingRacesPpg.htm
- (binary or non-text file — not indexed)

## SailingRaces/sailingracesreadme.htm
- (binary or non-text file — not indexed)

## SailingRaces/unins000.dat
- (binary or non-text file — not indexed)

## server_backend/app.js
- const map = L.map("map").setView([56.0915, 60.7302], 15);  ·L6
- const osmLayer = L.tileLayer("https://core-renderer-tiles.maps.yandex.net/tiles?l=map&x={x}&y={y}&z={z}&scale=1&lang=ru_RU", {  ·L8
- const satLayer = L.tileLayer("https://arcgisonline.com{z}/{y}/{x}", {  ·L13
- function toggleMapLayer() {  ·L18
- const courseLayer = L.layerGroup().addTo(map);  ·L29
- const boatsLayer = L.layerGroup().addTo(map);  ·L30
- const replayLayer = L.layerGroup().addTo(map);  ·L31
- const R_EARTH = 6371000;  ·L33
- const toRad = (d) => (d * Math.PI) / 180;  ·L34
- const toDeg = (r) => ((r * 180) / Math.PI + 360) % 360;  ·L35

## server_backend/app.js.bak
- let appState = null;

## server_backend/database.py
- def get_db() -> sqlite3.Connection:  ·L32
- def create_emergency_backup() -> None:  ·L41
- def _generate_unique_pins() -> Dict[str, str]:  ·L49
- def init_db() -> None:  ·L63
- def get_boat_classes() -> Dict[str, Dict[str, Any]]:  ·L329
- def upsert_boat_class(name: str, spec: Dict[str, Any]) -> None:  ·L340

## server_backend/index.html
- <!DOCTYPE html><html lang="ru"><head><meta charset="UTF-8"><title>PaRUS SailGP / Регатаскоп</titl…

## server_backend/leaflet.css
- /* required styles */

## server_backend/leaflet.js
- /* @preserve

## server_backend/leaflet.tgz
- <html>

## server_backend/package-lock.json
- {

## server_backend/package.json
- {

## server_backend/saved_tracks/RUS-1045.json
- [{"lat": 56.0825, "lon": 60.749, "sog": 4.4, "cog": 35, "heel": 5, "rudder": -2}, {"lat": 56.0826…

## server_backend/saved_tracks/RUS-777.json
- [{"lat": 56.0825, "lon": 60.751, "sog": 4.1, "cog": 325, "heel": 7, "rudder": 3}, {"lat": 56.0826…

## server_backend/scoring_engine.py
- def transliterate_ru(text: str) -> str:  ·L49
- def normalize_penalty_code(raw: str) -> str:  ·L55
- def parse_hms_to_seconds(hms: str) -> float:  ·L67
- def format_seconds_hms(sec: float, dec_places: int = 0) -> str:  ·L84
- def compute_corrected_time(  ·L99
- def place_to_points(place: float, system: str, bonus_first: bool, custom_cfg: Dict[str, Any]) -> float:  ·L174
- def _calc_percent_penalty_points(  ·L200
- def validate_race_protocols(regatta_id: int, race_id: int) -> List[Dict[str, str]]:  ·L251
- def calculate_class_standings(regatta_id: int, class_id: int, sub_filter: Optional[str] = None) -> Dict[str, Any]:  ·L279
- def tiebreak_key(row: Dict[str, Any]):  ·L571

## server_backend/server.py
- def get_local_lan_ip() -> str:  ·L57
- def point_in_polygon(lat: float, lon: float, poly: List[List[float]]) -> bool:  ·L68
- def signed_dist_to_line_m(  ·L85
- class ConnectionManager:  ·L109
- def __init__(self) -> None:  ·L110
- async def connect(self, ws: WebSocket, role: str, client_id: str) -> None:  ·L114
- def disconnect(self, role: str, client_id: str) -> None:  ·L119
- async def send_to_role(self, role: str, msg: dict) -> None:  ·L124
- async def send_to_client(self, role: str, client_id: str, msg: dict) -> None:  ·L134
- async def broadcast_all(self, msg: dict) -> None:  ·L142

## server_backend/server.py.bak
- import os, json, gzip, time, sqlite3, csv, io

## server_backend/setup_map.py
- import urllib.request

## server_backend/sim_boat.py
- def post(u, d):  ·L3
- async def run():  ·L15

## server_backend/sim_optimist.py
- async def boat(bid,sail,lat,lon,tack):  ·L2
- async def main():  ·L16

## server_backend/style.css
- *{box-sizing:border-box;margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI…

## server_backend/update_ui.py
- import os

## server_backend/watchdog.ps1
- while($true){.\venv\scripts\python.exe server.py; sleep 2}

## web_dump.txt
- === server.py (15062 bytes) ===
