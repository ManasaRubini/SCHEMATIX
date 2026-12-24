import 'dart:typed_data';

import 'download_stub.dart' if (dart.library.js_interop) 'download_web.dart';

/// Trigger a file download on Flutter Web (no-op returning false on non-web).
bool triggerBrowserDownload({
  required String filename,
  required Uint8List bytes,
  required String mimeType,
}) {
  return platformDownloadBytes(filename: filename, bytes: bytes, mimeType: mimeType);
}
