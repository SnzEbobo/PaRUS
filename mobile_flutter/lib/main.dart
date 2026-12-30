import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'services/telemetry_service.dart';
import 'ui/judge_coach_screen.dart';
import 'ui/racer_screen.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  SystemChrome.setPreferredOrientations([DeviceOrientation.portraitUp, DeviceOrientation.landscapeLeft, DeviceOrientation.landscapeRight]);
  runApp(const PaRUSApp());
}

class PaRUSApp extends StatelessWidget {
  const PaRUSApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'PaRUS v5.0',
    debugShowCheckedModeBanner: false,
    theme: ThemeData.dark(useMaterial3: true).copyWith(
      scaffoldBackgroundColor: const Color(0xFF060A12),
      colorScheme: const ColorScheme.dark(primary: Color(0xFF0EA5E9), secondary: Color(0xFF22D3EE), surface: Color(0xFF0F172A)),
      elevatedButtonTheme: ElevatedButtonThemeData(style: ElevatedButton.styleFrom(foregroundColor: Colors.white, backgroundColor: const Color(0xFF0284C7), shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)))),
      inputDecorationTheme: InputDecorationTheme(filled: true, fillColor: const Color(0xFF090F1D), border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: Color(0xFF1E293B))), enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: Color(0xFF1E293B)))),
    ),
    home: const HomeSetupScreen(),
  );
}

class HomeSetupScreen extends StatefulWidget {
  const HomeSetupScreen({super.key});
  @override
  State<HomeSetupScreen> createState() => _HomeSetupScreenState();
}

class _HomeSetupScreenState extends State<HomeSetupScreen> {
  final _service = TelemetryService();
  final _hostCtrl = TextEditingController(), _portCtrl = TextEditingController(), _sailCtrl = TextEditingController(), _helmCtrl = TextEditingController(), _pinCtrl = TextEditingController();
  String _group = 'racer', _judgeRole = 'chief_judge', _boatClass = 'Оптимист';
  bool _loading = true;
  static const _classes = ['Оптимист', 'Кадет', 'Луч', '420', 'ILCA 4', 'ILCA 6', 'ILCA 7', '29er', '49er', '49er FX', 'Финн', '470', 'Микро', 'SB20', 'MX700', 'Open 800'];
  static const _judgeRoles = {'chief_judge': 'Главный судья (ГК)', 'course_setter': 'Установщик дистанции', 'start_judge': 'Стартовое судно ГК', 'finish_judge': 'Финишное судно ГК', 'umpire': 'Ампайр на воде', 'measurer': 'Судья-меритель ВФПС', 'shore_judge': 'Береговой судья'};

  @override
  void initState() { super.initState(); _init(); }
  Future<void> _init() async {
    await _service.loadProfile();
    _hostCtrl.text = _service.serverHost; _portCtrl.text = _service.serverPort;
    _sailCtrl.text = _service.sailNumber; _helmCtrl.text = _service.helmName; _pinCtrl.text = _service.activePin;
    if (_classes.contains(_service.boatClass)) _boatClass = _service.boatClass;
    if (mounted) setState(() => _loading = false);
  }
  Future<void> _openWorkspace({required bool raceLock}) async {
    final role = _group == 'judge' ? _judgeRole : _group;
    _service.role = role;
    _service.activePin = _pinCtrl.text.trim();
    await _service.ensureDeviceBinding();
    await _service.saveProfile(host: _hostCtrl.text.trim(), port: _portCtrl.text.trim(), helm: _helmCtrl.text.trim(), vfps: '', school: '', coach: '', sail: _sailCtrl.text.trim().toUpperCase(), bClass: _boatClass, mount: 'VERTICAL');
    await _service.startSession(lockForRace: raceLock && role == 'racer');
    if (!mounted) return;
    Navigator.of(context).push(MaterialPageRoute(builder: (_) => role == 'racer' ? RacerScreen(service: _service) : JudgeCoachScreen(service: _service)));
  }
  @override
  Widget build(BuildContext context) {
    if (_loading) return const Scaffold(body: Center(child: CircularProgressIndicator()));
    return Scaffold(
      appBar: AppBar(backgroundColor: const Color(0xFF0B1120), title: const Text('PaRUS v5.0 · Терминал', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 17))),
      body: ListView(padding: const EdgeInsets.all(14), children: [
        _box('Сервер (Интернет HTTPS или Wi-Fi)', Column(children: [
          TextField(controller: _hostCtrl, decoration: const InputDecoration(labelText: 'Домен туннеля или IP', hintText: 'https://trycloudflare.com', isDense: true)),
          const SizedBox(height: 10),
          Row(children: [
            Expanded(child: TextField(controller: _portCtrl, decoration: const InputDecoration(labelText: 'Порт (пусто для HTTPS)', isDense: true))),
            const SizedBox(width: 10),
            SizedBox(height: 46, child: ElevatedButton(onPressed: () async { _service.serverHost = _hostCtrl.text.trim(); _service.serverPort = _portCtrl.text.trim(); await _service.pingServer(); if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(_service.statusMessage))); }, child: const Text('Ping', style: TextStyle(fontWeight: FontWeight.w700)))),
          ]),
        ])),
        const SizedBox(height: 12),
        _box('Раздел работы', Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          SegmentedButton<String>(showSelectedIcon: false, segments: const [ButtonSegment(value: 'racer', label: Text('Спортсмен')), ButtonSegment(value: 'coach', label: Text('Тренер')), ButtonSegment(value: 'judge', label: Text('Судья'))], selected: {_group}, onSelectionChanged: (v) => setState(() => _group = v.first)),
          const SizedBox(height: 10),
          if (_group == 'judge') DropdownButtonFormField<String>(value: _judgeRole, isExpanded: true, isDense: true, decoration: const InputDecoration(labelText: 'Пост судейской бригады'), items: _judgeRoles.entries.map((e) => DropdownMenuItem(value: e.key, child: Text(e.value, overflow: TextOverflow.ellipsis))).toList(), onChanged: (v) => setState(() => _judgeRole = v ?? 'chief_judge')),
          if (_group == 'racer') Row(children: [Expanded(child: TextField(controller: _sailCtrl, decoration: const InputDecoration(labelText: 'Парус', isDense: true))), const SizedBox(width: 8), Expanded(child: DropdownButtonFormField<String>(value: _boatClass, isExpanded: true, isDense: true, decoration: const InputDecoration(labelText: 'Класс'), items: _classes.map((c) => DropdownMenuItem(value: c, child: Text(c))).toList(), onChanged: (v) => setState(() => _boatClass = v ?? 'Оптимист')))]),
          const SizedBox(height: 10),
          TextField(controller: _helmCtrl, decoration: const InputDecoration(labelText: 'ФИО / Команда', isDense: true)),
          if (_group == 'racer') ...[const SizedBox(height: 8), TextField(controller: _pinCtrl, keyboardType: TextInputType.number, maxLength: 4, decoration: const InputDecoration(labelText: 'PIN гонщиков (последние 4 цифры для участия)', counterText: '', isDense: true))],
          const SizedBox(height: 12),
          if (_group == 'racer') Row(children: [
            Expanded(child: ElevatedButton(onPressed: () { _service.sessionMode = 'ONLINE'; _openWorkspace(raceLock: false); }, child: const Text('На связи', style: TextStyle(fontSize: 12)))),
            const SizedBox(width: 6),
            Expanded(child: ElevatedButton(style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF0369A1)), onPressed: () { _service.sessionMode = 'TRAINING'; _openWorkspace(raceLock: false); }, child: const Text('Тренировка', style: TextStyle(fontSize: 12)))),
            const SizedBox(width: 6),
            Expanded(child: ElevatedButton(style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF16A34A)), onPressed: () { _service.sessionMode = 'RACE'; _openWorkspace(raceLock: true); }, child: const Text('Регата', style: TextStyle(fontSize: 12)))),
          ]) else SizedBox(height: 48, child: ElevatedButton(style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF16A34A)), onPressed: () { _service.sessionMode = 'ONLINE'; _openWorkspace(raceLock: false); }, child: const Text('ВОЙТИ В РАЗДЕЛ', style: TextStyle(fontWeight: FontWeight.w800)))),
        ])),
      ]),
    );
  }
  Widget _box(String t, Widget c) => Container(padding: const EdgeInsets.all(14), decoration: BoxDecoration(color: const Color(0xFF0F172A), borderRadius: BorderRadius.circular(14), border: Border.all(color: const Color(0xFF1E293B))), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Text(t, style: const TextStyle(color: Color(0xFF38BDF8), fontWeight: FontWeight.w700, fontSize: 13)), const SizedBox(height: 10), c]));
}
