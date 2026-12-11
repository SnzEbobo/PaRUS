import 'dart:convert';
import 'dart:io';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'math/sailing_math.dart';
import 'services/telemetry_service.dart';
import 'ui/racer_screen.dart';
import 'ui/judge_coach_screen.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final service = TelemetryService();
  await service.loadProfile();
  runApp(ParusApp(service: service));
}

class ParusApp extends StatelessWidget {
  final TelemetryService service;
  const ParusApp({super.key, required this.service});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'PaRUS',
      debugShowCheckedModeBanner: false,
      theme: ThemeData.dark().copyWith(
        scaffoldBackgroundColor: const Color(0xFF070B14),
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF0284C7), brightness: Brightness.dark),
      ),
      home: HomeSetupScreen(service: service),
    );
  }
}

class HomeSetupScreen extends StatefulWidget {
  final TelemetryService service;
  const HomeSetupScreen({super.key, required this.service});

  @override
  State<HomeSetupScreen> createState() => _HomeSetupScreenState();
}

class _HomeSetupScreenState extends State<HomeSetupScreen> {
  final _pinCtrl = TextEditingController();
  late TextEditingController _hostCtrl;
  late TextEditingController _portCtrl;
  late TextEditingController _helmCtrl;
  late TextEditingController _vfpsCtrl;
  late TextEditingController _schoolCtrl;
  late TextEditingController _coachCtrl;
  late TextEditingController _sailCtrl;

  late String _selectedClass;
  late String _mountMode;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    final s = widget.service;
    _hostCtrl = TextEditingController(text: s.serverHost);
    _portCtrl = TextEditingController(text: s.serverPort);
    _helmCtrl = TextEditingController(text: s.helmName);
    _vfpsCtrl = TextEditingController(text: s.vfpsId);
    _schoolCtrl = TextEditingController(text: s.clubSchool);
    _coachCtrl = TextEditingController(text: s.coachName);
    _sailCtrl = TextEditingController(text: s.sailNumber);
    _selectedClass = s.boatClass;
    _mountMode = s.mountMode;
  }

  @override
  void dispose() {
    _pinCtrl.dispose();
    _hostCtrl.dispose();
    _portCtrl.dispose();
    _helmCtrl.dispose();
    _vfpsCtrl.dispose();
    _schoolCtrl.dispose();
    _coachCtrl.dispose();
    _sailCtrl.dispose();
    super.dispose();
  }

  Future<void> _persistProfile() async {
    await widget.service.saveProfile(
      host: _hostCtrl.text,
      port: _portCtrl.text,
      helm: _helmCtrl.text,
      vfps: _vfpsCtrl.text,
      school: _schoolCtrl.text,
      coach: _coachCtrl.text,
      sail: _sailCtrl.text,
      bClass: _selectedClass,
      mount: _mountMode,
    );
  }

  Future<void> _enterByPin() async {
    final pin = _pinCtrl.text.trim();
    if (pin.length != 4) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Введите 4-значный PIN-код регаты или роли')));
      return;
    }
    setState(() => _busy = true);
    await _persistProfile();
    final ok = await widget.service.loginWithPin(pin, customHost: _hostCtrl.text);
    setState(() => _busy = false);

    if (!ok) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(widget.service.statusMessage)));
      }
      return;
    }

    final isRacer = widget.service.role == 'racer';
    await widget.service.startSession(lockForRace: isRacer);
    if (!mounted) return;
    Navigator.of(context)
        .push(
          MaterialPageRoute(
            builder: (_) => isRacer ? RacerScreen(service: widget.service) : JudgeCoachScreen(service: widget.service),
          ),
        )
        .then((_) => widget.service.stopSession());
  }

  Future<void> _startTraining() async {
    await _persistProfile();
    widget.service.role = 'racer';
    await widget.service.startSession(lockForRace: false);
    if (!mounted) return;
    Navigator.of(context)
        .push(MaterialPageRoute(builder: (_) => RacerScreen(service: widget.service)))
        .then((_) => widget.service.stopSession());
  }

  Future<void> _importExternalDeviceFile() async {
    await _persistProfile();
    final res = await FilePicker.platform.pickFiles(type: FileType.any);
    if (res == null || res.files.single.path == null) return;
    final file = File(res.files.single.path!);
    final raw = await file.readAsString();
    final pts = SailingMath.parseExternalTrack(res.files.single.name, raw);
    if (pts.isEmpty) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Не удалось распознать координаты в файле')));
      }
      return;
    }
    try {
      final s = widget.service;
      final req = http.MultipartRequest('POST', Uri.parse('http://${s.serverHost}:${s.serverPort}/upload_track/${s.boatId}'))
        ..files.add(http.MultipartFile.fromBytes(
          'file',
          utf8.encode(jsonEncode({'boat_id': s.boatId, 'points': pts})),
          filename: '${res.files.single.name}.json',
        ));
      final resp = await req.send();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(resp.statusCode == 200 ? 'Загружено точек: ${pts.length}' : 'Ошибка отправки на сервер')),
        );
      }
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    final s = widget.service;
    return Scaffold(
      appBar: AppBar(
        backgroundColor: const Color(0xFF0F172A),
        title: const Text('PaRUS v3.0 · Парусная телеметрия'),
      ),
      body: ListView(
        padding: const EdgeInsets.all(14),
        children: [
          // Блок 1: Быстрый вход в регату по 4-значному PIN-коду
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: const Color(0xFF111827),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: const Color(0xFF0284C7)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('ВХОД В РЕГАТУ ПО PIN-КОДУ (ГОНЩИК / СУДЬЯ)', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Color(0xFF38BDF8))),
                const SizedBox(height: 8),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: _pinCtrl,
                        keyboardType: TextInputType.number,
                        maxLength: 4,
                        style: const TextStyle(fontSize: 22, fontWeight: FontWeight.bold, letterSpacing: 6),
                        decoration: const InputDecoration(
                          counterText: '',
                          hintText: '0000',
                          border: OutlineInputBorder(),
                          isDense: true,
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    SizedBox(
                      height: 52,
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFFDC2626), foregroundColor: Colors.white),
                        onPressed: _busy ? null : _enterByPin,
                        icon: const Icon(Icons.login),
                        label: const Text('ВОЙТИ В ГОНКУ', style: TextStyle(fontWeight: FontWeight.bold)),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),

          // Блок 2: Свободная тренировка (Конструктор приборов)
          SizedBox(
            height: 50,
            child: ElevatedButton.icon(
              style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF16A34A), foregroundColor: Colors.white),
              onPressed: _startTraining,
              icon: const Icon(Icons.sailing),
              label: const Text('РЕЖИМ ТРЕНИРОВКИ (ПРИБОРЫ И КАРТА)', style: TextStyle(fontWeight: FontWeight.bold)),
            ),
          ),
          const SizedBox(height: 14),

          // Блок 3: Профиль спортсмена, класс яхты, ORC и крепление
          const Text('ПРОФИЛЬ ЯХТЫ И СПОРТСМЕНА', style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Colors.white70)),
          const SizedBox(height: 8),
          Row(
            children: [
              Expanded(
                flex: 3,
                child: DropdownButtonFormField<String>(
                  value: _selectedClass,
                  decoration: const InputDecoration(labelText: 'Класс / Модель яхты', border: OutlineInputBorder(), isDense: true),
                  items: s.boatClasses.keys
                      .map((k) => DropdownMenuItem(value: k, child: Text('$k (${s.boatClasses[k]?['loa']} м)')))
                      .toList(),
                  onChanged: (v) => setState(() => _selectedClass = v!),
                ),
              ),
              const SizedBox(width: 8),
              ElevatedButton(
                style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF0284C7), padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14)),
                onPressed: () async {
                  await _persistProfile();
                  await s.fetchOrcCertificate();
                  if (mounted) {
                    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(s.statusMessage)));
                  }
                },
                child: const Text('ORC', style: TextStyle(fontWeight: FontWeight.bold)),
              ),
            ],
          ),const SizedBox(height: 10),
SegmentedButton(
segments: const [
ButtonSegment(value: 'VERTICAL', label: Text('Вертикально (на мачте)'), icon: Icon(Icons.stay_current_portrait)),
ButtonSegment(value: 'FLAT', label: Text('Плашмя на палубе'), icon: Icon(Icons.tablet_android)),
],
selected: {_mountMode},
onSelectionChanged: (v) => setState(() => _mountMode = v.first),
),
const SizedBox(height: 10),
Row(
children: [
Expanded(child: TextField(controller: _sailCtrl, decoration: const InputDecoration(labelText: 'Номер паруса', border: OutlineInputBorder(), isDense: true))),
const SizedBox(width: 8),
Expanded(child: TextField(controller: _vfpsCtrl, decoration: const InputDecoration(labelText: 'ID ВФПС', border: OutlineInputBorder(), isDense: true))),
],
),
const SizedBox(height: 8),
TextField(controller: _helmCtrl, decoration: const InputDecoration(labelText: 'ФИО рулевого', border: OutlineInputBorder(), isDense: true)),
const SizedBox(height: 8),
Row(
children: [
Expanded(child: TextField(controller: _schoolCtrl, decoration: const InputDecoration(labelText: 'Школа / Клуб', border: OutlineInputBorder(), isDense: true))),
const SizedBox(width: 8),
Expanded(child: TextField(controller: _coachCtrl, decoration: const InputDecoration(labelText: 'Тренер', border: OutlineInputBorder(), isDense: true))),
],
),
const SizedBox(height: 12),
// Блок 4: Адрес сервера и импорт файлов приборов
Row(
children: [
Expanded(flex: 3, child: TextField(controller: _hostCtrl, decoration: const InputDecoration(labelText: 'Адрес сервера / Туннель', border: OutlineInputBorder(), isDense: true))),
const SizedBox(width: 8),
Expanded(child: TextField(controller: _portCtrl, decoration: const InputDecoration(labelText: 'Порт', border: OutlineInputBorder(), isDense: true))),
const SizedBox(width: 8),
ElevatedButton(
  style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF0284C7), padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 14)),
  onPressed: () async {
    await _persistProfile();
    await widget.service.pingServer();
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(widget.service.statusMessage)));
    }
  },
  child: const Text('Ping', style: TextStyle(fontWeight: FontWeight.bold)),
),
],
),
const SizedBox(height: 10),
OutlinedButton.icon(
onPressed: _importExternalDeviceFile,
icon: const Icon(Icons.upload_file),
label: const Text('Импорт трека (.vkx, .fit, .vtk, .gpx, RaceSense)'),
),
],
),
);
}
}
