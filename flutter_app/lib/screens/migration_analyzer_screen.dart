import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../models/migration_model.dart';
import '../models/project_model.dart';
import '../models/schema_model.dart';
import '../services/analysis_service.dart';
import '../services/migration_service.dart';
import '../services/project_service.dart';
import '../widgets/empty_state.dart';
import '../widgets/status_badge.dart';

const _changeTypes = <(String, String)>[
  ('rename_column', 'Rename Column'),
  ('delete_column', 'Delete Column'),
  ('add_column', 'Add Column'),
  ('change_column_type', 'Change Column Data Type'),
  ('rename_table', 'Rename Table'),
  ('delete_table', 'Delete Table'),
  ('add_constraint', 'Add Constraint'),
  ('remove_constraint', 'Remove Constraint'),
  ('modify_nullability', 'Modify Nullability'),
  ('modify_foreign_key', 'Modify Foreign Key'),
];

class _DraftScenario {
  String changeType;
  String targetTable;
  String? targetColumn;
  String newValue;
  _DraftScenario({
    required this.changeType,
    required this.targetTable,
    this.targetColumn,
    this.newValue = '',
  });
}

class MigrationAnalyzerScreen extends StatefulWidget {
  final String? initialProjectId;
  final void Function(int navIndex, {String? projectId}) onNavigate;

  const MigrationAnalyzerScreen({
    super.key,
    this.initialProjectId,
    required this.onNavigate,
  });

  @override
  State<MigrationAnalyzerScreen> createState() => _MigrationAnalyzerScreenState();
}

class _MigrationAnalyzerScreenState extends State<MigrationAnalyzerScreen> {
  final _projectService = ProjectService();
  final _analysisService = AnalysisService();
  final _migrationService = MigrationService();

  List<ProjectModel> _projects = [];
  String? _selectedProjectId;
  SchemaDetailModel? _schema;

  // Single proposal controls
  String _changeType = 'rename_column';
  String? _targetTable;
  String? _targetColumn;
  final _newNameCtrl = TextEditingController();
  final _dataTypeCtrl = TextEditingController(text: 'VARCHAR(255)');
  final _defaultCtrl = TextEditingController();
  String _constraintType = 'UNIQUE';
  String? _refTable;
  bool _isNullable = true;

  MigrationAnalysisModel? _result;
  List<WhatIfScenarioResultModel> _simResults = [];
  final List<_DraftScenario> _simQueue = [];

  bool _loadingProjects = true;
  bool _loadingSchema = false;
  bool _running = false;
  bool _simulating = false;
  int _tabIndex = 0;

  @override
  void initState() {
    super.initState();
    _selectedProjectId = widget.initialProjectId;
    _loadProjects();
  }

  @override
  void didUpdateWidget(covariant MigrationAnalyzerScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.initialProjectId != null && widget.initialProjectId != _selectedProjectId) {
      setState(() => _selectedProjectId = widget.initialProjectId);
      _loadSchema(widget.initialProjectId!);
    }
  }

  @override
  void dispose() {
    _newNameCtrl.dispose();
    _dataTypeCtrl.dispose();
    _defaultCtrl.dispose();
    super.dispose();
  }

  void _toast(String msg) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg)));
  }

  Future<void> _loadProjects() async {
    setState(() => _loadingProjects = true);
    try {
      final list = await _projectService.listProjects();
      if (!mounted) return;
      setState(() {
        _projects = list;
        if (_selectedProjectId == null || !list.any((p) => p.id == _selectedProjectId)) {
          _selectedProjectId = list.isNotEmpty ? list.first.id : null;
        }
      });
      if (_selectedProjectId != null) {
        await _loadSchema(_selectedProjectId!);
      }
    } catch (e) {
      _toast(extractApiError(e, 'Failed to load projects.'));
    } finally {
      if (mounted) setState(() => _loadingProjects = false);
    }
  }

  Future<void> _loadSchema(String projectId) async {
    setState(() {
      _loadingSchema = true;
      _result = null;
      _simResults = [];
    });
    try {
      final schema = await _analysisService.getSchema(projectId);
      if (!mounted) return;
      final firstTable = schema.tables.isNotEmpty ? schema.tables.first : null;
      setState(() {
        _schema = schema;
        _targetTable = firstTable?.tableName;
        _targetColumn = firstTable != null && firstTable.columns.isNotEmpty
            ? firstTable.columns.first.columnName
            : null;
        _refTable = firstTable?.tableName;
      });
    } catch (e) {
      _toast(extractApiError(e, 'Failed to load schema.'));
    } finally {
      if (mounted) setState(() => _loadingSchema = false);
    }
  }

  Map<String, dynamic> _buildProposedSpec() {
    switch (_changeType) {
      case 'rename_table':
        return {'new_table_name': _newNameCtrl.text.trim()};
      case 'rename_column':
        return {'new_column_name': _newNameCtrl.text.trim()};
      case 'add_column':
        return {
          'new_column_name': _newNameCtrl.text.trim(),
          'data_type': _dataTypeCtrl.text.trim(),
          'is_nullable': _isNullable,
          if (_defaultCtrl.text.trim().isNotEmpty) 'default_value': _defaultCtrl.text.trim(),
        };
      case 'change_column_type':
        return {'new_data_type': _dataTypeCtrl.text.trim()};
      case 'modify_nullability':
        return {'is_nullable': _isNullable};
      case 'add_constraint':
      case 'remove_constraint':
        return {
          'constraint_type': _constraintType,
          if (_refTable != null) 'reference_table': _refTable,
          'reference_column': 'id',
        };
      case 'modify_foreign_key':
        return {
          if (_refTable != null) 'reference_table': _refTable,
          'reference_column': _newNameCtrl.text.trim().isEmpty ? 'id' : _newNameCtrl.text.trim(),
        };
      default:
        return {};
    }
  }

  bool get _needsColumn => !['rename_table', 'delete_table', 'add_column'].contains(_changeType);

  Future<void> _runAnalysis() async {
    if (_selectedProjectId == null || _targetTable == null) return;
    setState(() => _running = true);
    try {
      final res = await _migrationService.analyze(
        projectId: _selectedProjectId!,
        changeType: _changeType,
        targetTable: _targetTable!,
        targetColumn: _needsColumn ? _targetColumn : null,
        proposedSpec: _buildProposedSpec(),
      );
      if (mounted) setState(() => _result = res);
      _toast('Impact analysis complete: ${res.overallRiskLevel} risk.');
    } catch (e) {
      _toast(extractApiError(e, 'Migration analysis failed.'));
    } finally {
      if (mounted) setState(() => _running = false);
    }
  }

  void _addToWhatIfQueue() {
    if (_targetTable == null) return;
    if (_simQueue.length >= 5) {
      _toast('Maximum 5 scenarios can be compared at once.');
      return;
    }
    setState(() {
      _simQueue.add(_DraftScenario(
        changeType: _changeType,
        targetTable: _targetTable!,
        targetColumn: _needsColumn ? _targetColumn : null,
        newValue: _newNameCtrl.text.trim(),
      ));
    });
    _toast('Added scenario ${_simQueue.length} to What-If Simulator.');
  }

  Future<void> _runSimulation() async {
    if (_selectedProjectId == null || _simQueue.isEmpty) return;
    setState(() => _simulating = true);
    try {
      final payloads = _simQueue.map((s) {
        final spec = <String, dynamic>{};
        if (s.changeType == 'rename_column') spec['new_column_name'] = s.newValue.isEmpty ? 'renamed_col' : s.newValue;
        if (s.changeType == 'rename_table') spec['new_table_name'] = s.newValue.isEmpty ? 'renamed_tbl' : s.newValue;
        if (s.changeType == 'add_column') {
          spec['new_column_name'] = s.newValue.isEmpty ? 'new_col' : s.newValue;
          spec['data_type'] = 'VARCHAR(255)';
          spec['is_nullable'] = true;
        }
        if (s.changeType == 'change_column_type') spec['new_data_type'] = s.newValue.isEmpty ? 'TEXT' : s.newValue;
        return {
          'change_type': s.changeType,
          'target_table': s.targetTable,
          'target_column': s.targetColumn,
          'proposed_spec': spec,
        };
      }).toList();
      final res = await _migrationService.simulate(projectId: _selectedProjectId!, scenarios: payloads);
      if (mounted) setState(() => _simResults = res);
    } catch (e) {
      _toast(extractApiError(e, 'Simulation failed.'));
    } finally {
      if (mounted) setState(() => _simulating = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_loadingProjects) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_projects.isEmpty) {
      return Center(
        child: EmptyStateCard(
          icon: Icons.warning_amber_rounded,
          title: 'Create a project first',
          message: 'Upload a PostgreSQL schema inside a project before proposing migrations.',
          action: ElevatedButton(onPressed: () => widget.onNavigate(1), child: const Text('Go to My Projects')),
        ),
      );
    }

    final tables = _schema?.tables ?? [];
    final selectedTable = _targetTable == null
        ? null
        : tables.where((t) => t.tableName == _targetTable).firstOrNull;
    final columns = selectedTable?.columns ?? [];

    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Wrap(
          alignment: WrapAlignment.spaceBetween,
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 12,
          runSpacing: 10,
          children: [
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Migration Impact Analyzer', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                const SizedBox(height: 4),
                Text('Rule-based deterministic analysis against your immutable uploaded schema.', style: Theme.of(context).textTheme.bodySmall),
              ],
            ),
            SizedBox(
              width: 220,
              child: DropdownButtonFormField<String>(
                isExpanded: true,
                initialValue: _selectedProjectId,
                decoration: const InputDecoration(labelText: 'Project'),
                items: _projects
                    .map((p) => DropdownMenuItem(value: p.id, child: Text(p.name, overflow: TextOverflow.ellipsis)))
                    .toList(),
                onChanged: (v) {
                  if (v == null) return;
                  setState(() => _selectedProjectId = v);
                  _loadSchema(v);
                },
              ),
            ),
          ],
        ),
        const SizedBox(height: 16),

        SegmentedButton<int>(
          segments: const [
            ButtonSegment(value: 0, icon: Icon(Icons.analytics_outlined, size: 16), label: Text('Impact Analyzer')),
            ButtonSegment(value: 1, icon: Icon(Icons.compare_arrows_rounded, size: 16), label: Text('What-If Simulator')),
          ],
          selected: {_tabIndex},
          onSelectionChanged: (s) => setState(() => _tabIndex = s.first),
        ),
        const SizedBox(height: 18),

        if (_loadingSchema)
          const Padding(padding: EdgeInsets.all(40), child: Center(child: CircularProgressIndicator()))
        else if (tables.isEmpty)
          EmptyStateCard(
            icon: Icons.storage_outlined,
            title: 'No schema uploaded for this project',
            message: 'Upload a PostgreSQL .sql file in Schema Explorer before running migration impact checks.',
            action: ElevatedButton(
              onPressed: () => widget.onNavigate(2, projectId: _selectedProjectId),
              child: const Text('Open Schema Explorer'),
            ),
          )
        else ...[
          // Proposal Builder Card
          Card(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Propose Schema Change', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                  const SizedBox(height: 14),
                  Wrap(
                    spacing: 12,
                    runSpacing: 12,
                    children: [
                      SizedBox(
                        width: 265,
                        child: DropdownButtonFormField<String>(
                          isExpanded: true,
                          initialValue: _changeType,
                          decoration: const InputDecoration(labelText: 'Modification Type'),
                          items: _changeTypes
                              .map((ct) => DropdownMenuItem(value: ct.$1, child: Text(ct.$2)))
                              .toList(),
                          onChanged: (v) {
                            if (v == null) return;
                            setState(() => _changeType = v);
                          },
                        ),
                      ),
                      SizedBox(
                        width: 210,
                        child: DropdownButtonFormField<String>(
                          isExpanded: true,
                          initialValue: _targetTable,
                          decoration: const InputDecoration(labelText: 'Target Table'),
                          items: tables
                              .map((t) => DropdownMenuItem(value: t.tableName, child: Text(t.tableName)))
                              .toList(),
                          onChanged: (v) {
                            if (v == null) return;
                            final tbl = tables.firstWhere((t) => t.tableName == v);
                            setState(() {
                              _targetTable = v;
                              _targetColumn = tbl.columns.isNotEmpty ? tbl.columns.first.columnName : null;
                            });
                          },
                        ),
                      ),
                      if (_needsColumn)
                        SizedBox(
                          width: 210,
                          child: DropdownButtonFormField<String>(
                            isExpanded: true,
                            initialValue: columns.any((c) => c.columnName == _targetColumn)
                                ? _targetColumn
                                : (columns.isNotEmpty ? columns.first.columnName : null),
                            decoration: const InputDecoration(labelText: 'Target Column'),
                            items: columns
                                .map((c) => DropdownMenuItem(value: c.columnName, child: Text(c.columnName)))
                                .toList(),
                            onChanged: (v) => setState(() => _targetColumn = v),
                          ),
                        ),
                      if (['rename_column', 'rename_table', 'add_column'].contains(_changeType))
                        SizedBox(
                          width: 220,
                          child: TextField(
                            controller: _newNameCtrl,
                            decoration: InputDecoration(
                              labelText: _changeType == 'rename_table' ? 'New Table Name *' : 'New Column Name *',
                              hintText: _changeType == 'rename_table' ? 'e.g., learners' : 'e.g., full_name',
                            ),
                          ),
                        ),
                      if (['add_column', 'change_column_type'].contains(_changeType))
                        SizedBox(
                          width: 190,
                          child: TextField(
                            controller: _dataTypeCtrl,
                            decoration: const InputDecoration(labelText: 'Data Type'),
                          ),
                        ),
                      if (_changeType == 'add_column')
                        SizedBox(
                          width: 190,
                          child: TextField(
                            controller: _defaultCtrl,
                            decoration: const InputDecoration(labelText: 'Default (optional)'),
                          ),
                        ),
                      if (['add_constraint', 'remove_constraint'].contains(_changeType))
                        SizedBox(
                          width: 190,
                          child: DropdownButtonFormField<String>(
                            isExpanded: true,
                            initialValue: _constraintType,
                            decoration: const InputDecoration(labelText: 'Constraint'),
                            items: const [
                              DropdownMenuItem(value: 'UNIQUE', child: Text('UNIQUE')),
                              DropdownMenuItem(value: 'NOT NULL', child: Text('NOT NULL')),
                              DropdownMenuItem(value: 'CHECK', child: Text('CHECK')),
                              DropdownMenuItem(value: 'FOREIGN KEY', child: Text('FOREIGN KEY')),
                            ],
                            onChanged: (v) => setState(() => _constraintType = v ?? 'UNIQUE'),
                          ),
                        ),
                      if (_changeType == 'modify_foreign_key' ||
                          (_changeType == 'add_constraint' && _constraintType == 'FOREIGN KEY'))
                        SizedBox(
                          width: 200,
                          child: DropdownButtonFormField<String>(
                            isExpanded: true,
                            initialValue: tables.any((t) => t.tableName == _refTable)
                                ? _refTable
                                : tables.first.tableName,
                            decoration: const InputDecoration(labelText: 'Reference Table'),
                            items: tables
                                .map((t) => DropdownMenuItem(value: t.tableName, child: Text(t.tableName)))
                                .toList(),
                            onChanged: (v) => setState(() => _refTable = v),
                          ),
                        ),
                    ],
                  ),
                  if (['add_column', 'modify_nullability'].contains(_changeType)) ...[
                    const SizedBox(height: 10),
                    CheckboxListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Column is nullable (ALLOW NULL)', style: TextStyle(fontSize: 13)),
                      value: _isNullable,
                      onChanged: (v) => setState(() => _isNullable = v ?? true),
                    ),
                  ],
                  const SizedBox(height: 16),
                  Wrap(
                    spacing: 10,
                    runSpacing: 8,
                    children: [
                      if (_tabIndex == 0)
                        ElevatedButton.icon(
                          onPressed: _running ? null : _runAnalysis,
                          icon: const Icon(Icons.play_arrow_rounded, size: 18),
                          label: Text(_running ? 'Analyzing...' : 'Run Impact Analysis'),
                        )
                      else ...[
                        OutlinedButton.icon(
                          onPressed: _addToWhatIfQueue,
                          icon: const Icon(Icons.add, size: 16),
                          label: const Text('Add Scenario'),
                        ),
                        ElevatedButton.icon(
                          onPressed: _simulating || _simQueue.isEmpty ? null : _runSimulation,
                          icon: const Icon(Icons.compare_arrows_rounded, size: 18),
                          label: Text(_simulating ? 'Simulating...' : 'Compare ${_simQueue.length} Scenario(s)'),
                        ),
                      ],
                    ],
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 20),

          if (_tabIndex == 0 && _result != null) _buildAnalysisResult(_result!),
          if (_tabIndex == 1) _buildWhatIfView(),
        ],
      ],
    );
  }

  Widget _buildAnalysisResult(MigrationAnalysisModel r) {
    final riskColor = AppColors.riskColor(r.overallRiskLevel);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Card(
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(14),
            side: BorderSide(color: riskColor.withValues(alpha: 0.6), width: 1.5),
          ),
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(
                  spacing: 10,
                  runSpacing: 8,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    StatusBadge(label: '${r.overallRiskLevel} RISK', color: riskColor),
                    StatusBadge(label: r.readinessStatus, color: riskColor),
                    StatusBadge(label: '${r.confirmedFindingsCount} confirmed', color: AppColors.cyan),
                    if (r.uncertainFindingsCount > 0)
                      StatusBadge(label: '${r.uncertainFindingsCount} needs manual review', color: AppColors.warning),
                  ],
                ),
                const SizedBox(height: 12),
                Text(r.changeSummary, style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                const SizedBox(height: 6),
                Text(r.ruleExplanation, style: Theme.of(context).textTheme.bodySmall),
                if (r.proposedDdl != null) ...[
                  const SizedBox(height: 14),
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: Theme.of(context).dividerColor),
                    ),
                    child: SelectableText(
                      r.proposedDdl!,
                      style: GoogleFonts.jetBrainsMono(fontSize: 12, color: AppColors.cyan),
                    ),
                  ),
                ],
                const SizedBox(height: 14),
                OutlinedButton.icon(
                  onPressed: () => widget.onNavigate(6, projectId: _selectedProjectId),
                  icon: const Icon(Icons.shield_outlined, size: 16),
                  label: const Text('Open Risk Assessment Center'),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        if (r.findings.isEmpty)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(18),
              child: Row(
                children: const [
                  Icon(Icons.check_circle_outline, color: AppColors.success),
                  SizedBox(width: 10),
                  Expanded(child: Text('No confirmed breaking dependencies detected for this proposed change.')),
                ],
              ),
            ),
          )
        else
          ...r.findings.map((f) {
            final fColor = AppColors.riskColor(f.riskLevel);
            return Card(
              margin: const EdgeInsets.only(bottom: 12),
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Wrap(
                      spacing: 8,
                      runSpacing: 6,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        StatusBadge(label: f.riskLevel, color: fColor),
                        StatusBadge(
                          label: f.confidenceLevel == 'uncertain' ? 'Needs Manual Review' : f.confidenceLevel,
                          color: f.confidenceLevel == 'uncertain' ? AppColors.warning : AppColors.success,
                        ),
                        if (f.sourceFile != null)
                          Text(
                            '${f.sourceFile}${f.lineNumber != null ? ':${f.lineNumber}' : ''}${f.functionName != null ? ' → ${f.functionName}' : ''}',
                            style: GoogleFonts.jetBrainsMono(fontSize: 11, color: AppColors.electricBlue),
                          ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    Text(f.explanation, style: const TextStyle(fontSize: 13)),
                    if (f.affectedQuery != null) ...[
                      const SizedBox(height: 8),
                      SelectableText(f.affectedQuery!, style: GoogleFonts.jetBrainsMono(fontSize: 11, color: Colors.grey)),
                    ],
                    if (f.recommendedAction != null) ...[
                      const SizedBox(height: 8),
                      Text('Recommended: ${f.recommendedAction!}', style: const TextStyle(fontSize: 12, color: AppColors.cyan)),
                    ],
                  ],
                ),
              ),
            );
          }),
      ],
    );
  }

  Widget _buildWhatIfView() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (_simQueue.isNotEmpty)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      const Text('Queued Scenarios', style: TextStyle(fontWeight: FontWeight.w700)),
                      TextButton(
                        onPressed: () => setState(() {
                          _simQueue.clear();
                          _simResults = [];
                        }),
                        child: const Text('Clear all'),
                      ),
                    ],
                  ),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: _simQueue.asMap().entries.map((e) {
                      final s = e.value;
                      return Chip(
                        label: Text('${s.changeType}: ${s.targetTable}${s.targetColumn != null ? '.${s.targetColumn}' : ''}'),
                        onDeleted: () => setState(() => _simQueue.removeAt(e.key)),
                      );
                    }).toList(),
                  ),
                ],
              ),
            ),
          ),
        if (_simResults.isNotEmpty) ...[
          const SizedBox(height: 16),
          LayoutBuilder(
            builder: (context, constraints) {
              final cols = constraints.maxWidth >= 900 ? 3 : constraints.maxWidth >= 600 ? 2 : 1;
              final itemW = (constraints.maxWidth - (cols - 1) * 14) / cols;
              return Wrap(
                spacing: 14,
                runSpacing: 14,
                children: _simResults.map((r) {
                  final rc = AppColors.riskColor(r.overallRiskLevel);
                  return SizedBox(
                    width: itemW,
                    child: Card(
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(14),
                        side: BorderSide(color: rc.withValues(alpha: 0.55)),
                      ),
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Text(r.label, style: const TextStyle(fontWeight: FontWeight.w800)),
                                StatusBadge(label: r.overallRiskLevel, color: rc),
                              ],
                            ),
                            const SizedBox(height: 8),
                            Text(r.changeSummary, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
                            const SizedBox(height: 6),
                            Text('Confirmed: ${r.confirmedFindingsCount} • Uncertain: ${r.uncertainFindingsCount}', style: Theme.of(context).textTheme.bodySmall),
                            const SizedBox(height: 6),
                            Text(r.topRecommendation, style: const TextStyle(fontSize: 11.5, color: AppColors.cyan)),
                          ],
                        ),
                      ),
                    ),
                  );
                }).toList(),
              );
            },
          ),
        ],
      ],
    );
  }
}
