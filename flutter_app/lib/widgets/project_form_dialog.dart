import 'package:flutter/material.dart';
import '../models/project_model.dart';

class ProjectFormDialog extends StatefulWidget {
  final ProjectModel? initial;
  final Future<void> Function({
    required String name,
    String? description,
    required String databaseType,
    required String programmingLanguage,
    required String applicationType,
  }) onSave;

  const ProjectFormDialog({
    super.key,
    this.initial,
    required this.onSave,
  });

  @override
  State<ProjectFormDialog> createState() => _ProjectFormDialogState();
}

class _ProjectFormDialogState extends State<ProjectFormDialog> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _nameCtrl;
  late final TextEditingController _descCtrl;
  late String _dbType;
  late String _language;
  late String _appType;
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    _nameCtrl = TextEditingController(text: widget.initial?.name ?? '');
    _descCtrl = TextEditingController(text: widget.initial?.description ?? '');
    _dbType = widget.initial?.databaseType ?? 'postgresql';
    _language = widget.initial?.programmingLanguage ?? 'python';
    _appType = widget.initial?.applicationType ?? 'backend_api';
  }

  @override
  void dispose() {
    _nameCtrl.dispose();
    _descCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() => _saving = true);
    try {
      await widget.onSave(
        name: _nameCtrl.text.trim(),
        description: _descCtrl.text.trim().isEmpty ? null : _descCtrl.text.trim(),
        databaseType: _dbType,
        programmingLanguage: _language,
        applicationType: _appType,
      );
      if (mounted) Navigator.of(context).pop(true);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final isEditing = widget.initial != null;
    return AlertDialog(
      title: Text(isEditing ? 'Edit Project' : 'Create New Project'),
      content: SizedBox(
        width: 480,
        child: Form(
          key: _formKey,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextFormField(
                  controller: _nameCtrl,
                  decoration: const InputDecoration(
                    labelText: 'Project Name *',
                    hintText: 'e.g., University Student Portal',
                  ),
                  validator: (val) {
                    if (val == null || val.trim().length < 2) {
                      return 'Project name must be at least 2 characters.';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: 14),
                Row(
                  children: [
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        isExpanded: true,
                        initialValue: _dbType,
                        decoration: const InputDecoration(labelText: 'Database'),
                        items: const [
                          DropdownMenuItem(value: 'postgresql', child: Text('PostgreSQL')),
                        ],
                        onChanged: (v) => setState(() => _dbType = v ?? 'postgresql'),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        isExpanded: true,
                        initialValue: _language,
                        decoration: const InputDecoration(labelText: 'Language'),
                        items: const [
                          DropdownMenuItem(value: 'python', child: Text('Python')),
                          DropdownMenuItem(value: 'java', child: Text('Java')),
                          DropdownMenuItem(value: 'sql', child: Text('SQL')),
                          DropdownMenuItem(value: 'mixed', child: Text('Mixed')),
                        ],
                        onChanged: (v) => setState(() => _language = v ?? 'python'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                DropdownButtonFormField<String>(
                  isExpanded: true,
                  initialValue: _appType,
                  decoration: const InputDecoration(labelText: 'Application Type'),
                  items: const [
                    DropdownMenuItem(value: 'backend_api', child: Text('Backend API')),
                    DropdownMenuItem(value: 'web_app', child: Text('Web App')),
                    DropdownMenuItem(value: 'microservice', child: Text('Microservice')),
                    DropdownMenuItem(value: 'data_pipeline', child: Text('Data Pipeline')),
                    DropdownMenuItem(value: 'other', child: Text('Other')),
                  ],
                  onChanged: (v) => setState(() => _appType = v ?? 'backend_api'),
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _descCtrl,
                  maxLines: 3,
                  decoration: const InputDecoration(
                    labelText: 'Description',
                    hintText: 'Briefly describe the schema and backend services...',
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
      actions: [
        OutlinedButton(
          onPressed: _saving ? null : () => Navigator.of(context).pop(false),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _saving ? null : _submit,
          child: Text(_saving
              ? 'Saving...'
              : isEditing
                  ? 'Save Changes'
                  : 'Create Project'),
        ),
      ],
    );
  }
}
