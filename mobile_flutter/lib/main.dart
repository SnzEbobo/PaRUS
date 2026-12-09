import 'package:flutter/material.dart';
import 'services/telemetry_service.dart';
import 'ui/racer_screen.dart';
import 'ui/judge_coach_screen.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final service = TelemetryService();
  await service.loadSettings();
  runApp(ParusApp(service: service));
}

class ParusApp extends StatelessWidget {
  final TelemetryService service;
  const ParusApp({super.key, required this.service});
  @override
  Widget build(BuildContext context) {
    return MaterialApp(title: 'PaRUS Telemetry', debugShowCheckedModeBanner: false, theme: ThemeData(useMaterial3: true, colorSchemeSeed: Colors.blue), home: SetupScreen(service: service));
  }
}

class SetupScreen extends StatefulWidget {
  final TelemetryService service;
  const SetupScreen({super.key, required this.service});
  @override
  State<SetupScreen> createState() => _SetupScreenState();
}

class _SetupScreenState extends State<SetupScreen> {
  late TextEditingController _ipCtrl, _portCtrl, _idCtrl, _sailCtrl;
  late String _role;
  @override
  void initState() {
    super.initState();
    final s = widget.service;
    _ipCtrl = TextEditingController(text: s.serverIp == '192.168.1.100' ? '10.223.4.136' : s.serverIp);
    _portCtrl = TextEditingController(text: s.serverPort);
    _idCtrl = TextEditingController(text: s.boatId);
    _sailCtrl = TextEditingController(text: s.sailNumber);
    _role = s.role;
  }
  Future<void> _launch() async {
    final s = widget.service;
    await s.saveSettings(ip: _ipCtrl.text, port: _portCtrl.text, id: _idCtrl.text, sail: _sailCtrl.text, userRole: _role);
    await s.startSession();
    if (!mounted) return;
    Navigator.of(context).push(MaterialPageRoute(builder: (_) => _role == 'racer' ? RacerScreen(service: s) : JudgeCoachScreen(service: s))).then((_) => s.stopSession());
  }
  @override
  Widget build(BuildContext context) {
    return Scaffold(backgroundColor: const Color(0xFF0F172A), appBar: AppBar(backgroundColor: const Color(0xFF1E293B), foregroundColor: Colors.white, title: const Text('PaRUS')), body: SafeArea(child: ListView(padding: const EdgeInsets.all(16), children: [SegmentedButton<String>(segments: const [ButtonSegment(value: 'racer', label: Text('Яхта'), icon: Icon(Icons.sailing)), ButtonSegment(value: 'coach', label: Text('Судья / Тренер'), icon: Icon(Icons.directions_boat))], selected: {_role}, onSelectionChanged: (v) => setState(() => _role = v.first)), const SizedBox(height: 14), _f(_ipCtrl, 'IP сервера'), const SizedBox(height: 10), _f(_portCtrl, 'орт (8000)'), if (_role == 'racer') ...[const SizedBox(height: 10), _f(_idCtrl, 'ID лодки (RUS_101)'), const SizedBox(height: 10), _f(_sailCtrl, 'арус (RUS 101)')], const SizedBox(height: 20), SizedBox(height: 56, child: ElevatedButton.icon(style: ElevatedButton.styleFrom(backgroundColor: Colors.green.shade600, foregroundColor: Colors.white), onPressed: _launch, icon: const Icon(Icons.play_arrow), label: const Text('ЫТ  ')))])));
  }
  Widget _f(TextEditingController c, String l) => TextField(controller: c, style: const TextStyle(color: Colors.white), decoration: InputDecoration(labelText: l, labelStyle: const TextStyle(color: Colors.white70), filled: true, fillColor: const Color(0xFF1E293B), border: OutlineInputBorder(borderRadius: BorderRadius.circular(8))));
}
