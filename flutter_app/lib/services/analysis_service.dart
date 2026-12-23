import 'dart:typed_data';
import 'package:dio/dio.dart';
import '../models/schema_model.dart';
import '../models/source_model.dart';
import 'api_client.dart';

class AnalysisService {
  final _dio = ApiClient.instance.dio;

  Future<(SchemaDetailModel, List<String>)> uploadSchema({
    required String projectId,
    required String filename,
    required Uint8List bytes,
  }) async {
    final formData = FormData.fromMap({
      'file': MultipartFile.fromBytes(bytes, filename: filename),
    });
    final res = await _dio.post(
      '/projects/$projectId/upload/schema',
      data: formData,
      options: Options(contentType: 'multipart/form-data'),
    );
    final data = res.data as Map<String, dynamic>;
    final schema = SchemaDetailModel.fromJson(data['schema_data'] as Map<String, dynamic>);
    final warnings = (data['warnings'] as List? ?? []).map((e) => e.toString()).toList();
    return (schema, warnings);
  }

  Future<SchemaDetailModel> getSchema(String projectId, {String? versionId}) async {
    final res = await _dio.get(
      '/projects/$projectId/schema',
      queryParameters: {
        'version_id': ?versionId,
      },
    );
    return SchemaDetailModel.fromJson(res.data as Map<String, dynamic>);
  }

  Future<Map<String, dynamic>> uploadSource({
    required String projectId,
    required String filename,
    required Uint8List bytes,
  }) async {
    final formData = FormData.fromMap({
      'file': MultipartFile.fromBytes(bytes, filename: filename),
    });
    final res = await _dio.post(
      '/projects/$projectId/upload/source',
      data: formData,
      options: Options(contentType: 'multipart/form-data'),
    );
    return Map<String, dynamic>.from(res.data as Map);
  }

  Future<SourceAnalysisModel> getSource(String projectId) async {
    final res = await _dio.get('/projects/$projectId/source');
    return SourceAnalysisModel.fromJson(res.data as Map<String, dynamic>);
  }

  Future<SourceFileContentModel> getFileContent(String projectId, String fileId) async {
    final res = await _dio.get('/projects/$projectId/source/files/$fileId/content');
    return SourceFileContentModel.fromJson(res.data as Map<String, dynamic>);
  }
}
