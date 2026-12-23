import 'package:flutter/material.dart';
import '../models/user_model.dart';
import '../services/api_client.dart';
import '../services/auth_service.dart';

class AuthProvider extends ChangeNotifier {
  final AuthService _authService = AuthService();

  UserModel? _user;
  bool _initialized = false;

  UserModel? get user => _user;
  bool get isAuthenticated => _user != null;
  bool get isInitialized => _initialized;

  AuthProvider() {
    ApiClient.instance.onUnauthorized = () {
      _clearSession();
    };
    _restoreSession();
  }

  Future<void> _restoreSession() async {
    final token = await ApiClient.instance.getToken();
    if (token == null || token.isEmpty) {
      _initialized = true;
      notifyListeners();
      return;
    }
    try {
      _user = await _authService.getMe();
    } catch (_) {
      await ApiClient.instance.setToken(null);
      _user = null;
    } finally {
      _initialized = true;
      notifyListeners();
    }
  }

  Future<void> _clearSession() async {
    await ApiClient.instance.setToken(null);
    _user = null;
    notifyListeners();
  }

  Future<void> login(String email, String password) async {
    final (token, user) = await _authService.login(email: email, password: password);
    await ApiClient.instance.setToken(token);
    _user = user;
    notifyListeners();
  }

  Future<void> register(String fullName, String email, String password) async {
    final (token, user) = await _authService.register(
      fullName: fullName,
      email: email,
      password: password,
    );
    await ApiClient.instance.setToken(token);
    _user = user;
    notifyListeners();
  }

  Future<void> logout() async {
    try {
      await _authService.logout();
    } catch (_) {
      // Clear local token even if already expired/revoked
    }
    await _clearSession();
  }

  Future<void> updateProfile({
    String? fullName,
    String? currentPassword,
    String? newPassword,
  }) async {
    final updated = await _authService.updateProfile(
      fullName: fullName,
      currentPassword: currentPassword,
      newPassword: newPassword,
    );
    _user = updated;
    notifyListeners();
  }
}
