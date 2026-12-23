import 'package:flutter/material.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../models/project_model.dart';
import '../services/project_service.dart';
import '../widgets/project_form_dialog.dart';
import '../widgets/status_badge.dart';

class ProjectDetailScreen extends StatefulWidget {
  final String projectId;
  final void Function(int navIndex, {String? projectId}) onNavigate;

  const ProjectDetailScreen({
    super.key,
    required this.projectId,
    required this.onNavigate,
  });

  @override
  State<ProjectDetailScreen> createState() => _ProjectDetailScreenState();
}

class _ProjectDetailScreenState extends State<ProjectDetailScreen> {
  final _service = ProjectService();
  ProjectModel? _project;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final p = await _service.getProject(widget.projectId);
      if (mounted) setState(() => _project = p);
    } catch (e) {
      if (mounted) setState(() => _error = extractApiError(e, 'Project not found.'));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = _project;
    return Scaffold(
      appBar: AppBar(title: Text(p?.name ?? 'Project Details')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null || p == null
              ? Center(child: Text(_error ?? 'Project not found.'))
              : ListView(
                  padding: const EdgeInsets.all(24),
                  children: [
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(22),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Wrap(
                              spacing: 10,
                              runSpacing: 8,
                              crossAxisAlignment: WrapCrossAlignment.center,
                              children: [
                                Text(p.name, style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                                StatusBadge(label: p.healthStatus, color: AppColors.riskColor(p.healthStatus)),
                              ],
                            ),
                            const SizedBox(height: 8),
                            Text(
                              '${p.databaseType.toUpperCase()} • ${p.programmingLanguage.toUpperCase()} • ${p.applicationType}',
                              style: Theme.of(context).textTheme.bodySmall,
                            ),
                            const SizedBox(height: 12),
                            Text(p.description ?? 'No description provided.'),
                            const SizedBox(height: 14),
                            Text(
                              'Created: ${formatDateTime(p.createdAt)}   •   Updated: ${formatDateTime(p.updatedAt)}',
                              style: Theme.of(context).textTheme.bodySmall,
                            ),
                            const SizedBox(height: 20),
                            Wrap(
                              spacing: 10,
                              runSpacing: 10,
                              children: [
                                ElevatedButton.icon(
                                  onPressed: () {
                                    Navigator.of(context).pop();
                                    widget.onNavigate(2, projectId: p.id);
                                  },
                                  icon: const Icon(Icons.storage_outlined, size: 16),
                                  label: const Text('Schema Explorer'),
                                ),
                                OutlinedButton.icon(
                                  onPressed: () {
                                    Navigator.of(context).pop();
                                    widget.onNavigate(3, projectId: p.id);
                                  },
                                  icon: const Icon(Icons.code_rounded, size: 16),
                                  label: const Text('Source Analyzer'),
                                ),
                                OutlinedButton.icon(
                                  onPressed: () async {
                                    final ok = await showDialog<bool>(
                                      context: context,
                                      builder: (_) => ProjectFormDialog(
                                        initial: p,
                                        onSave: ({
                                          required name,
                                          description,
                                          required databaseType,
                                          required programmingLanguage,
                                          required applicationType,
                                        }) async {
                                          await _service.updateProject(
                                            id: p.id,
                                            name: name,
                                            description: description,
                                            databaseType: databaseType,
                                            programmingLanguage: programmingLanguage,
                                            applicationType: applicationType,
                                          );
                                        },
                                      ),
                                    );
                                    if (ok == true) _load();
                                  },
                                  icon: const Icon(Icons.edit_outlined, size: 16),
                                  label: const Text('Edit'),
                                ),
                              ],
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
    );
  }
}
