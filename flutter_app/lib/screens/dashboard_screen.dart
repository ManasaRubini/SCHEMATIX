import 'package:flutter/material.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../models/dashboard_model.dart';
import '../services/project_service.dart';
import '../widgets/empty_state.dart';
import '../widgets/project_form_dialog.dart';
import '../widgets/status_badge.dart';

class DashboardScreen extends StatefulWidget {
  final void Function(int navIndex, {String? projectId}) onNavigate;
  const DashboardScreen({super.key, required this.onNavigate});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  final _service = ProjectService();
  DashboardSummary? _summary;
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
      final data = await _service.getDashboardSummary();
      if (mounted) setState(() => _summary = data);
    } catch (e) {
      if (mounted) setState(() => _error = extractApiError(e, 'Failed to load dashboard.'));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _createProject() async {
    final created = await showDialog<bool>(
      context: context,
      builder: (_) => ProjectFormDialog(
        onSave: ({
          required name,
          description,
          required databaseType,
          required programmingLanguage,
          required applicationType,
        }) async {
          await _service.createProject(
            name: name,
            description: description,
            databaseType: databaseType,
            programmingLanguage: programmingLanguage,
            applicationType: applicationType,
          );
        },
      ),
    );
    if (created == true) {
      _load();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Project created successfully.')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_error != null) {
      return Center(
        child: EmptyStateCard(
          icon: Icons.cloud_off_outlined,
          title: 'Could not load dashboard',
          message: _error!,
          action: OutlinedButton.icon(
            onPressed: _load,
            icon: const Icon(Icons.refresh),
            label: const Text('Retry'),
          ),
        ),
      );
    }

    final summary = _summary!;
    final dist = summary.riskDistribution;
    final totalRisk = dist.values.fold<int>(0, (a, b) => a + b);

    final kpis = [
      ('Total Projects', summary.totalProjects, Icons.folder_outlined, AppColors.electricBlue),
      ('Total Analyses', summary.totalSchemaAnalyses, Icons.analytics_outlined, AppColors.cyan),
      ('High Risks', summary.highRiskChanges, Icons.warning_amber_rounded, AppColors.highRisk),
      ('Critical Risks', summary.criticalRiskChanges, Icons.error_outline, AppColors.critical),
      ('Affected Components', summary.totalAffectedComponents, Icons.layers_outlined, AppColors.purple),
    ];

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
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
                  Text('Dashboard', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                  const SizedBox(height: 4),
                  Text('Live overview from PostgreSQL records.', style: Theme.of(context).textTheme.bodySmall),
                ],
              ),
              Wrap(
                spacing: 10,
                runSpacing: 8,
                children: [
                  OutlinedButton.icon(
                    onPressed: _load,
                    icon: const Icon(Icons.refresh, size: 16),
                    label: const Text('Refresh'),
                  ),
                  ElevatedButton.icon(
                    onPressed: _createProject,
                    icon: const Icon(Icons.add, size: 16),
                    label: const Text('New Project'),
                  ),
                ],
              ),
            ],
          ),
          const SizedBox(height: 22),

          // KPI Grid
          LayoutBuilder(
            builder: (context, constraints) {
              final cols = constraints.maxWidth >= 1050 ? 5 : constraints.maxWidth >= 650 ? 3 : 2;
              final itemW = (constraints.maxWidth - (cols - 1) * 14) / cols;
              return Wrap(
                spacing: 14,
                runSpacing: 14,
                children: kpis
                    .map((k) => SizedBox(
                          width: itemW,
                          child: Card(
                            child: Padding(
                              padding: const EdgeInsets.all(18),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                    children: [
                                      Expanded(
                                        child: Text(
                                          k.$1.toUpperCase(),
                                          style: Theme.of(context).textTheme.labelSmall?.copyWith(
                                                letterSpacing: 0.6,
                                                fontWeight: FontWeight.w600,
                                                color: Colors.grey.shade500,
                                              ),
                                        ),
                                      ),
                                      Container(
                                        padding: const EdgeInsets.all(7),
                                        decoration: BoxDecoration(
                                          color: k.$4.withValues(alpha: 0.14),
                                          borderRadius: BorderRadius.circular(8),
                                        ),
                                        child: Icon(k.$3, size: 16, color: k.$4),
                                      ),
                                    ],
                                  ),
                                  const SizedBox(height: 12),
                                  Text(
                                    '${k.$2}',
                                    style: Theme.of(context).textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w800),
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ))
                    .toList(),
              );
            },
          ),
          const SizedBox(height: 22),

          // Quick Actions
          Wrap(
            spacing: 10,
            runSpacing: 10,
            children: [
              ActionChip(
                avatar: const Icon(Icons.add_circle_outline, size: 16, color: AppColors.electricBlue),
                label: const Text('Create Project'),
                onPressed: _createProject,
              ),
              ActionChip(
                avatar: const Icon(Icons.storage_outlined, size: 16, color: AppColors.cyan),
                label: const Text('Upload Schema'),
                onPressed: () => widget.onNavigate(2),
              ),
              ActionChip(
                avatar: const Icon(Icons.code_rounded, size: 16, color: AppColors.purple),
                label: const Text('Analyze Source Code'),
                onPressed: () => widget.onNavigate(3),
              ),
              ActionChip(
                avatar: const Icon(Icons.folder_outlined, size: 16, color: AppColors.success),
                label: const Text('Manage Projects'),
                onPressed: () => widget.onNavigate(1),
              ),
            ],
          ),
          const SizedBox(height: 22),

          // Risk Distribution + Recent Projects
          LayoutBuilder(
            builder: (context, constraints) {
              final wide = constraints.maxWidth >= 860;
              final riskCard = Card(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text('Risk Distribution', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                          Text('$totalRisk total', style: Theme.of(context).textTheme.bodySmall),
                        ],
                      ),
                      const SizedBox(height: 18),
                      ...['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].map((level) {
                        final count = dist[level] ?? 0;
                        final pct = totalRisk > 0 ? count / totalRisk : 0.0;
                        final color = AppColors.riskColor(level);
                        return Padding(
                          padding: const EdgeInsets.only(bottom: 14),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [
                                  Text(level, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                                  Text('$count (${(pct * 100).round()}%)', style: Theme.of(context).textTheme.bodySmall),
                                ],
                              ),
                              const SizedBox(height: 6),
                              ClipRRect(
                                borderRadius: BorderRadius.circular(999),
                                child: LinearProgressIndicator(
                                  value: pct,
                                  minHeight: 8,
                                  backgroundColor: color.withValues(alpha: 0.14),
                                  valueColor: AlwaysStoppedAnimation(color),
                                ),
                              ),
                            ],
                          ),
                        );
                      }),
                      if (totalRisk == 0)
                        Text(
                          'No migration analyses yet. Phase 4 will populate live risk classifications here.',
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                    ],
                  ),
                ),
              );

              final recentCard = Card(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceBetween,
                        children: [
                          Text('Recent Projects', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                          TextButton(
                            onPressed: () => widget.onNavigate(1),
                            child: const Text('View all →'),
                          ),
                        ],
                      ),
                      const SizedBox(height: 8),
                      if (summary.recentProjects.isEmpty)
                        Padding(
                          padding: const EdgeInsets.symmetric(vertical: 28),
                          child: Center(
                            child: Column(
                              children: [
                                Text('No projects created yet.', style: Theme.of(context).textTheme.bodyMedium),
                                const SizedBox(height: 12),
                                ElevatedButton.icon(
                                  onPressed: _createProject,
                                  icon: const Icon(Icons.add, size: 16),
                                  label: const Text('Create First Project'),
                                ),
                              ],
                            ),
                          ),
                        )
                      else
                        ...summary.recentProjects.map((p) => ListTile(
                              contentPadding: EdgeInsets.zero,
                              leading: CircleAvatar(
                                backgroundColor: AppColors.electricBlue.withValues(alpha: 0.14),
                                child: const Icon(Icons.storage_outlined, color: AppColors.electricBlue, size: 18),
                              ),
                              title: Text(p.name, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14)),
                              subtitle: Text(
                                '${p.databaseType.toUpperCase()} • ${p.fileCount} files • ${formatDate(p.updatedAt)}',
                                style: Theme.of(context).textTheme.bodySmall,
                              ),
                              trailing: StatusBadge(label: p.status, color: AppColors.cyan),
                              onTap: () => widget.onNavigate(2, projectId: p.id),
                            )),
                    ],
                  ),
                ),
              );

              if (wide) {
                return Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(flex: 5, child: riskCard),
                    const SizedBox(width: 18),
                    Expanded(flex: 7, child: recentCard),
                  ],
                );
              }
              return Column(
                children: [riskCard, const SizedBox(height: 18), recentCard],
              );
            },
          ),
        ],
      ),
    );
  }
}
