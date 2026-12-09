<!-- Aider Studio repo map — auto-generated. Do not edit by hand. -->
# Repository Map

_27 files indexed · 0 summarized. Summaries, outlines (with line numbers) and metadata only — NOT file contents. To work on a file's actual code, `/read` or `/add` it by the path shown._

## .github/workflows/build.yml
- name: Build PaRUS APK

## .gitignore
- **/venv/

## all_code.txt
- (large file, 101763 KB — not indexed)

## app-release.apk
- (large file, 42075 KB — not indexed)

## firmware_esp32/firmware_esp32/main.cpp
- #include <WiFi.h>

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

## PaRUS_V1.txt
- Сформируй сообщение с полноценным отчетом с  ключевые вводные  обсуждения (например, используемое…

## PaRUS.txt
- 1. Общая архитектура системы

## server_backend/app.js
- const map = L.map("map").setView([56.0845, 60.7642], 15);  ·L6
- const osmLayer = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {  ·L8
- const satLayer = L.tileLayer("https://arcgisonline.com{z}/{y}/{x}", {  ·L13
- function toggleMapLayer() {  ·L18
- const courseLayer = L.layerGroup().addTo(map);  ·L29
- const boatsLayer = L.layerGroup().addTo(map);  ·L30
- const replayLayer = L.layerGroup().addTo(map);  ·L31
- const R_EARTH = 6371000;  ·L33
- const toRad = (d) => (d * Math.PI) / 180;  ·L34
- const toDeg = (r) => ((r * 180) / Math.PI + 360) % 360;  ·L35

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
- *{box-sizing:border-box;margin:0;padding:0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI…

## server_backend/update_ui.py
- import os
