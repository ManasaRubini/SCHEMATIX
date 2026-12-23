/// Configurable API base URL.
/// Override at run/build time via:
/// flutter run -d chrome --dart-define=API_URL=http://127.0.0.1:8000/api
class ApiConfig {
  static const String baseUrl = String.fromEnvironment(
    'API_URL',
    defaultValue: 'http://127.0.0.1:8000/api',
  );
}
