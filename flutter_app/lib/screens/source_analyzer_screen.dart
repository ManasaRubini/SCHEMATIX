import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../models/project_model.dart';
import '../models/source_model.dart';
import '../services/analysis_service.dart';
import '../services/project_service.dart';
import '../widgets/empty_state.dart';
import '../widgets/status_badge.dart';

class SourceAnalyzerScreen extends StatefulWidget {
  final String? initialProjectId;
  final void Function(int navIndex, {String? projectId}) onNavigate;

  const SourceAnalyzerScreen({
    super.key,
    this.initialProjectId,
    required this.onNavigate,
  });

  @override
  State<SourceAnalyzerScreen> createState() => _SourceAnalyzerScreenState();
}

class _SourceAnalyzerScreenState extends State<SourceAnalyzerScreen> {
  final _projectService = ProjectService();
  final _analysisService = AnalysisService();
  final _filterCtrl = TextEditingController();

  List<ProjectModel> _projects = [];
  String? _selectedProjectId;
  SourceAnalysisModel? _analysis;
  String? _selectedFileId;
  SourceFileContentModel? _fileContent;
  bool _loadingProjects = true;
  bool _loadingSource = false;
  bool _loadingFile = false;
  bool _uploading = false;

  @override
  void initState() {
    super.initState();
    _selectedProjectId = widget.initialProjectId;
    _loadProjects();
  }

  @override
  void didUpdateWidget(covariant SourceAnalyzerScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.initialProjectId != null && widget.initialProjectId != _selectedProjectId) {
      setState(() => _selectedProjectId = widget.initialProjectId);
      _loadSource(widget.initialProjectId!);
    }
  }

  @override
  void dispose() {
    _filterCtrl.dispose();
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
        await _loadSource(_selectedProjectId!);
      }
    } catch (e) {
      _toast(extractApiError(e, 'Failed to load projects.'));
    } finally {
      if (mounted) setState(() => _loadingProjects = false);
    }
  }

  Future<void> _loadSource(String projectId) async {
    setState(() => _loadingSource = true);
    try {
      final data = await _analysisService.getSource(projectId);
      if (!mounted) return;
      setState(() {
        _analysis = data;
        _selectedFileId = data.files.isNotEmpty ? data.files.first.id : null;
      });
      if (_selectedFileId != null) {
        await _loadFileContent(projectId, _selectedFileId!);
      } else {
        setState(() => _fileContent = null);
      }
    } catch (e) {
      _toast(extractApiError(e, 'Failed to load source analysis.'));
    } finally {
      if (mounted) setState(() => _loadingSource = false);
    }
  }

  Future<void> _loadFileContent(String projectId, String fileId) async {
    setState(() => _loadingFile = true);
    try {
      final data = await _analysisService.getFileContent(projectId, fileId);
      if (mounted) setState(() => _fileContent = data);
    } catch (e) {
      _toast(extractApiError(e, 'Failed to load source file.'));
    } finally {
      if (mounted) setState(() => _loadingFile = false);
    }
  }

  Future<void> _pickAndUploadSource() async {
    if (_selectedProjectId == null) return;
    try {
      final picked = await FilePicker.pickFile(
        type: FileType.custom,
        allowedExtensions: const ['py', 'java', 'sql', 'zip'],
      );
      if (picked == null) return;
      setState(() => _uploading = true);
      final bytes = await picked.readAsBytes();
      final res = await _analysisService.uploadSource(
        projectId: _selectedProjectId!,
        filename: picked.name,
        bytes: bytes,
      );
      _toast(
        'Analyzed ${(res['uploaded_files'] as List? ?? []).length} file(s): ${res['extracted_queries_count']} SQL queries detected.',
      );
      await _loadSource(_selectedProjectId!);
    } catch (e) {
      _toast(extractApiError(e, 'Source upload failed.'));
    } finally {
      if (mounted) setState(() => _uploading = false);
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
          icon: Icons.code_rounded,
          title: 'Create a project first',
          message: 'Upload .py, .java, .sql, or .zip source bundles inside a project workspace.',
          action: ElevatedButton(
            onPressed: () => widget.onNavigate(1),
            child: const Text('Go to My Projects'),
          ),
        ),
      );
    }

    final files = _analysis?.files ?? [];
    final queries = _analysis?.queries ?? [];
    final filterNorm = _filterCtrl.text.trim().toLowerCase();
    final filteredQueries = filterNorm.isEmpty
        ? queries
        : queries.where((q) {
            return q.queryText.toLowerCase().contains(filterNorm) ||
                (q.functionName ?? '').toLowerCase().contains(filterNorm) ||
                q.referencedTables.any((t) => t.toLowerCase().contains(filterNorm)) ||
                q.referencedColumns.any((c) => c.toLowerCase().contains(filterNorm));
          }).toList();

    final colChips = queries.expand((q) => q.referencedColumns).toSet().take(8).toList();
    final dynamicCount = queries.where((q) => q.isDynamic).length;

    final sqlLines = <int>{};
    final dynLines = <int>{};
    for (final q in _fileContent?.queries ?? []) {
      final matches = filterNorm.isEmpty ||
          q.referencedTables.any((t) => t.toLowerCase().contains(filterNorm)) ||
          q.referencedColumns.any((c) => c.toLowerCase().contains(filterNorm));
      if (q.lineNumber != null && matches) {
        sqlLines.add(q.lineNumber!);
        if (q.isDynamic) dynLines.add(q.lineNumber!);
      }
    }

    final codeLines = (_fileContent?.content ?? '').split(RegExp(r'\r?\n'));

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
                Text('Source Code Analyzer', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                const SizedBox(height: 4),
                Text('Static Python AST & Tree-sitter analysis for .py, .java, .sql, and safe .zip archives.', style: Theme.of(context).textTheme.bodySmall),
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
                      _loadSource(v);
                    },
                  ),
                ),
                ElevatedButton.icon(
                  onPressed: _uploading ? null : _pickAndUploadSource,
                  icon: const Icon(Icons.upload_file_outlined, size: 18),
                  label: Text(_uploading ? 'Analyzing...' : 'Upload Source / ZIP'),
                ),
              ],
            ),
          ],
        ),
        const SizedBox(height: 20),

        if (_loadingSource)
          const Padding(
            padding: EdgeInsets.all(40),
            child: Center(child: CircularProgressIndicator()),
          )
        else if (files.isEmpty)
          EmptyStateCard(
            icon: Icons.code_rounded,
            title: 'No source files analyzed yet',
            message: 'Upload Python, Java, SQL, or a ZIP archive to extract functions, SQL queries, and table/column references.',
            action: ElevatedButton.icon(
              onPressed: _uploading ? null : _pickAndUploadSource,
              icon: const Icon(Icons.upload_file_outlined, size: 18),
              label: const Text('Upload Source / ZIP'),
            ),
          )
        else ...[
          // Summary Strip
          Wrap(
            spacing: 14,
            runSpacing: 14,
            children: [
              _statCard('Files', files.length, AppColors.electricBlue),
              _statCard('Functions / Classes', _analysis?.components.length ?? 0, AppColors.purple),
              _statCard('SQL Queries', queries.length, AppColors.cyan),
              _statCard('Needs Manual Review', dynamicCount, AppColors.warning),
            ],
          ),
          const SizedBox(height: 18),

          // Explorer + Line Viewer
          Card(
            child: LayoutBuilder(
              builder: (context, constraints) {
                final wide = constraints.maxWidth >= 820;
                final explorer = Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Padding(
                      padding: const EdgeInsets.all(12),
                      child: Text('FILE EXPLORER', style: Theme.of(context).textTheme.labelSmall?.copyWith(fontWeight: FontWeight.w700, letterSpacing: 1)),
                    ),
                    ...files.map((f) => ListTile(
                          dense: true,
                          selected: f.id == _selectedFileId,
                          selectedTileColor: AppColors.electricBlue.withValues(alpha: 0.14),
                          leading: const Icon(Icons.description_outlined, size: 16),
                          title: Text(f.relativePath, style: GoogleFonts.jetBrainsMono(fontSize: 12)),
                          onTap: () {
                            setState(() => _selectedFileId = f.id);
                            _loadFileContent(_selectedProjectId!, f.id);
                          },
                        )),
                  ],
                );

                final viewer = Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                      decoration: BoxDecoration(
                        border: Border(bottom: BorderSide(color: Theme.of(context).dividerColor)),
                      ),
                      child: Text(
                        _fileContent?.file.relativePath ?? 'Select a file',
                        style: GoogleFonts.jetBrainsMono(fontSize: 12, fontWeight: FontWeight.w600),
                      ),
                    ),
                    if (_loadingFile)
                      const Padding(
                        padding: EdgeInsets.all(32),
                        child: Center(child: CircularProgressIndicator()),
                      )
                    else
                      SizedBox(
                        height: 300,
                        child: ListView.builder(
                          itemCount: codeLines.length,
                          itemBuilder: (_, idx) {
                            final lineNum = idx + 1;
                            final isDyn = dynLines.contains(lineNum);
                            final isSql = sqlLines.contains(lineNum);
                            return Container(
                              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 2),
                              color: isDyn
                                  ? AppColors.warning.withValues(alpha: 0.16)
                                  : isSql
                                      ? AppColors.cyan.withValues(alpha: 0.12)
                                      : null,
                              child: Row(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  SizedBox(
                                    width: 38,
                                    child: Text(
                                      '$lineNum',
                                      textAlign: TextAlign.right,
                                      style: GoogleFonts.jetBrainsMono(fontSize: 11, color: Colors.grey.shade500),
                                    ),
                                  ),
                                  const SizedBox(width: 12),
                                  Expanded(
                                    child: SelectableText(
                                      codeLines[idx].isEmpty ? ' ' : codeLines[idx],
                                      style: GoogleFonts.jetBrainsMono(fontSize: 12),
                                    ),
                                  ),
                                ],
                              ),
                            );
                          },
                        ),
                      ),
                  ],
                );

                if (wide) {
                  return IntrinsicHeight(
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        SizedBox(width: 240, child: explorer),
                        const VerticalDivider(width: 1),
                        Expanded(child: viewer),
                      ],
                    ),
                  );
                }
                return Column(children: [explorer, const Divider(height: 1), viewer]);
              },
            ),
          ),
          const SizedBox(height: 20),

          // Detected Queries & Dependency Highlighting
          Card(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Wrap(
                    alignment: WrapAlignment.spaceBetween,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    spacing: 12,
                    runSpacing: 10,
                    children: [
                      Text('Detected SQL Queries & Dependency Highlighting', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                      SizedBox(
                        width: 280,
                        child: TextField(
                          controller: _filterCtrl,
                          onChanged: (_) => setState(() {}),
                          decoration: const InputDecoration(
                            hintText: 'Filter table, column, or function...',
                            prefixIcon: Icon(Icons.filter_list, size: 18),
                          ),
                        ),
                      ),
                    ],
                  ),
                  if (colChips.isNotEmpty) ...[
                    const SizedBox(height: 12),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: colChips.map((col) {
                        final selected = _filterCtrl.text.trim().toLowerCase() == col.toLowerCase();
                        return FilterChip(
                          label: Text(col, style: GoogleFonts.jetBrainsMono(fontSize: 11)),
                          selected: selected,
                          onSelected: (_) => setState(() => _filterCtrl.text = selected ? '' : col),
                        );
                      }).toList(),
                    ),
                  ],
                  const SizedBox(height: 16),
                  ...filteredQueries.map((q) => Container(
                        width: double.infinity,
                        margin: const EdgeInsets.only(bottom: 12),
                        padding: const EdgeInsets.all(14),
                        decoration: BoxDecoration(
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(
                            color: q.isDynamic
                                ? AppColors.warning.withValues(alpha: 0.5)
                                : Theme.of(context).dividerColor,
                          ),
                          color: q.isDynamic ? AppColors.warning.withValues(alpha: 0.06) : null,
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Wrap(
                              spacing: 8,
                              runSpacing: 6,
                              alignment: WrapAlignment.spaceBetween,
                              crossAxisAlignment: WrapCrossAlignment.center,
                              children: [
                                Wrap(
                                  spacing: 8,
                                  children: [
                                    StatusBadge(label: q.operationType ?? 'SQL', color: AppColors.electricBlue),
                                    Text(
                                      '${q.filePath}:${q.lineNumber ?? '?'}${q.functionName != null ? '  →  ${q.functionName}' : ''}',
                                      style: GoogleFonts.jetBrainsMono(fontSize: 11),
                                    ),
                                  ],
                                ),
                                StatusBadge(
                                  label: q.isDynamic ? 'Needs Manual Review' : 'Confirmed',
                                  color: q.isDynamic ? AppColors.warning : AppColors.success,
                                ),
                              ],
                            ),
                            const SizedBox(height: 8),
                            SelectableText(
                              q.queryText,
                              style: GoogleFonts.jetBrainsMono(fontSize: 12),
                            ),
                            const SizedBox(height: 8),
                            Wrap(
                              spacing: 6,
                              runSpacing: 6,
                              children: [
                                ...q.referencedTables.map((t) => StatusBadge(label: 'table: $t', color: AppColors.purple)),
                                ...q.referencedColumns.map((c) => StatusBadge(label: 'col: $c', color: AppColors.cyan)),
                              ],
                            ),
                          ],
                        ),
                      )),
                ],
              ),
            ),
          ),
        ],
      ],
    );
  }

  Widget _statCard(String label, int value, Color color) {
    return SizedBox(
      width: 195,
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(label, style: const TextStyle(fontSize: 11, color: Colors.grey)),
              const SizedBox(height: 6),
              Text('$value', style: TextStyle(fontSize: 24, fontWeight: FontWeight.w800, color: color)),
            ],
          ),
        ),
      ),
    );
  }
}
