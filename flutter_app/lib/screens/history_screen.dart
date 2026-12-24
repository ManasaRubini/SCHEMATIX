import 'package:flutter/material.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../models/project_model.dart';
import '../services/ops_service.dart';
import '../services/project_service.dart';
import '../widgets/empty_state.dart';
import '../widgets/status_badge.dart';

class HistoryScreen extends StatefulWidget {
  final String? initialProjectId;
  final void Function(int navIndex, {String? projectId}) onNavigate;

  const HistoryScreen({super.key, this.initialProjectId, required this.onNavigate});

  @override
  State<HistoryScreen> createState() => _HistoryScreenState();
}

class _HistoryScreenState extends State<HistoryScreen> {
  final _projectService = ProjectService();
  final _opsService = OpsService();
  final _searchCtrl = TextEditingController();

  List<ProjectModel> _projects = [];
  String? _selectedProjectId;
  List<Map<String, dynamic>> _items = [];
  final Set<String> _compareIds = {};
  bool _loadingProjects = true;
  bool _loadingHistory = false;

  @override
  void initState() {
    super.initState();
    _selectedProjectId = widget.initialProjectId;
    _loadProjects();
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
      if (_selectedProjectId != null) await _loadHistory(_selectedProjectId!);
    } catch (e) {
      _toast(extractApiError(e));
    } finally {
      if (mounted) setState(() => _loadingProjects = false);
    }
  }

  Future<void> _loadHistory(String projectId) async {
    setState(() {
      _loadingHistory = true;
      _compareIds.clear();
    });
    try {
      final list = await _opsService.listHistory(projectId);
      if (mounted) setState(() => _items = list);
    } catch (e) {
      _toast(extractApiError(e));
    } finally {
      if (mounted) setState(() => _loadingHistory = false);
    }
  }

  Future<void> _deleteRun(String analysisId) async {
    if (_selectedProjectId == null) return;
    try {
      await _opsService.deleteAnalysis(_selectedProjectId!, analysisId);
      _toast('Analysis record deleted.');
      await _loadHistory(_selectedProjectId!);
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
          icon: Icons.history,
          title: 'Create a project first',
          message: 'All completed migration analyses are archived per project.',
          action: ElevatedButton(onPressed: () => widget.onNavigate(1), child: const Text('Go to My Projects')),
        ),
      );
    }

    final q = _searchCtrl.text.trim().toLowerCase();
    final filtered = q.isEmpty
        ? _items
        : _items
            .where((i) =>
                (i['change_summary'] ?? '').toString().toLowerCase().contains(q) ||
                (i['overall_risk_level'] ?? '').toString().toLowerCase().contains(q))
            .toList();

    final compared = _items.where((i) => _compareIds.contains(i['id'].toString())).toList();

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
                Text('Analysis History', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                const SizedBox(height: 4),
                Text('Search, compare up to 2 previous migration runs, or delete records.', style: Theme.of(context).textTheme.bodySmall),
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
                  _loadHistory(v);
                },
              ),
            ),
          ],
        ),
        const SizedBox(height: 16),
        SizedBox(
          width: 320,
          child: TextField(
            controller: _searchCtrl,
            onChanged: (_) => setState(() {}),
            decoration: const InputDecoration(hintText: 'Search analysis history...', prefixIcon: Icon(Icons.search, size: 17)),
          ),
        ),
        const SizedBox(height: 16),

        if (compared.length == 2) ...[
          Card(
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.circular(14),
              side: const BorderSide(color: AppColors.cyan),
            ),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('SIDE-BY-SIDE COMPARISON', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: AppColors.cyan, letterSpacing: 1)),
                  const SizedBox(height: 10),
                  Row(
                    children: compared
                        .map((c) => Expanded(
                              child: Padding(
                                padding: const EdgeInsets.only(right: 12),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    StatusBadge(label: c['overall_risk_level'].toString(), color: AppColors.riskColor(c['overall_risk_level'].toString())),
                                    const SizedBox(height: 6),
                                    Text(c['change_summary']?.toString() ?? '', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                                    Text('Affected: ${c['affected_components_count']}', style: Theme.of(context).textTheme.bodySmall),
                                  ],
                                ),
                              ),
                            ))
                        .toList(),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 16),
        ],

        if (_loadingHistory)
          const Padding(padding: EdgeInsets.all(40), child: Center(child: CircularProgressIndicator()))
        else if (filtered.isEmpty)
          EmptyStateCard(
            icon: Icons.history,
            title: 'No migration analyses yet',
            message: 'Run a migration proposal in Migration Analyzer to start building history.',
            action: ElevatedButton(
              onPressed: () => widget.onNavigate(5, projectId: _selectedProjectId),
              child: const Text('Open Migration Analyzer'),
            ),
          )
        else
          ...filtered.map((item) {
            final id = item['id'].toString();
            final risk = item['overall_risk_level']?.toString() ?? 'LOW';
            final checked = _compareIds.contains(id);
            return Card(
              margin: const EdgeInsets.only(bottom: 10),
              child: ListTile(
                leading: Checkbox(
                  value: checked,
                  onChanged: (v) {
                    setState(() {
                      if (v == true && _compareIds.length < 2) {
                        _compareIds.add(id);
                      } else if (v == false) {
                        _compareIds.remove(id);
                      }
                    });
                  },
                ),
                title: Wrap(
                  spacing: 8,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    StatusBadge(label: risk, color: AppColors.riskColor(risk)),
                    Text(item['change_summary']?.toString() ?? '', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5)),
                  ],
                ),
                subtitle: Text(
                  'Affected: ${item['affected_components_count'] ?? 0} • ${item['created_at'] ?? ''}',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                trailing: IconButton(
                  tooltip: 'Delete analysis record',
                  icon: const Icon(Icons.delete_outline, color: AppColors.critical, size: 19),
                  onPressed: () => _deleteRun(id),
                ),
              ),
            );
          }),
      ],
    );
  }
}
