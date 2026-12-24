import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../models/project_model.dart';
import '../services/ops_service.dart';
import '../services/project_service.dart';
import '../utils/file_download.dart';
import '../widgets/empty_state.dart';
import '../widgets/status_badge.dart';

class ReportsScreen extends StatefulWidget {
  final String? initialProjectId;
  final void Function(int navIndex, {String? projectId}) onNavigate;

  const ReportsScreen({super.key, this.initialProjectId, required this.onNavigate});

  @override
  State<ReportsScreen> createState() => _ReportsScreenState();
}

class _ReportsScreenState extends State<ReportsScreen> {
  final _projectService = ProjectService();
  final _opsService = OpsService();

  List<ProjectModel> _projects = [];
  String? _selectedProjectId;
  List<Map<String, dynamic>> _reports = [];
  bool _loadingProjects = true;
  bool _loadingReports = false;
  bool _generating = false;

  @override
  void initState() {
    super.initState();
    _selectedProjectId = widget.initialProjectId;
    _loadProjects();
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
      if (_selectedProjectId != null) await _loadReports(_selectedProjectId!);
    } catch (e) {
      _toast(extractApiError(e));
    } finally {
      if (mounted) setState(() => _loadingProjects = false);
    }
  }

  Future<void> _loadReports(String projectId) async {
    setState(() => _loadingReports = true);
    try {
      final items = await _opsService.listReports(projectId);
      if (mounted) setState(() => _reports = items);
    } catch (e) {
      _toast(extractApiError(e));
    } finally {
      if (mounted) setState(() => _loadingReports = false);
    }
  }

  Future<void> _generate() async {
    if (_selectedProjectId == null) return;
    setState(() => _generating = true);
    try {
      await _opsService.generateReport(_selectedProjectId!);
      await _loadReports(_selectedProjectId!);
      _toast('PDF & JSON impact report generated.');
    } catch (e) {
      _toast(extractApiError(e));
    } finally {
      if (mounted) setState(() => _generating = false);
    }
  }

  Future<void> _previewJson(String reportId) async {
    if (_selectedProjectId == null) return;
    try {
      final pretty = await _opsService.fetchReportJsonPretty(_selectedProjectId!, reportId);
      if (!mounted) return;
      showDialog(
        context: context,
        builder: (_) => AlertDialog(
          title: const Text('Report JSON Export'),
          content: SizedBox(
            width: 680,
            height: 440,
            child: SingleChildScrollView(
              child: SelectableText(pretty, style: GoogleFonts.jetBrainsMono(fontSize: 11)),
            ),
          ),
          actions: [
            OutlinedButton.icon(
              onPressed: () {
                Clipboard.setData(ClipboardData(text: pretty));
                _toast('JSON copied to clipboard.');
              },
              icon: const Icon(Icons.copy, size: 16),
              label: const Text('Copy JSON'),
            ),
            OutlinedButton.icon(
              onPressed: () {
                final ok = triggerBrowserDownload(
                  filename: 'schematix_report_${reportId.substring(0, 8)}.json',
                  bytes: Uint8List.fromList(utf8.encode(pretty)),
                  mimeType: 'application/json',
                );
                _toast(ok ? 'JSON report downloaded.' : 'JSON download triggered (copy available above on desktop).');
              },
              icon: const Icon(Icons.download, size: 16),
              label: const Text('Download'),
            ),
            ElevatedButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Close')),
          ],
        ),
      );
    } catch (e) {
      _toast(extractApiError(e));
    }
  }

  Future<void> _verifyPdf(String reportId) async {
    if (_selectedProjectId == null) return;
    try {
      final bytes = await _opsService.fetchReportPdfBytes(_selectedProjectId!, reportId);
      final kb = (bytes.length / 1024).toStringAsFixed(1);
      final downloaded = triggerBrowserDownload(
        filename: 'schematix_report_${reportId.substring(0, 8)}.pdf',
        bytes: Uint8List.fromList(bytes),
        mimeType: 'application/pdf',
      );
      _toast(
        downloaded
            ? 'Downloaded schematix_report_${reportId.substring(0, 8)}.pdf ($kb KB).'
            : 'PDF ready ($kb KB) — generated with ReportLab at /api/projects/$_selectedProjectId/reports/$reportId/pdf',
      );
    } catch (e) {
      _toast(extractApiError(e));
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_loadingProjects) return const Center(child: CircularProgressIndicator());
    if (_projects.isEmpty) {
      return Center(
        child: EmptyStateCard(
          icon: Icons.description_outlined,
          title: 'Create a project first',
          message: 'Generate ReportLab PDF and JSON migration impact reports for your projects.',
          action: ElevatedButton(onPressed: () => widget.onNavigate(1), child: const Text('Go to My Projects')),
        ),
      );
    }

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
                Text('Impact Reports', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                const SizedBox(height: 4),
                Text('Export structured PDF (ReportLab) and JSON reports separating confirmed facts from suggestions.', style: Theme.of(context).textTheme.bodySmall),
              ],
            ),
            Wrap(
              spacing: 10,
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
                      _loadReports(v);
                    },
                  ),
                ),
                ElevatedButton.icon(
                  onPressed: _generating ? null : _generate,
                  icon: const Icon(Icons.picture_as_pdf_outlined, size: 17),
                  label: Text(_generating ? 'Generating...' : 'Generate Report'),
                ),
              ],
            ),
          ],
        ),
        const SizedBox(height: 20),

        if (_loadingReports)
          const Padding(padding: EdgeInsets.all(40), child: Center(child: CircularProgressIndicator()))
        else if (_reports.isEmpty)
          EmptyStateCard(
            icon: Icons.description_outlined,
            title: 'No reports generated yet',
            message: 'Click "Generate Report" to create a downloadable PDF and JSON migration impact report.',
            action: ElevatedButton(onPressed: _generate, child: const Text('Generate First Report')),
          )
        else
          ..._reports.map((r) {
            final risk = (r['summary'] as Map?)?['overall_risk_level']?.toString() ?? 'LOW';
            return Card(
              margin: const EdgeInsets.only(bottom: 12),
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Wrap(
                  alignment: WrapAlignment.spaceBetween,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  spacing: 12,
                  runSpacing: 10,
                  children: [
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            StatusBadge(label: risk, color: AppColors.riskColor(risk)),
                            const SizedBox(width: 8),
                            Text(r['title']?.toString() ?? 'Impact Report', style: const TextStyle(fontWeight: FontWeight.w700)),
                          ],
                        ),
                        const SizedBox(height: 4),
                        Text(
                          'Format: ${(r['report_format'] ?? 'pdf+json').toString().toUpperCase()} • ${r['created_at'] ?? ''}',
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                      ],
                    ),
                    Wrap(
                      spacing: 8,
                      children: [
                        OutlinedButton.icon(
                          onPressed: () => _previewJson(r['id'].toString()),
                          icon: const Icon(Icons.data_object, size: 16),
                          label: const Text('View JSON'),
                        ),
                        if (r['has_pdf'] == true)
                          ElevatedButton.icon(
                            onPressed: () => _verifyPdf(r['id'].toString()),
                            icon: const Icon(Icons.picture_as_pdf_outlined, size: 16),
                            label: const Text('PDF Report'),
                          ),
                      ],
                    ),
                  ],
                ),
              ),
            );
          }),
      ],
    );
  }
}
