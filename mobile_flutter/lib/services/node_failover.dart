import 'dart:async';
import 'dart:io';

class NodeFailover {
  static const String primaryHost = "rated-external-airlines-persistent.trycloudflare.com"\tdevice$" | Select-Object -First 1).Line.Split("`t")[0]";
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
