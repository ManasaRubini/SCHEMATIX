import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../models/migration_model.dart';
import '../models/project_model.dart';
import '../services/migration_service.dart';
import '../services/project_service.dart';
import '../widgets/empty_state.dart';
import '../widgets/status_badge.dart';

class RiskAssessmentScreen extends StatefulWidget {
  final String? initialProjectId;
  final void Function(int navIndex, {String? projectId}) onNavigate;

  const RiskAssessmentScreen({
    super.key,
    this.initialProjectId,
    required this.onNavigate,
  });

  @override
  State<RiskAssessmentScreen> createState() => _RiskAssessmentScreenState();
}

class _RiskAssessmentScreenState extends State<RiskAssessmentScreen> {
  final _projectService = ProjectService();
  final _migrationService = MigrationService();
  final _searchCtrl = TextEditingController();

  List<ProjectModel> _projects = [];
  String? _selectedProjectId;
  ProjectRiskCenterModel? _riskData;
  String? _severityFilter;
  bool _loadingProjects = true;
  bool _loadingRisks = false;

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
      if (_selectedProjectId != null) {
        await _loadRisks();
      }
    } catch (e) {
      _toast(extractApiError(e));
    } finally {
      if (mounted) setState(() => _loadingProjects = false);
    }
  }

  Future<void> _loadRisks() async {
    if (_selectedProjectId == null) return;
    setState(() => _loadingRisks = true);
    try {
      final data = await _migrationService.getRisks(
        _selectedProjectId!,
        severity: _severityFilter,
        search: _searchCtrl.text,
      );
      if (mounted) setState(() => _riskData = data);
    } catch (e) {
      _toast(extractApiError(e));
    } finally {
      if (mounted) setState(() => _loadingRisks = false);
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
          icon: Icons.shield_outlined,
          title: 'Create a project first',
          message: 'Run migration impact analyses to inspect rule-based risks here.',
          action: ElevatedButton(onPressed: () => widget.onNavigate(1), child: const Text('Go to My Projects')),
        ),
      );
    }

    final counts = _riskData?.countsBySeverity ?? const {'LOW': 0, 'MEDIUM': 0, 'HIGH': 0, 'CRITICAL': 0};
    final findings = _riskData?.findings ?? [];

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
                Text('Risk Assessment Center', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                const SizedBox(height: 4),
                Text('Explainable rule-based risk findings — not black-box ML scores.', style: Theme.of(context).textTheme.bodySmall),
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
                  _loadRisks();
                },
              ),
            ),
          ],
        ),
        const SizedBox(height: 18),

        Wrap(
          spacing: 14,
          runSpacing: 14,
          children: ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map((lvl) {
            final c = AppColors.riskColor(lvl);
            return SizedBox(
              width: 190,
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(lvl, style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: c)),
                      const SizedBox(height: 6),
                      Text('${counts[lvl] ?? 0}', style: Theme.of(context).textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w800)),
                    ],
                  ),
                ),
              ),
            );
          }).toList(),
        ),
        const SizedBox(height: 18),

        Wrap(
          spacing: 8,
          runSpacing: 8,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            SizedBox(
              width: 260,
              child: TextField(
                controller: _searchCtrl,
                decoration: const InputDecoration(hintText: 'Search findings...', prefixIcon: Icon(Icons.search, size: 17)),
                onSubmitted: (_) => _loadRisks(),
              ),
            ),
            FilterChip(
              label: const Text('ALL'),
              selected: _severityFilter == null,
              onSelected: (_) {
                setState(() => _severityFilter = null);
                _loadRisks();
              },
            ),
            ...['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map((lvl) => FilterChip(
                  label: Text(lvl),
                  selected: _severityFilter == lvl,
                  onSelected: (_) {
                    setState(() => _severityFilter = _severityFilter == lvl ? null : lvl);
                    _loadRisks();
                  },
                )),
          ],
        ),
        const SizedBox(height: 18),

        if (_loadingRisks)
          const Padding(padding: EdgeInsets.all(40), child: Center(child: CircularProgressIndicator()))
        else if (findings.isEmpty)
          EmptyStateCard(
            icon: Icons.verified_user_outlined,
            title: 'No risk findings yet',
            message: 'Run a proposal in Migration Impact Analyzer to generate explainable risk findings.',
            action: ElevatedButton(
              onPressed: () => widget.onNavigate(5, projectId: _selectedProjectId),
              child: const Text('Open Migration Analyzer'),
            ),
          )
        else
          ...findings.map((f) {
            final c = AppColors.riskColor(f.riskLevel);
            return Card(
              margin: const EdgeInsets.only(bottom: 12),
              child: ExpansionTile(
                tilePadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
                childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                leading: StatusBadge(label: f.riskLevel, color: c),
                title: Text(
                  f.proposedChange,
                  style: const TextStyle(fontSize: 13.5, fontWeight: FontWeight.w700),
                ),
                subtitle: Text(
                  '${f.sourceFile ?? 'schema'}${f.lineNumber != null ? ':${f.lineNumber}' : ''} • ${f.affectedObject}',
                  style: GoogleFonts.jetBrainsMono(fontSize: 11),
                ),
                children: [
                  Align(
                    alignment: Alignment.centerLeft,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text('Why flagged: ${f.explanation}', style: const TextStyle(fontSize: 13)),
                        const SizedBox(height: 6),
                        Text('Confidence: ${f.confidenceLevel.toUpperCase()}', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                        if (f.affectedQuery != null) ...[
                          const SizedBox(height: 8),
                          SelectableText(f.affectedQuery!, style: GoogleFonts.jetBrainsMono(fontSize: 11, color: Colors.grey)),
                        ],
                        if (f.recommendedAction != null) ...[
                          const SizedBox(height: 8),
                          Text('Recommended Action: ${f.recommendedAction!}', style: const TextStyle(fontSize: 12.5, color: AppColors.cyan)),
                        ],
                      ],
                    ),
                  ),
                ],
              ),
            );
          }),
      ],
    );
  }
}
