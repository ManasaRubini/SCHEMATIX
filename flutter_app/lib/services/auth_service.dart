import '../models/user_model.dart';
import 'api_client.dart';

class AuthService {
  final _dio = ApiClient.instance.dio;

  Future<(String, UserModel)> register({
    required String fullName,
    required String email,
    required String password,
  }) async {
    final res = await _dio.post('/auth/register', data: {
      'full_name': fullName,
      'email': email,
      'password': password,
    });
    final data = res.data as Map<String, dynamic>;
    return (
      data['access_token'] as String,
      UserModel.fromJson(data['user'] as Map<String, dynamic>),
    );
  }

  Future<(String, UserModel)> login({
    required String email,
    required String password,
  }) async {
    final res = await _dio.post('/auth/login', data: {
      'email': email,
      'password': password,
    });
    final data = res.data as Map<String, dynamic>;
    return (
      data['access_token'] as String,
      UserModel.fromJson(data['user'] as Map<String, dynamic>),
    );
  }

  Future<void> logout() async {
    await _dio.post('/auth/logout');
  }

  Future<UserModel> getMe() async {
    final res = await _dio.get('/auth/me');
    return UserModel.fromJson(res.data as Map<String, dynamic>);
  }

  Future<UserModel> updateProfile({
    String? fullName,
    String? currentPassword,
    String? newPassword,
  }) async {
    final payload = <String, dynamic>{};
    if (fullName != null) payload['full_name'] = fullName;
    if (currentPassword != null) payload['current_password'] = currentPassword;
    if (newPassword != null) payload['new_password'] = newPassword;

    final res = await _dio.put('/auth/me', data: payload);
    return UserModel.fromJson(res.data as Map<String, dynamic>);
  }
}
