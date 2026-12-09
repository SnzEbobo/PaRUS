import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import '../services/telemetry_service.dart';

class JudgeCoachScreen extends StatefulWidget {
  final String serverIp;
  final String role;
  const JudgeCoachScreen({super.key, required this.serverIp, required this.role});

  @override
  State<JudgeCoachScreen> createState() => _JudgeCoachScreenState();
}

class _JudgeCoachScreenState extends State<JudgeCoachScreen> {
  late TelemetryService _telemetry;
  final _boatReqCtrl = TextEditingController(text: 'RUS-1045');
  String _status = 'Готов к работе на воде';

  @override
  void initState() {
    super.initState();
    _telemetry = TelemetryService(serverIp: widget.serverIp, boatId: '${widget.role}_phone');
    _telemetry.connect(widget.role);
  }

  Future<void> _pingMark(String key, String label) async {
    setState(() => _status = 'Определение GPS для: $label...');
    final pos = await Geolocator.getCurrentPosition(locationSettings: const LocationSettings(accuracy: LocationAccuracy.bestForNavigation));
    final marks = Map<String, dynamic>.from(_telemetry.courseMarks);
    marks[key] = [pos.latitude, pos.longitude];
    _telemetry.sendCourseUpdate(marks, 'auto', 180);
    setState(() => _status = 'Установлено: $label (${pos.latitude.toStringAsFixed(5)}, ${pos.longitude.toStringAsFixed(5)})');
  }

  @override
  Widget build(BuildContext context) {
    final isJudge = widget.role == 'judge';
    return Scaffold(
      appBar: AppBar(title: Text(isJudge ? 'PaRUS | Судья ГК' : 'PaRUS | Тренер'), backgroundColor: Colors.black, foregroundColor: Colors.white),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Container(padding: const EdgeInsets.all(12), color: Colors.amber.shade100, child: Text(_status, style: const TextStyle(fontWeight: FontWeight.bold))),
          const SizedBox(height: 16),
          if (isJudge) ...[
            ElevatedButton(onPressed: () => _pingMark('rc_boat', 'Судно ГК'), child: const Text('ПИНГ: СУДНО ГК (Правый старт)')),
            ElevatedButton(onPressed: () => _pingMark('pin_end', 'Стартовый буй'), child: const Text('ПИНГ: СТАРТОВЫЙ БУЙ (Левый старт)')),
            ElevatedButton(onPressed: () => _pingMark('mark_1', 'Знак 1 (Верхний)'), child: const Text('ПИНГ: ЗНАК 1 (Верхний)')),
            ElevatedButton(onPressed: () => _pingMark('mark_2', 'Знак 2 (Нижний)'), child: const Text('ПИНГ: ЗНАК 2 (Нижний)')),
          ] else ...[
            TextField(controller: _boatReqCtrl, decoration: const InputDecoration(labelText: 'Номер паруса для выгрузки трека')),
            const SizedBox(height: 10),
            ElevatedButton(
              style: ElevatedButton.styleFrom(backgroundColor: Colors.red.shade700, foregroundColor: Colors.white),
              onPressed: () {
                _telemetry.requestBoatTrack(_boatReqCtrl.text.trim());
                setState(() => _status = 'Команда выгрузки отправлена на ${_boatReqCtrl.text}');
              },
              child: const Text('СКАЧАТЬ ТРЕК С ЯХТЫ И ОСТАНОВИТЬ ЭФИР'),
            ),
          ],
        ]),
      ),
    );
  }
}