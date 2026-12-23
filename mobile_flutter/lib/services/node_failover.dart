import 'dart:async';
import 'dart:io';

class NodeFailover {
  static const String primaryHost = "8f5b9ca8d0bd55.app.lhr.life";
  static const String backupHost = "10.99.11.136:8000";

  static Uri endpoint(String host, String path) {
    final secure = !host.contains(":") && !host.startsWith("127.") && !host.startsWith("10.");
    return Uri.parse("${secure ? "https" : "http"}://$host$path");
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
    } finally {
      client.close(force: true);
    }
    return primaryHost;
  }
}
