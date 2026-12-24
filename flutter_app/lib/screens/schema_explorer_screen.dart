import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../models/project_model.dart';
import '../models/schema_model.dart';
import '../services/analysis_service.dart';
import '../services/project_service.dart';
import '../widgets/empty_state.dart';
import '../widgets/status_badge.dart';

class SchemaExplorerScreen extends StatefulWidget {
  final String? initialProjectId;
  final void Function(int navIndex, {String? projectId}) onNavigate;

  const SchemaExplorerScreen({
    super.key,
    this.initialProjectId,
    required this.onNavigate,
  });

  @override
  State<SchemaExplorerScreen> createState() => _SchemaExplorerScreenState();
}

class _SchemaExplorerScreenState extends State<SchemaExplorerScreen> {
  final _projectService = ProjectService();
  final _analysisService = AnalysisService();
  final _searchCtrl = TextEditingController();

  List<ProjectModel> _projects = [];
  String? _selectedProjectId;
  SchemaDetailModel? _schema;
  String? _selectedTableName;
  final Set<String> _collapsedTables = {};
  bool _showFullSql = false;
  bool _loadingProjects = true;
  bool _loadingSchema = false;
  bool _uploading = false;

  @override
  void initState() {
    super.initState();
    _selectedProjectId = widget.initialProjectId;
    _loadProjects();
  }

  @override
  void didUpdateWidget(covariant SchemaExplorerScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.initialProjectId != null && widget.initialProjectId != _selectedProjectId) {
      setState(() => _selectedProjectId = widget.initialProjectId);
      _loadSchema(widget.initialProjectId!);
    }
  }

  @override
  void dispose() {
    _searchCtrl.dispose();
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

  Future<void> _loadSchema(String projectId, {String? versionId}) async {
    setState(() => _loadingSchema = true);
    try {
      final data = await _analysisService.getSchema(projectId, versionId: versionId);
      if (!mounted) return;
      setState(() {
        _schema = data;
        _selectedTableName = data.tables.isNotEmpty ? data.tables.first.tableName : null;
      });
    } catch (e) {
      _toast(extractApiError(e, 'Failed to load schema.'));
    } finally {
      if (mounted) setState(() => _loadingSchema = false);
    }
  }

  Future<void> _pickAndUploadSql() async {
    if (_selectedProjectId == null) return;
    try {
      final picked = await FilePicker.pickFile(
        type: FileType.custom,
        allowedExtensions: const ['sql'],
      );
      if (picked == null) return;
      setState(() => _uploading = true);
      final bytes = await picked.readAsBytes();
      final (schema, warnings) = await _analysisService.uploadSchema(
        projectId: _selectedProjectId!,
        filename: picked.name,
        bytes: bytes,
      );
      if (!mounted) return;
      setState(() {
        _schema = schema;
        _selectedTableName = schema.tables.isNotEmpty ? schema.tables.first.tableName : null;
      });
      _toast('Parsed ${schema.tables.length} tables (v${schema.versionNumber}).');
      if (warnings.isNotEmpty) {
        _toast('${warnings.length} SQLGlot warning(s) noted.');
      }
    } catch (e) {
      _toast(extractApiError(e, 'Schema upload failed.'));
    } finally {
      if (mounted) setState(() => _uploading = false);
    }
  }

  Future<void> _openCompareDialog() async {
    final versions = _schema?.versions ?? [];
    if (_selectedProjectId == null || versions.length < 2) {
      _toast('Upload at least 2 schema versions to compare differences.');
      return;
    }
    try {
      final newest = await _analysisService.getSchema(_selectedProjectId!, versionId: versions.first.id);
      final previous = await _analysisService.getSchema(_selectedProjectId!, versionId: versions[1].id);
      final oldMap = {for (final t in previous.tables) t.tableName: t};
      final newMap = {for (final t in newest.tables) t.tableName: t};

      final diffs = <(String, String, Color)>[];
      for (final name in newMap.keys) {
        if (!oldMap.containsKey(name)) {
          diffs.add(('ADDED TABLE', name, AppColors.success));
        } else {
          final oldCols = {for (final c in oldMap[name]!.columns) c.columnName: c};
          final newCols = {for (final c in newMap[name]!.columns) c.columnName: c};
          for (final cname in newCols.keys) {
            if (!oldCols.containsKey(cname)) {
              diffs.add(('ADDED COL', '$name.$cname (${newCols[cname]!.dataType})', AppColors.success));
            } else if (oldCols[cname]!.dataType != newCols[cname]!.dataType ||
                oldCols[cname]!.isNullable != newCols[cname]!.isNullable) {
              diffs.add((
                'MODIFIED',
                '$name.$cname: ${oldCols[cname]!.dataType} → ${newCols[cname]!.dataType}',
                AppColors.warning,
              ));
            }
          }
          for (final cname in oldCols.keys) {
            if (!newCols.containsKey(cname)) {
              diffs.add(('REMOVED COL', '$name.$cname', AppColors.critical));
            }
          }
        }
      }
      for (final name in oldMap.keys) {
        if (!newMap.containsKey(name)) {
          diffs.add(('REMOVED TABLE', name, AppColors.critical));
        }
      }

      if (!mounted) return;
      showDialog(
        context: context,
        builder: (_) => AlertDialog(
          title: Text('Schema Diff: v${previous.versionNumber} → v${newest.versionNumber}'),
          content: SizedBox(
            width: 560,
            child: diffs.isEmpty
                ? const Text('No structural differences detected between the two latest versions.')
                : SingleChildScrollView(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: diffs
                          .map((d) => Padding(
                                padding: const EdgeInsets.only(bottom: 8),
                                child: Row(
                                  children: [
                                    StatusBadge(label: d.$1, color: d.$3),
                                    const SizedBox(width: 10),
                                    Expanded(
                                      child: Text(d.$2, style: GoogleFonts.jetBrainsMono(fontSize: 12)),
                                    ),
                                  ],
                                ),
                              ))
                          .toList(),
                    ),
                  ),
          ),
          actions: [
            ElevatedButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Close')),
          ],
        ),
      );
    } catch (e) {
      _toast(extractApiError(e, 'Failed to compare schema versions.'));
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
          icon: Icons.storage_outlined,
          title: 'Create a project first',
          message: 'Schema Explorer stores versioned PostgreSQL schemas per project.',
          action: ElevatedButton(
            onPressed: () => widget.onNavigate(1),
            child: const Text('Go to My Projects'),
          ),
        ),
      );
    }

    final tables = _schema?.tables ?? [];
    final rels = _schema?.relationships ?? [];
    final q = _searchCtrl.text.trim().toLowerCase();
    final filtered = q.isEmpty
        ? tables
        : tables.where((t) => t.tableName.toLowerCase().contains(q)).toList();
    final selectedTable = _selectedTableName == null
        ? null
        : tables.where((t) => t.tableName == _selectedTableName).firstOrNull;
    final relatedSet = <String>{};
    if (_selectedTableName != null) {
      for (final r in rels) {
        if (r.sourceTable == _selectedTableName || r.targetTable == _selectedTableName) {
          relatedSet.add(r.sourceTable);
          relatedSet.add(r.targetTable);
        }
      }
    }

    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Wrap(
          alignment: WrapAlignment.spaceBetween,
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 12,
          runSpacing: 12,
          children: [
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Database Schema Explorer', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                const SizedBox(height: 4),
                Text('Upload PostgreSQL .sql files parsed statically by SQLGlot — never executed.', style: Theme.of(context).textTheme.bodySmall),
              ],
            ),
            Wrap(
              spacing: 10,
              runSpacing: 8,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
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
                ElevatedButton.icon(
                  onPressed: _uploading ? null : _pickAndUploadSql,
                  icon: const Icon(Icons.upload_file_outlined, size: 18),
                  label: Text(_uploading ? 'Parsing...' : 'Upload .sql Schema'),
                ),
              ],
            ),
          ],
        ),
        const SizedBox(height: 20),

        if (_loadingSchema)
          const Padding(
            padding: EdgeInsets.all(40),
            child: Center(child: CircularProgressIndicator()),
          )
        else if (tables.isEmpty)
          EmptyStateCard(
            icon: Icons.table_chart_outlined,
            title: 'No schema uploaded yet',
            message: 'Upload a PostgreSQL .sql DDL file (like sample_projects/sql_schemas/university_portal.sql) to inspect tables, columns, keys, and relationships.',
            action: ElevatedButton.icon(
              onPressed: _uploading ? null : _pickAndUploadSql,
              icon: const Icon(Icons.upload_file_outlined, size: 18),
              label: const Text('Upload .sql File'),
            ),
          )
        else ...[
          if ((_schema?.warnings ?? []).isNotEmpty) ...[
            Card(
              color: AppColors.warning.withValues(alpha: 0.1),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Icon(Icons.warning_amber_rounded, color: AppColors.warning, size: 18),
                        const SizedBox(width: 8),
                        Text(
                          '${_schema!.warnings.length} Parser Notice(s)',
                          style: const TextStyle(fontWeight: FontWeight.w700, color: AppColors.warning),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    ..._schema!.warnings.take(5).map((w) => Text('• $w', style: const TextStyle(fontSize: 12))),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 16),
          ],
          Wrap(
            spacing: 12,
            runSpacing: 10,
            alignment: WrapAlignment.spaceBetween,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              SizedBox(
                width: 280,
                child: TextField(
                  controller: _searchCtrl,
                  onChanged: (_) => setState(() {}),
                  decoration: const InputDecoration(
                    hintText: 'Search tables...',
                    prefixIcon: Icon(Icons.search, size: 18),
                  ),
                ),
              ),
              Wrap(
                spacing: 10,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  Text('${tables.length} tables • ${rels.length} FK links', style: Theme.of(context).textTheme.bodySmall),
                  if ((_schema?.versions.length ?? 0) >= 2)
                    OutlinedButton.icon(
                      onPressed: _openCompareDialog,
                      icon: const Icon(Icons.compare_arrows_rounded, size: 16),
                      label: const Text('Compare Versions'),
                    ),
                  OutlinedButton.icon(
                    onPressed: () => setState(() => _showFullSql = !_showFullSql),
                    icon: const Icon(Icons.code, size: 16),
                    label: Text(_showFullSql ? 'Hide SQL' : 'View Full SQL'),
                  ),
                ],
              ),
            ],
          ),
          const SizedBox(height: 16),

          if (_showFullSql && _schema?.rawSql != null) ...[
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: SelectableText(
                  _schema!.rawSql!,
                  style: GoogleFonts.jetBrainsMono(fontSize: 12, height: 1.5),
                ),
              ),
            ),
            const SizedBox(height: 16),
          ],

          LayoutBuilder(
            builder: (context, constraints) {
              final wide = constraints.maxWidth >= 920;
              final tableGrid = Wrap(
                spacing: 14,
                runSpacing: 14,
                children: filtered.map((t) {
                  final isSelected = t.tableName == _selectedTableName;
                  final isRelated = !isSelected && relatedSet.contains(t.tableName);
                  final collapsed = _collapsedTables.contains(t.tableName);
                  final cardWidth = wide
                      ? ((constraints.maxWidth * 0.65) - 22) / 2
                      : constraints.maxWidth;

                  return SizedBox(
                    width: cardWidth < 260 ? constraints.maxWidth : cardWidth,
                    child: InkWell(
                      borderRadius: BorderRadius.circular(14),
                      onTap: () => setState(() => _selectedTableName = t.tableName),
                      child: Card(
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(14),
                          side: BorderSide(
                            color: isSelected
                                ? AppColors.electricBlue
                                : isRelated
                                    ? AppColors.cyan
                                    : Theme.of(context).dividerColor,
                            width: isSelected ? 2 : 1,
                          ),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                              decoration: BoxDecoration(
                                color: Theme.of(context).colorScheme.primary.withValues(alpha: 0.08),
                                borderRadius: const BorderRadius.vertical(top: Radius.circular(13)),
                              ),
                              child: Row(
                                children: [
                                  const Icon(Icons.table_chart_outlined, size: 16, color: AppColors.cyan),
                                  const SizedBox(width: 8),
                                  Expanded(
                                    child: Text(
                                      t.tableName,
                                      style: GoogleFonts.jetBrainsMono(fontWeight: FontWeight.w700, fontSize: 13),
                                    ),
                                  ),
                                  if (isRelated)
                                    const Padding(
                                      padding: EdgeInsets.only(right: 4),
                                      child: StatusBadge(label: 'FK', color: AppColors.cyan),
                                    ),
                                  IconButton(
                                    padding: EdgeInsets.zero,
                                    constraints: const BoxConstraints(),
                                    icon: Icon(collapsed ? Icons.expand_more : Icons.expand_less, size: 18),
                                    onPressed: () {
                                      setState(() {
                                        if (collapsed) {
                                          _collapsedTables.remove(t.tableName);
                                        } else {
                                          _collapsedTables.add(t.tableName);
                                        }
                                      });
                                    },
                                  ),
                                ],
                              ),
                            ),
                            if (!collapsed)
                              ...t.columns.map((c) => Container(
                                    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
                                    decoration: BoxDecoration(
                                      border: Border(top: BorderSide(color: Theme.of(context).dividerColor.withValues(alpha: 0.6))),
                                    ),
                                    child: Row(
                                      children: [
                                        if (c.isPrimaryKey)
                                          const Padding(
                                            padding: EdgeInsets.only(right: 5),
                                            child: Icon(Icons.vpn_key_outlined, size: 13, color: AppColors.warning),
                                          ),
                                        if (c.foreignKeyRef != null)
                                          const Padding(
                                            padding: EdgeInsets.only(right: 5),
                                            child: Icon(Icons.link, size: 13, color: AppColors.cyan),
                                          ),
                                        Expanded(
                                          child: Text(
                                            '${c.columnName}${c.isNullable ? '' : ' *'}',
                                            overflow: TextOverflow.ellipsis,
                                            style: GoogleFonts.jetBrainsMono(fontSize: 12),
                                          ),
                                        ),
                                        Text(
                                          c.dataType,
                                          style: GoogleFonts.jetBrainsMono(
                                            fontSize: 11,
                                            color: Colors.grey.shade500,
                                          ),
                                        ),
                                      ],
                                    ),
                                  )),
                          ],
                        ),
                      ),
                    ),
                  );
                }).toList(),
              );

              final inspector = selectedTable == null
                  ? const SizedBox.shrink()
                  : Card(
                      child: Padding(
                        padding: const EdgeInsets.all(18),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              'SELECTED TABLE',
                              style: TextStyle(color: AppColors.cyan, fontSize: 10, fontWeight: FontWeight.w700, letterSpacing: 1.2),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              '${selectedTable.schemaName}.${selectedTable.tableName}',
                              style: GoogleFonts.jetBrainsMono(fontSize: 16, fontWeight: FontWeight.w700),
                            ),
                            const SizedBox(height: 16),
                            Text('FOREIGN KEYS', style: Theme.of(context).textTheme.labelSmall?.copyWith(fontWeight: FontWeight.w700)),
                            const SizedBox(height: 6),
                            ...rels
                                .where((r) => r.sourceTable == selectedTable.tableName || r.targetTable == selectedTable.tableName)
                                .map((r) => Padding(
                                      padding: const EdgeInsets.only(bottom: 4),
                                      child: Text(
                                        '${r.sourceTable}.${r.sourceColumn} → ${r.targetTable}.${r.targetColumn}',
                                        style: GoogleFonts.jetBrainsMono(fontSize: 11, color: AppColors.cyan),
                                      ),
                                    )),
                            if (rels.every((r) => r.sourceTable != selectedTable.tableName && r.targetTable != selectedTable.tableName))
                              Text('No foreign keys.', style: Theme.of(context).textTheme.bodySmall),
                            const SizedBox(height: 14),
                            Text('INDEXES (${selectedTable.indexes.length})', style: Theme.of(context).textTheme.labelSmall?.copyWith(fontWeight: FontWeight.w700)),
                            const SizedBox(height: 6),
                            if (selectedTable.indexes.isEmpty)
                              Text('No explicit indexes.', style: Theme.of(context).textTheme.bodySmall)
                            else
                              ...selectedTable.indexes.map((idx) => Text(
                                    '${idx['index_name']} (${(idx['columns'] as List? ?? []).join(', ')})',
                                    style: GoogleFonts.jetBrainsMono(fontSize: 11),
                                  )),
                            if (selectedTable.rawSql != null) ...[
                              const SizedBox(height: 14),
                              Text('ORIGINAL SQL', style: Theme.of(context).textTheme.labelSmall?.copyWith(fontWeight: FontWeight.w700)),
                              const SizedBox(height: 6),
                              Container(
                                width: double.infinity,
                                padding: const EdgeInsets.all(10),
                                decoration: BoxDecoration(
                                  borderRadius: BorderRadius.circular(8),
                                  border: Border.all(color: Theme.of(context).dividerColor),
                                ),
                                child: SelectableText(
                                  selectedTable.rawSql!,
                                  style: GoogleFonts.jetBrainsMono(fontSize: 11),
                                ),
                              ),
                            ],
                          ],
                        ),
                      ),
                    );

              if (wide) {
                return Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(flex: 8, child: tableGrid),
                    const SizedBox(width: 18),
                    Expanded(flex: 4, child: inspector),
                  ],
                );
              }
              return Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [tableGrid, const SizedBox(height: 18), inspector],
              );
            },
          ),
        ],
      ],
    );
  }
}
