import 'dart:async';
import 'dart:io';

class NodeFailover {
  static const String primaryHost = "100.126.31.46:8000";
  static const String backupHost = "100.77.86.38:8000";

  static Uri endpoint(String host, String path) {
    final cleaned = host.trim().replaceAll(RegExp(r'/+$'), '');
    if (cleaned.startsWith('http://') || cleaned.startsWith('https://')) {
      return Uri.parse('$cleaned$path');
    }
    final secure = !cleaned.contains(':') && !cleaned.startsWith('127.') && !cleaned.startsWith('10.');
    return Uri.parse('${secure ? "https" : "http"}://$cleaned$path');
  }

  static Future<String> pickLiveHost({String? preferred}) async {
    final list = <String>[if (preferred != null && preferred.isNotEmpty) preferred, primaryHost, backupHost];
    final client = HttpClient()..connectionTimeout = const Duration(seconds: 3);
    try {
      for (final h in list.toSet()) {
        try {
          final req = await client.getUrl(endpoint(h, "/api/race/state"));
          final res = await req.close().timeout(const Duration(seconds: 3));
          if (res.statusCode == 200) return h;
        } catch (_) {}
      }
    } finally { client.close(force: true); }
    return primaryHost;
  }
}
