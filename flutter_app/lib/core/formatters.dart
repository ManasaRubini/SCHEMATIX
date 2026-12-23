import 'package:dio/dio.dart';
import 'package:intl/intl.dart';

String extractApiError(Object error, [String fallback = 'Something went wrong. Please try again.']) {
  if (error is DioException) {
    final data = error.response?.data;
    if (data is Map<String, dynamic>) {
      final errors = data['errors'];
      if (errors is List && errors.isNotEmpty) {
        return errors
            .map((e) => e is Map ? '${e['field']}: ${e['message']}' : e.toString())
            .join(' • ');
      }
      final detail = data['detail'];
      if (detail is String && detail.isNotEmpty) {
        return detail;
      }
    }
    if (error.type == DioExceptionType.connectionError ||
        error.type == DioExceptionType.connectionTimeout) {
      return 'Unable to reach the SchemaTix backend server. Make sure FastAPI is running on http://127.0.0.1:8000.';
    }
  }
  return fallback;
}

String formatDate(DateTime? date) {
  if (date == null) return '—';
  return DateFormat('MMM d, yyyy').format(date.toLocal());
}

String formatDateTime(DateTime? date) {
  if (date == null) return '—';
  return DateFormat('MMM d, yyyy • HH:mm').format(date.toLocal());
}

String getInitials(String? name) {
  if (name == null || name.trim().isEmpty) return 'U';
  final parts = name.trim().split(RegExp(r'\s+'));
  if (parts.length == 1) {
    return parts.first.substring(0, parts.first.length >= 2 ? 2 : 1).toUpperCase();
  }
  return '${parts.first[0]}${parts.last[0]}'.toUpperCase();
}

bool isValidEmail(String email) {
  return RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$').hasMatch(email.trim());
}
