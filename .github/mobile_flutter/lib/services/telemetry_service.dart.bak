import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'package:web_socket_channel/web_socket_channel.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';

class TelemetryService {
  final String serverIp;
  final String boatId;
  WebSocketChannel? _ws;
  RawDatagramSocket? _udp;
  final List<Map<String, dynamic>> _trackPoints = [];
  bool isBroadcasting = true;

  double rudderDeg = 0.0;
  double windApparentDeg = 0.0;
  Map<String, dynamic> courseMarks = {};
  Function()? onCourseUpdated;

  TelemetryService({required this.serverIp, required this.boatId});

  Future<void> connect(String role) async {
    _ws = WebSocketChannel.connect(Uri.parse('ws://$serverIp/ws/$role/$boatId'));
    _ws!.stream.listen((data) async {
      final msg = jsonDecode(data);
      if (msg['type'] == 'state_update') {
        courseMarks = msg['data']['marks'] ?? {};
        onCourseUpdated?.call();
      } else if (msg['command'] == 'UPLOAD_AND_STOP') {
        await uploadTrackAndStop();
      }
    });

    if (role == 'racer') {
      _udp = await RawDatagramSocket.bind(InternetAddress.anyIPv4, 8888);
      _udp!.listen((event) {
        if (event == RawSocketEvent.read) {
          final dg = _udp!.receive();
          if (dg != null) _parseSignalK(utf8.decode(dg.data));
        }
      });
    }
  }

  void _parseSignalK(String rawJson) {
    try {
      final doc = jsonDecode(rawJson);
      for (var upd in doc['updates']) {
        for (var val in upd['values']) {
          if (val['path'] == 'steering.rudderAngle') rudderDeg = (val['value'] as num) * 180 / 3.14159;
          if (val['path'] == 'environment.wind.angleApparent') windApparentDeg = (val['value'] as num) * 180 / 3.14159;
        }
      }
    } catch (_) {}
  }

  void recordAndSendPoint(Map<String, dynamic> point) {
    _trackPoints.add(point);
    if (isBroadcasting && _ws != null) {
      _ws!.sink.add(jsonEncode({'type': 'telemetry', 'payload': point}));
    }
  }

  Future<void> uploadTrackAndStop() async {
    isBroadcasting = false;
    final dir = await getApplicationDocumentsDirectory();
    final file = File('${dir.path}/$boatId.json');
    await file.writeAsString(jsonEncode(_trackPoints));

    final req = http.MultipartRequest('POST', Uri.parse('http://$serverIp/upload_track/$boatId'));
    req.files.add(await http.MultipartFile.fromPath('file', file.path));
    await req.send();
    _ws?.sink.close();
  }

  void sendCourseUpdate(Map<String, dynamic> marks, String windMode, int windDir) {
    _ws?.sink.add(jsonEncode({'type': 'update_course', 'marks': marks, 'wind_mode': windMode, 'wind_dir': windDir}));
  }

  void requestBoatTrack(String targetBoatId) {
    _ws?.sink.add(jsonEncode({'type': 'request_full_track', 'target_id': targetBoatId}));
  }

  void dispose() {
    _udp?.close();
    _ws?.sink.close();
  }
}