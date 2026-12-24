import 'package:flutter/material.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../models/project_model.dart';
import '../services/project_service.dart';
import '../widgets/empty_state.dart';
import '../widgets/project_form_dialog.dart';
import '../widgets/status_badge.dart';
import 'project_detail_screen.dart';

class ProjectsScreen extends StatefulWidget {
  final void Function(int navIndex, {String? projectId}) onNavigate;
  const ProjectsScreen({super.key, required this.onNavigate});

  @override
  State<ProjectsScreen> createState() => _ProjectsScreenState();
}

class _ProjectsScreenState extends State<ProjectsScreen> {
  final _service = ProjectService();
  final _searchCtrl = TextEditingController();
  List<ProjectModel> _projects = [];
  String _sortBy = 'updated_at';
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final list = await _service.listProjects(search: _searchCtrl.text, sortBy: _sortBy);
      if (mounted) setState(() => _projects = list);
    } catch (e) {
      if (mounted) setState(() => _error = extractApiError(e, 'Failed to load projects.'));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _toast(String msg) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg)));
  }

  Future<void> _openForm([ProjectModel? existing]) async {
    final saved = await showDialog<bool>(
      context: context,
      builder: (_) => ProjectFormDialog(
        initial: existing,
        onSave: ({
          required name,
          description,
          required databaseType,
          required programmingLanguage,
          required applicationType,
        }) async {
          if (existing == null) {
            await _service.createProject(
              name: name,
              description: description,
              databaseType: databaseType,
              programmingLanguage: programmingLanguage,
              applicationType: applicationType,
            );
          } else {
            await _service.updateProject(
              id: existing.id,
              name: name,
              description: description,
              databaseType: databaseType,
              programmingLanguage: programmingLanguage,
              applicationType: applicationType,
            );
          }
        },
      ),
    );
    if (saved == true) {
      _toast(existing == null ? 'Project created.' : 'Project updated.');
      _load();
    }
  }

  Future<void> _duplicate(ProjectModel project) async {
    try {
      await _service.duplicateProject(project.id);
      _toast('Project configuration duplicated.');
      _load();
    } catch (e) {
      _toast(extractApiError(e, 'Failed to duplicate project.'));
    }
  }

  Future<void> _confirmDelete(ProjectModel project) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (_) => AlertDialog(
        title: const Text('Delete Project'),
        content: Text('Permanently delete "${project.name}" and its uploaded files/metadata?'),
        actions: [
          OutlinedButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: AppColors.critical),
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (confirmed == true) {
      try {
        await _service.deleteProject(project.id);
        _toast('Project deleted.');
        _load();
      } catch (e) {
        _toast(extractApiError(e, 'Failed to delete project.'));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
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
                Text('My Projects', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                const SizedBox(height: 4),
                Text('Manage isolated workspaces for schemas and source code.', style: Theme.of(context).textTheme.bodySmall),
              ],
            ),
            ElevatedButton.icon(
              onPressed: () => _openForm(),
              icon: const Icon(Icons.add, size: 16),
              label: const Text('New Project'),
            ),
          ],
        ),
        const SizedBox(height: 18),

        // Search & Sort bar
        Wrap(
          spacing: 12,
          runSpacing: 12,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            SizedBox(
              width: 320,
              child: TextField(
                controller: _searchCtrl,
                decoration: InputDecoration(
                  hintText: 'Search projects...',
                  prefixIcon: const Icon(Icons.search, size: 18),
                  suffixIcon: _searchCtrl.text.isNotEmpty
                      ? IconButton(
                          icon: const Icon(Icons.clear, size: 16),
                          onPressed: () {
                            _searchCtrl.clear();
                            _load();
                          },
                        )
                      : null,
                ),
                onSubmitted: (_) => _load(),
              ),
            ),
            SizedBox(
              width: 190,
              child: DropdownButtonFormField<String>(
                isExpanded: true,
                initialValue: _sortBy,
                decoration: const InputDecoration(labelText: 'Sort by'),
                items: const [
                  DropdownMenuItem(value: 'updated_at', child: Text('Last Updated')),
                  DropdownMenuItem(value: 'created_at', child: Text('Newest')),
                  DropdownMenuItem(value: 'name', child: Text('Name (A–Z)')),
                ],
                onChanged: (v) {
                  setState(() => _sortBy = v ?? 'updated_at');
                  _load();
                },
              ),
            ),
          ],
        ),
        const SizedBox(height: 20),

        if (_loading)
          const Padding(
            padding: EdgeInsets.all(40),
            child: Center(child: CircularProgressIndicator()),
          )
        else if (_error != null)
          EmptyStateCard(
            icon: Icons.error_outline,
            title: 'Error loading projects',
            message: _error!,
            action: OutlinedButton(onPressed: _load, child: const Text('Retry')),
          )
        else if (_projects.isEmpty)
          EmptyStateCard(
            icon: Icons.folder_open_outlined,
            title: _searchCtrl.text.trim().isNotEmpty ? 'No matching projects' : 'No projects yet',
            message: 'Create your first project to upload PostgreSQL schemas and Python/Java source files.',
            action: ElevatedButton.icon(
              onPressed: () => _openForm(),
              icon: const Icon(Icons.add, size: 16),
              label: const Text('Create Project'),
            ),
          )
        else
          LayoutBuilder(
            builder: (context, constraints) {
              final cols = constraints.maxWidth >= 1000 ? 3 : constraints.maxWidth >= 640 ? 2 : 1;
              final itemW = (constraints.maxWidth - (cols - 1) * 16) / cols;
              return Wrap(
                spacing: 16,
                runSpacing: 16,
                children: _projects
                    .map((p) => SizedBox(
                          width: itemW,
                          child: Card(
                            child: Padding(
                              padding: const EdgeInsets.all(18),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Expanded(
                                        child: Column(
                                          crossAxisAlignment: CrossAxisAlignment.start,
                                          children: [
                                            Text(
                                              p.name,
                                              maxLines: 1,
                                              overflow: TextOverflow.ellipsis,
                                              style: Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                                            ),
                                            const SizedBox(height: 2),
                                            Text(
                                              '${p.databaseType.toUpperCase()} • ${p.programmingLanguage.toUpperCase()}',
                                              style: Theme.of(context).textTheme.bodySmall?.copyWith(fontSize: 11),
                                            ),
                                          ],
                                        ),
                                      ),
                                      StatusBadge(
                                        label: p.healthStatus,
                                        color: AppColors.riskColor(p.healthStatus),
                                      ),
                                    ],
                                  ),
                                  const SizedBox(height: 10),
                                  Text(
                                    p.description ?? 'No description provided.',
                                    maxLines: 2,
                                    overflow: TextOverflow.ellipsis,
                                    style: Theme.of(context).textTheme.bodySmall?.copyWith(height: 1.4),
                                  ),
                                  const SizedBox(height: 14),
                                  Row(
                                    mainAxisAlignment: MainAxisAlignment.spaceAround,
                                    children: [
                                      _metric('Tables', p.tableCount),
                                      _metric('Queries', p.queryCount),
                                      _metric('Files', p.fileCount),
                                      _metric('Runs', p.analysisCount),
                                    ],
                                  ),
                                  const Divider(height: 22),
                                  Row(
                                    children: [
                                      Expanded(
                                        child: Text(
                                          'Updated ${formatDate(p.updatedAt)}',
                                          style: Theme.of(context).textTheme.bodySmall?.copyWith(fontSize: 11),
                                        ),
                                      ),
                                      IconButton(
                                        tooltip: 'Schema Explorer',
                                        icon: const Icon(Icons.storage_outlined, size: 18, color: AppColors.cyan),
                                        onPressed: () => widget.onNavigate(2, projectId: p.id),
                                      ),
                                      IconButton(
                                        tooltip: 'Source Analyzer',
                                        icon: const Icon(Icons.code_rounded, size: 18, color: AppColors.purple),
                                        onPressed: () => widget.onNavigate(3, projectId: p.id),
                                      ),
                                      PopupMenuButton<String>(
                                        onSelected: (value) {
                                          if (value == 'open') {
                                            Navigator.of(context).push(
                                              MaterialPageRoute(
                                                builder: (_) => ProjectDetailScreen(
                                                  projectId: p.id,
                                                  onNavigate: widget.onNavigate,
                                                ),
                                              ),
                                            ).then((_) => _load());
                                          } else if (value == 'edit') {
                                            _openForm(p);
                                          } else if (value == 'duplicate') {
                                            _duplicate(p);
                                          } else if (value == 'delete') {
                                            _confirmDelete(p);
                                          }
                                        },
                                        itemBuilder: (_) => const [
                                          PopupMenuItem(value: 'open', child: Text('Open Project')),
                                          PopupMenuItem(value: 'edit', child: Text('Edit')),
                                          PopupMenuItem(value: 'duplicate', child: Text('Duplicate Config')),
                                          PopupMenuItem(value: 'delete', child: Text('Delete')),
                                        ],
                                      ),
                                    ],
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
      ],
    );
  }

  Widget _metric(String label, int value) {
    return Column(
      children: [
        Text('$value', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
        Text(label, style: TextStyle(fontSize: 10, color: Colors.grey.shade500)),
      ],
    );
  }
}
