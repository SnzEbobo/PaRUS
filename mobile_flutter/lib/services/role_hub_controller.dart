import 'dart:async';
import 'dart:convert';
import 'package:battery_plus/battery_plus.dart';
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:speech_to_text/speech_to_text.dart';
import 'telemetry_service.dart';
enum ParusRoleView { racer, kids, coach, judge, course }
class RoleHubController extends ChangeNotifier {
  final TelemetryService service;
  final SpeechToText _speech = SpeechToText();
  final Battery _battery = Battery();
  ParusRoleView view = ParusRoleView.coach;
  bool listening = false;
  String lastVoice = "";
  int sleepScore = 4, coldScore = 4, focusScore = 4, rpeScore = 3;
  int batteryPct = 100;
  bool get ecoMode => batteryPct <= 20;
  int get pollSeconds => ecoMode ? 12 : 4;
  String activeNode = "100.126.31.46:8000";
  int activePingMs = 0;
  int calibSecLeft = 0;
  int calibLeg = 0;
  double leg1AvgKts = 0, leg2AvgKts = 0, estDriftKts = 0;
  Timer? _calibTimer;
  RoleHubController(this.service);
  void setView(ParusRoleView v) { view = v; notifyListeners(); }
  Future<void> refreshHealth() async {
    try { batteryPct = await _battery.batteryLevel; } catch (_) {}
    const nodes = ["100.126.31.46:8000", "100.77.86.38:8000", "100.101.231.50:8000"];
    for (final h in nodes) {
      final sw = Stopwatch()..start();
      try {
        final r = await http.get(Uri.parse("http://$h/api/v5/pro_analytics/OPTI_101")).timeout(const Duration(seconds: 2));
        if (r.statusCode == 200) { activeNode = h; activePingMs = sw.elapsedMilliseconds; break; }
      } catch (_) {}
    }
    notifyListeners();
  }
  Future<void> toggleVoiceLog() async {
    if (listening) { await _speech.stop(); listening = false; notifyListeners(); return; }
    final ok = await _speech.initialize();
    if (!ok) { lastVoice = "Микрофон недоступен"; notifyListeners(); return; }
    listening = true;
    notifyListeners();
    await _speech.listen(localeId: "ru_RU", onResult: (res) {
      lastVoice = res.recognizedWords;
      if (res.finalResult && lastVoice.trim().isNotEmpty) { parseAndQueueVoice(lastVoice); listening = false; }
      notifyListeners();
    });
  }
  void parseAndQueueVoice(String text) {
    final low = text.toLowerCase();
    final numMatch = RegExp(r"\b(\d{2,4})\b").firstMatch(low);
    final sail = numMatch != null ? "RUS ${numMatch.group(1)}" : service.sailNumber;
    final isZone = low.contains("зон") || low.contains("18") || low.contains("3l");
    final code = isZone ? "RRS 18 (3L)" : "RRS 42";
    service.offlineRule42Queue.add({"sail_number": sail, "race_name": "Гонка ${service.raceNumber}", "judge_name": "voice", "flag_num": isZone ? 1 : 2, "action_taken": "$code: $text"});
    service.flushRule42Queue();
  }
  Future<void> saveCheckin() async {
    final rec = {"sail": service.sailNumber, "sleep": sleepScore, "cold": coldScore, "focus": focusScore, "rpe": rpeScore, "ts": DateTime.now().toIso8601String()};
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString("last_rpe_checkin", jsonEncode(rec));
    try { await http.post(service.buildHttpUri("/api/v5/athlete/rpe"), headers: {"Content-Type": "application/json"}, body: jsonEncode(rec)).timeout(const Duration(seconds: 3)); } catch (_) {}
    notifyListeners();
  }
  void startLagCalibrationLeg(int leg, double currentKts) {
    _calibTimer?.cancel();
    calibLeg = leg;
    calibSecLeft = 90;
    if (leg == 1) { leg1AvgKts = currentKts; } else { leg2AvgKts = currentKts; estDriftKts = ((leg1AvgKts - leg2AvgKts).abs() * 0.5); }
    _calibTimer = Timer.periodic(const Duration(seconds: 1), (t) {
      if (calibSecLeft <= 1) { t.cancel(); calibSecLeft = 0; } else { calibSecLeft -= 1; }
      notifyListeners();
    });
    notifyListeners();
  }
  String get kidsSimpleCue {
    if (service.inZone3Loa) return "Зона знака: держи внутреннее место спокойно";
    if (service.heelDeg.abs() > 16) return "Выровняй лодку: сядь чуть дальше на борт";
    if (service.rudderDeg.abs() > 7) return "Меньше руля: веди лодку креном";
    return "Ровный ход! Смотри вперёд на порыв";
  }
  @override
  void dispose() { _calibTimer?.cancel(); super.dispose(); }
}
