import 'package:flutter/material.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../models/project_model.dart';
import '../services/ops_service.dart';
import '../services/project_service.dart';
import '../widgets/empty_state.dart';
import '../widgets/status_badge.dart';

class RegressionTestsScreen extends StatefulWidget {
  final String? initialProjectId;
  final void Function(int navIndex, {String? projectId}) onNavigate;

  const RegressionTestsScreen({
    super.key,
    this.initialProjectId,
    required this.onNavigate,
  });

  @override
  State<RegressionTestsScreen> createState() => _RegressionTestsScreenState();
}

class _RegressionTestsScreenState extends State<RegressionTestsScreen> {
  final _projectService = ProjectService();
  final _opsService = OpsService();

  List<ProjectModel> _projects = [];
  String? _selectedProjectId;
  List<Map<String, dynamic>> _tests = [];
  List<Map<String, dynamic>> _results = [];
  bool _dockerAvailable = false;
  bool _loadingProjects = true;
  bool _loadingData = false;
  bool _running = false;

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
      if (_selectedProjectId != null) await _loadTests(_selectedProjectId!);
    } catch (e) {
      _toast(extractApiError(e));
    } finally {
      if (mounted) setState(() => _loadingProjects = false);
    }
  }

  Future<void> _loadTests(String projectId) async {
    setState(() => _loadingData = true);
    try {
      final rec = await _opsService.listTests(projectId);
      final res = await _opsService.listTestResults(projectId);
      if (!mounted) return;
      setState(() {
        _dockerAvailable = rec['docker_available'] == true;
        _tests = (rec['items'] as List? ?? []).map((e) => Map<String, dynamic>.from(e as Map)).toList();
        _results = (res['results'] as List? ?? []).map((e) => Map<String, dynamic>.from(e as Map)).toList();
      });
    } catch (e) {
      _toast(extractApiError(e));
    } finally {
      if (mounted) setState(() => _loadingData = false);
    }
  }

  Future<void> _generateRecommendations() async {
    if (_selectedProjectId == null) return;
    setState(() => _loadingData = true);
    try {
      await _opsService.recommendTests(_selectedProjectId!);
      await _loadTests(_selectedProjectId!);
      _toast('Regression test recommendations updated.');
    } catch (e) {
      _toast(extractApiError(e));
      if (mounted) setState(() => _loadingData = false);
    }
  }

  Future<void> _executeIsolated() async {
    if (_selectedProjectId == null) return;
    setState(() => _running = true);
    try {
      final res = await _opsService.executeTests(_selectedProjectId!);
      await _loadTests(_selectedProjectId!);
      final mode = res['docker_available'] == true ? 'isolated Docker PostgreSQL' : 'static SQLGlot check (Docker stopped)';
      _toast('Executed ${(res['results'] as List? ?? []).length} checks via $mode.');
    } catch (e) {
      _toast(extractApiError(e));
    } finally {
      if (mounted) setState(() => _running = false);
    }
  }

  Future<void> _setChecklist(String testId, String status) async {
    if (_selectedProjectId == null) return;
    try {
      await _opsService.updateChecklist(_selectedProjectId!, testId, status);
      await _loadTests(_selectedProjectId!);
    } catch (e) {
      _toast(extractApiError(e));
    }
  }

  Color _statusColor(String status) {
    if (status.contains('passed')) return AppColors.success;
    if (status.contains('failed')) return AppColors.critical;
    if (status.contains('progress')) return AppColors.warning;
    if (status == 'skipped') return Colors.grey;
    return AppColors.purple;
  }

  @override
  Widget build(BuildContext context) {
    if (_loadingProjects) return const Center(child: CircularProgressIndicator());
    if (_projects.isEmpty) {
      return Center(
        child: EmptyStateCard(
          icon: Icons.science_outlined,
          title: 'Create a project first',
          message: 'Run a migration analysis to generate targeted regression tests.',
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
                Text('Automated Regression Tests', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                const SizedBox(height: 4),
                Text('Never touches production databases or runs untrusted uploaded code.', style: Theme.of(context).textTheme.bodySmall),
              ],
            ),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                SizedBox(
                  width: 200,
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
                      _loadTests(v);
                    },
                  ),
                ),
                OutlinedButton.icon(
                  onPressed: _generateRecommendations,
                  icon: const Icon(Icons.auto_fix_high_outlined, size: 16),
                  label: const Text('Recommend Tests'),
                ),
                ElevatedButton.icon(
                  onPressed: _running ? null : _executeIsolated,
                  icon: const Icon(Icons.play_arrow_rounded, size: 18),
                  label: Text(_running ? 'Running...' : 'Run Safe Checks'),
                ),
              ],
            ),
          ],
        ),
        const SizedBox(height: 14),
        Align(
          alignment: Alignment.centerLeft,
          child: StatusBadge(
            label: _dockerAvailable ? 'Docker PostgreSQL Isolation Ready' : 'Docker Stopped — Static SQLGlot Checks Only',
            color: _dockerAvailable ? AppColors.success : AppColors.warning,
            icon: _dockerAvailable ? Icons.check_circle_outline : Icons.info_outline,
          ),
        ),
        const SizedBox(height: 18),

        if (_loadingData)
          const Padding(padding: EdgeInsets.all(40), child: Center(child: CircularProgressIndicator()))
        else if (_tests.isEmpty)
          EmptyStateCard(
            icon: Icons.science_outlined,
            title: 'No regression tests recommended yet',
            message: 'Click "Recommend Tests" to generate categorized verification scenarios from your latest migration analysis.',
            action: ElevatedButton(onPressed: _generateRecommendations, child: const Text('Recommend Tests')),
          )
        else ...[
          Text('Verification Checklist (${_tests.length})', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: 10),
          ..._tests.map((t) {
            final status = t['source_status']?.toString() ?? 'generated';
            return Card(
              margin: const EdgeInsets.only(bottom: 10),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Wrap(
                      alignment: WrapAlignment.spaceBetween,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      spacing: 10,
                      runSpacing: 8,
                      children: [
                        Wrap(
                          spacing: 8,
                          runSpacing: 6,
                          crossAxisAlignment: WrapCrossAlignment.center,
                          children: [
                            StatusBadge(label: t['priority']?.toString() ?? 'MEDIUM', color: AppColors.riskColor(t['priority']?.toString() ?? 'MEDIUM')),
                            Text(t['test_name']?.toString() ?? '', style: const TextStyle(fontWeight: FontWeight.w700)),
                          ],
                        ),
                        SizedBox(
                          width: 235,
                          child: DropdownButtonFormField<String>(
                            isExpanded: true,
                            initialValue: ['generated', 'manual_not_started', 'manual_in_progress', 'manual_passed', 'manual_failed'].contains(status) ? status : 'generated',
                            decoration: const InputDecoration(isDense: true, labelText: 'Checklist Status'),
                            items: const [
                              DropdownMenuItem(value: 'generated', child: Text('Generated')),
                              DropdownMenuItem(value: 'manual_not_started', child: Text('Not Started (Manual)')),
                              DropdownMenuItem(value: 'manual_in_progress', child: Text('In Progress (Manual)')),
                              DropdownMenuItem(value: 'manual_passed', child: Text('Passed (Manual)')),
                              DropdownMenuItem(value: 'manual_failed', child: Text('Failed (Manual)')),
                            ],
                            onChanged: (v) {
                              if (v != null) _setChecklist(t['id'].toString(), v);
                            },
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Text(t['purpose']?.toString() ?? '', style: Theme.of(context).textTheme.bodySmall),
                  ],
                ),
              ),
            );
          }),

          if (_results.isNotEmpty) ...[
            const SizedBox(height: 20),
            Text('Recent Automated Check Results (${_results.length})', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
            const SizedBox(height: 10),
            ..._results.take(15).map((r) {
              final st = r['status']?.toString() ?? 'skipped';
              final env = (r['environment_info'] as Map?)?['mode']?.toString() ?? '';
              return Card(
                margin: const EdgeInsets.only(bottom: 8),
                child: ListTile(
                  leading: StatusBadge(label: st.toUpperCase(), color: _statusColor(st)),
                  title: Text(r['actual_output']?.toString() ?? '', style: const TextStyle(fontSize: 13)),
                  subtitle: Text('$env • ${r['duration_ms'] ?? 0} ms', style: Theme.of(context).textTheme.bodySmall),
                ),
              );
            }),
          ],
        ],
      ],
    );
  }
}
