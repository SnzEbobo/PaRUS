import os

main_dart_fixed = """import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';
import 'services/telemetry_service.dart';
import 'ui/judge_coach_screen.dart';
import 'ui/racer_screen.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  SystemChrome.setPreferredOrientations([
    DeviceOrientation.portraitUp,
    DeviceOrientation.landscapeLeft,
    DeviceOrientation.landscapeRight,
  ]);
  runApp(const PaRUSApp());
}

class PaRUSApp extends StatelessWidget {
  const PaRUSApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'PaRUS v3.0',
      debugShowCheckedModeBanner: false,
      theme: ThemeData.dark().copyWith(
        scaffoldBackgroundColor: const Color(0xFF0A0F1A),
        colorScheme: const ColorScheme.dark(
          primary: Color(0xFF0284C7),
          secondary: Color(0xFF38BDF8),
          surface: Color(0xFF111827),
        ),
      ),
      home: const HomeSetupScreen(),
    );
  }
}

class HomeSetupScreen extends StatefulWidget {
  const HomeSetupScreen({super.key});

  @override
  State<HomeSetupScreen> createState() => _HomeSetupScreenState();
}

class _HomeSetupScreenState extends State<HomeSetupScreen> {
  final TelemetryService _service = TelemetryService();
  final _hostCtrl = TextEditingController();
  final _portCtrl = TextEditingController();
  final _sailCtrl = TextEditingController();
  final _helmCtrl = TextEditingController();
  final _pinCtrl = TextEditingController();

  String _selectedClass = 'Оптимист';
  String _selectedRole = 'racer';
  bool _loading = true;

  static const List<String> boatClasses = [
    'Оптимист', 'Кадет', 'Луч', '420', 'ILCA 4', 'ILCA 6', 'ILCA 7',
    '29er', 'Финн', '470', 'Микро', 'SB20', 'MX700', 'Open 800',
  ];

  @override
  void initState() {
    super.initState();
    _init();
  }

  Future<void> _init() async {
    await _service.loadProfile();
    _hostCtrl.text = _service.serverHost;
    _portCtrl.text = _service.serverPort;
    _sailCtrl.text = _service.sailNumber;
    _helmCtrl.text = _service.helmName;
    if (boatClasses.contains(_service.boatClass)) {
      _selectedClass = _service.boatClass;
    }
    setState(() => _loading = false);
  }

  Future<void> _persistProfile() async {
    _service.role = _selectedRole;
    await _service.saveProfile(
      host: _hostCtrl.text.trim(),
      port: _portCtrl.text.trim(),
      sail: _sailCtrl.text.trim().toUpperCase(),
      helm: _helmCtrl.text.trim(),
      bClass: _selectedClass,
    );
  }

  Future<void> _enterByPin() async {
    final pin = _pinCtrl.text.trim();
    if (pin.length != 4) {
      _showMsg('Введите 4-значный PIN-код регаты');
      return;
    }
    await _persistProfile();
    try {
      final resp = await http.post(
        _service.buildHttpUri('/api/auth/pin'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({'pin': pin}),
      ).timeout(const Duration(seconds: 6));

      if (resp.statusCode != 200) {
        _showMsg('Неверный PIN-код (проверьте экран Главного судьи)');
        return;
      }

      final data = jsonDecode(resp.body) as Map<String, dynamic>;
      final role = (data['role'] ?? 'racer').toString();
      _selectedRole = role;
      await _persistProfile();

      if (!mounted) return;
      if (role == 'racer') {
        _service.isRaceLocked = true;
        await _service.startSession();
        if (!mounted) return;
        Navigator.of(context).pushReplacement(
          MaterialPageRoute(builder: (_) => RacerScreen(service: _service)),
        );
      } else {
        _service.isRaceLocked = false;
        await _service.startSession();
        if (!mounted) return;
        Navigator.of(context).pushReplacement(
          MaterialPageRoute(builder: (_) => JudgeCoachScreen(service: _service)),
        );
      }
    } catch (e) {
      _showMsg('Ошибка подключения к серверу: $e');
    }
  }

  Future<void> _startFreeTraining() async {
    await _persistProfile();
    _service.isRaceLocked = false;
    await _service.startSession();
    if (!mounted) return;
    if (_selectedRole == 'racer') {
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(builder: (_) => RacerScreen(service: _service)),
      );
    } else {
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(builder: (_) => JudgeCoachScreen(service: _service)),
      );
    }
  }

  Future<void> _importTrackFile() async {
    final dir = await getApplicationDocumentsDirectory();
    final files = dir.listSync().whereType<File>().where((f) => f.path.endsWith('.jsonl')).toList();
    if (files.isEmpty) {
      _showMsg('Локальных треков в памяти телефона пока нет');
      return;
    }
    files.sort((a, b) => b.lastModifiedSync().compareTo(a.lastModifiedSync()));
    final lines = await files.first.readAsLines();
    int validPts = 0;
    for (final line in lines) {
      if (line.trim().startsWith('{')) validPts++;
    }
    _showMsg('Последний трек (${files.first.uri.pathSegments.last}): $validPts точек GPS/IMU');
  }

  void _showMsg(String txt) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(txt)));
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    return Scaffold(
      appBar: AppBar(
        title: const Text('PaRUS 3.0 · Парусный терминал'),
        backgroundColor: const Color(0xFF111827),
        actions: [
          IconButton(
            tooltip: 'Проверить локальные треки',
            icon: const Icon(Icons.folder_open),
            onPressed: _importTrackFile,
          ),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            _card(
              title: '1. Подключение к серверу (Wi-Fi / 4G)',
              child: Column(
                children: [
                  TextField(
                    controller: _hostCtrl,
                    decoration: const InputDecoration(
                      labelText: 'IP-адрес или домен сервера',
                      hintText: '192.168.1.100',
                      border: OutlineInputBorder(),
                      isDense: true,
                    ),
                  ),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _portCtrl,
                          decoration: const InputDecoration(
                            labelText: 'Порт',
                            border: OutlineInputBorder(),
                            isDense: true,
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      ElevatedButton(
                        style: ElevatedButton.styleFrom(
                          backgroundColor: const Color(0xFF0284C7),
                          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
                        ),
                        onPressed: () async {
                          await _persistProfile();
                          await _service.pingServer();
                          _showMsg(_service.statusMessage);
                        },
                        child: const Text('Ping', style: TextStyle(fontWeight: FontWeight.bold)),
                      ),
                    ],
                  ),
                ],
              ),
            ),
            const SizedBox(height: 12),
            _card(
              title: '2. Профиль яхты и экипажа',
              child: Column(
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _sailCtrl,
                          decoration: const InputDecoration(
                            labelText: 'Номер на парусе',
                            hintText: 'RUS 777',
                            border: OutlineInputBorder(),
                            isDense: true,
                          ),
                        ),
                      ),
                      const SizedBox(width: 10),
                      Expanded(
                        child: DropdownButtonFormField<String>(
                          value: _selectedClass,
                          isDense: true,
                          decoration: const InputDecoration(labelText: 'Класс яхты', border: OutlineInputBorder()),
                          items: boatClasses.map((c) => DropdownMenuItem(value: c, child: Text(c))).toList(),
                          onChanged: (v) => setState(() => _selectedClass = v ?? 'Оптимист'),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  TextField(
                    controller: _helmCtrl,
                    decoration: const InputDecoration(
                      labelText: 'ФИО рулевого / Команда',
                      border: OutlineInputBorder(),
                      isDense: true,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 12),
            _card(
              title: '3. Официальная Регата (Вход по PIN-коду ГК)',
              child: Column(
                children: [
                  TextField(
                    controller: _pinCtrl,
                    keyboardType: TextInputType.number,maxLength: 4,
textAlign: TextAlign.center,
style: const TextStyle(fontSize: 26, fontWeight: FontWeight.bold, letterSpacing: 10),
decoration: const InputDecoration(
hintText: '0000',
counterText: '',
border: OutlineInputBorder(),
),
),
const SizedBox(height: 10),
ElevatedButton.icon(
style: ElevatedButton.styleFrom(
backgroundColor: const Color(0xFF16A34A),
minimumSize: const Size.fromHeight(50),
),
onPressed: _enterByPin,
icon: const Icon(Icons.lock_open),
label: const Text('ВОЙТИ В ГОНКУ ПО PIN-КОДУ', style: TextStyle(fontWeight: FontWeight.bold)),
),
],
),
),
const SizedBox(height: 12),
_card(
title: '4. Свободная тренировка / Судейство (Без регаты)',
child: Column(
children: [
DropdownButtonFormField(
value: _selectedRole,
isDense: true,
decoration: const InputDecoration(labelText: 'Режим / Роль', border: OutlineInputBorder()),
items: const [
DropdownMenuItem(value: 'racer', child: Text('Спортсмен (Полная телеметрия + Компьютер)')),
DropdownMenuItem(value: 'coach', child: Text('Тренер команды (Аналитика флота)')),
DropdownMenuItem(value: 'chief_judge', child: Text('Главный судья (ГК)')),
DropdownMenuItem(value: 'course_setter', child: Text('Установщик дистанции')),
DropdownMenuItem(value: 'start_judge', child: Text('Стартовое судно ГК')),
DropdownMenuItem(value: 'finish_judge', child: Text('Финишное судно ГК')),
DropdownMenuItem(value: 'umpire', child: Text('Ампайр на воде')),
DropdownMenuItem(value: 'measurer', child: Text('Судья-меритель ВФПС')),
DropdownMenuItem(value: 'shore_judge', child: Text('Береговой судья')),
],
onChanged: (v) => setState(() => _selectedRole = v ?? 'racer'),
),
const SizedBox(height: 10),
OutlinedButton.icon(
style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(46)),
onPressed: _startFreeTraining,
icon: const Icon(Icons.sailing),
label: const Text('ЗАПУСТИТЬ ТРЕНИРОВКУ / ПРОСМОТР'),
),
],
),
),
],
),
),
);
}
Widget _card({required String title, required Widget child}) {
return Container(
padding: const EdgeInsets.all(14),
decoration: BoxDecoration(
color: const Color(0xFF111827),
borderRadius: BorderRadius.circular(12),
border: Border.all(color: const Color(0xFF1F2937)),
),
child: Column(
crossAxisAlignment: CrossAxisAlignment.start,
children: [
Text(title, style: const TextStyle(fontWeight: FontWeight.bold, color: Color(0xFF38BDF8), fontSize: 13)),
const SizedBox(height: 10),
child,
],
),
);
}
}
"""
with open(os.path.join("lib", "main.dart"), "w", encoding="utf-8") as f:
    f.write(main_dart_fixed)
print("MAIN_DART_REWRITTEN_CLEAN_OK")