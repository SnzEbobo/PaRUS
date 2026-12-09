<!-- Aider Studio repo map — auto-generated. Do not edit by hand. -->
# Repository Map

_27 files indexed · 0 summarized. Summaries, outlines (with line numbers) and metadata only — NOT file contents. To work on a file's actual code, `/read` or `/add` it by the path shown._

## .gitignore
- # Aider Studio (auto-added)

## all_code.txt
- (large file, 101763 KB — not indexed)

## firmware_esp32/firmware_esp32/main.cpp
- #include <WiFi.h>

## mobile_flutter/.github/workflows/build.yml
- name: Build PaRUS APK

## mobile_flutter/lib/main.dart
- import 'package:flutter/material.dart';

## mobile_flutter/lib/math/sailing_math.dart
- import 'dart:math';

## mobile_flutter/lib/services/telemetry_service.dart
- import 'dart:async';

## mobile_flutter/lib/ui/judge_coach_screen.dart
- import 'package:flutter/material.dart';

## mobile_flutter/lib/ui/racer_screen.dart
- import 'dart:async';

## mobile_flutter/pubspec.yaml
- name: parus_app

## mobile_flutter/racer_dashboard.dart
- import 'package:flutter/material.dart';

## mobile_flutter/sailing_math.dart
- import 'dart:math';

## PaRUS_V1.txt
- Сформируй сообщение с полноценным отчетом с  ключевые вводные  обсуждения (например, используемое…

## PaRUS.txt
- 1. Общая архитектура системы

## server_backend/app.js
- const map = L.map("map").setView([56.0850, 60.7500], 15);  ·L1
- const sat = L.tileLayer("https://server." + "https://arcgisonline.com{z}/{y}/{x}").addTo(map);  ·L2
- const osm = L.tileLayer("https://{s}.tile." + "openstreetmap.org/{z}/{x}/{y}.png");  ·L3
- function toggleLayer() { isSat ? (map.removeLayer(sat), osm.addTo(map)) : (map.removeLayer(osm), sat.addTo(map)); isSat = !isSat; }  ·L5
- const ws = new WebSocket("ws://" + location.host + "/ws/coach/coach_pc");  ·L7
- const markLayers = L.layerGroup().addTo(map), laylinesLayer = L.layerGroup().addTo(map);  ·L11
- const boatMarkers = {}, boatTracks = {}, colors = ["#38bdf8", "#f43f5e", "#a855f7", "#22c55e", "#eab308"];  ·L12
- function switchRoleView() {  ·L14
- const r = document.getElementById("viewRole").value;  ·L15
- const t = document.getElementById("placeTool");  ·L22

## server_backend/index.html
- <!DOCTYPE html>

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

## server_backend/server.py
- async def ws_end(ws: WebSocket, role: str, cid: str):  ·L15
- async def up_track(bid: str, file: UploadFile = File(...)):  ·L36
- async def get_tracks():  ·L41
- async def static_files(fname: str = "index.html"):  ·L45
- async def root():  ·L49

## server_backend/setup_map.py
- import urllib.request

## server_backend/sim_boat.py
- async def run():  ·L5

## server_backend/style.css
- body { margin: 0; font-family: sans-serif; display: flex; flex-direction: column; height: 100vh; …
