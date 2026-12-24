import 'dart:math' as math;
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../models/dependency_model.dart';
import '../models/project_model.dart';
import '../services/dependency_service.dart';
import '../services/project_service.dart';
import '../widgets/empty_state.dart';
import '../widgets/status_badge.dart';

const double _nodeWidth = 200;
const double _nodeHeight = 58;

Color _nodeColor(String nodeType) {
  switch (nodeType) {
    case 'file':
      return const Color(0xFF64748B);
    case 'function':
      return AppColors.purple;
    case 'query':
      return AppColors.cyan;
    case 'table':
      return AppColors.electricBlue;
    case 'column':
      return AppColors.success;
    default:
      return AppColors.electricBlue;
  }
}

IconData _nodeIcon(String nodeType) {
  switch (nodeType) {
    case 'file':
      return Icons.description_outlined;
    case 'function':
      return Icons.functions_rounded;
    case 'query':
      return Icons.code_rounded;
    case 'table':
      return Icons.table_chart_outlined;
    case 'column':
      return Icons.view_column_outlined;
    default:
      return Icons.circle_outlined;
  }
}

class DependencyGraphScreen extends StatefulWidget {
  final String? initialProjectId;
  final void Function(int navIndex, {String? projectId}) onNavigate;

  const DependencyGraphScreen({
    super.key,
    this.initialProjectId,
    required this.onNavigate,
  });

  @override
  State<DependencyGraphScreen> createState() => _DependencyGraphScreenState();
}

class _DependencyGraphScreenState extends State<DependencyGraphScreen> {
  final _projectService = ProjectService();
  final _depService = DependencyService();
  final _transformCtrl = TransformationController();
  final _searchCtrl = TextEditingController();

  List<ProjectModel> _projects = [];
  String? _selectedProjectId;
  DependencyGraphModel? _graph;
  DependencyTraceModel? _trace;
  String? _selectedNodeId;
  String _algorithm = 'bfs';
  final Set<String> _enabledTypes = {'file', 'function', 'query', 'table', 'column'};
  Map<String, Offset> _positions = {};
  double _canvasWidth = 1400;
  double _canvasHeight = 900;

  bool _loadingProjects = true;
  bool _loadingGraph = false;
  bool _building = false;
  bool _tracing = false;

  @override
  void initState() {
    super.initState();
    _selectedProjectId = widget.initialProjectId;
    _loadProjects();
  }

  @override
  void didUpdateWidget(covariant DependencyGraphScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.initialProjectId != null && widget.initialProjectId != _selectedProjectId) {
      setState(() => _selectedProjectId = widget.initialProjectId);
      _loadGraph(widget.initialProjectId!);
    }
  }

  @override
  void dispose() {
    _transformCtrl.dispose();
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
        await _loadGraph(_selectedProjectId!);
      }
    } catch (e) {
      _toast(extractApiError(e, 'Failed to load projects.'));
    } finally {
      if (mounted) setState(() => _loadingProjects = false);
    }
  }

  Future<void> _loadGraph(String projectId) async {
    setState(() {
      _loadingGraph = true;
      _selectedNodeId = null;
      _trace = null;
    });
    try {
      final g = await _depService.getGraph(projectId);
      if (!mounted) return;
      _applyLayout(g);
      setState(() => _graph = g);
    } catch (e) {
      _toast(extractApiError(e, 'Failed to load dependency graph.'));
    } finally {
      if (mounted) setState(() => _loadingGraph = false);
    }
  }

  Future<void> _rebuildGraph() async {
    if (_selectedProjectId == null) return;
    setState(() => _building = true);
    try {
      final g = await _depService.buildGraph(_selectedProjectId!);
      if (!mounted) return;
      _applyLayout(g);
      setState(() {
        _graph = g;
        _selectedNodeId = null;
        _trace = null;
      });
      _toast('Graph rebuilt: ${g.stats.totalNodes} nodes, ${g.stats.totalEdges} edges persisted.');
    } catch (e) {
      _toast(extractApiError(e, 'Failed to rebuild dependency graph.'));
    } finally {
      if (mounted) setState(() => _building = false);
    }
  }

  void _applyLayout(DependencyGraphModel graph) {
    final layers = <int, List<GraphNodeModel>>{};
    for (final n in graph.nodes) {
      layers.putIfAbsent(n.layer, () => []).add(n);
    }

    const colGap = 270.0;
    const rowGap = 86.0;
    const padX = 48.0;
    const padY = 48.0;

    int maxRows = 1;
    for (final list in layers.values) {
      maxRows = math.max(maxRows, list.length);
    }

    final totalH = math.max(680.0, padY * 2 + maxRows * rowGap);
    final totalW = math.max(1250.0, padX * 2 + 5 * colGap);
    final nextPos = <String, Offset>{};

    for (final entry in layers.entries) {
      final layerIdx = entry.key;
      final nodes = entry.value;
      final colHeight = nodes.length * rowGap;
      final startY = (totalH - colHeight) / 2;
      for (var i = 0; i < nodes.length; i++) {
        nextPos[nodes[i].id] = Offset(padX + layerIdx * colGap, startY + i * rowGap);
      }
    }

    _canvasWidth = totalW;
    _canvasHeight = totalH;
    _positions = nextPos;
    _transformCtrl.value = Matrix4.identity();
  }

  Future<void> _selectAndTrace(String nodeId) async {
    if (_selectedProjectId == null) return;
    setState(() {
      _selectedNodeId = nodeId;
      _tracing = true;
    });
    try {
      final trace = await _depService.traceNode(
        projectId: _selectedProjectId!,
        nodeId: nodeId,
        algorithm: _algorithm,
      );
      if (mounted) setState(() => _trace = trace);
    } catch (e) {
      _toast(extractApiError(e, 'Failed to trace node dependencies.'));
    } finally {
      if (mounted) setState(() => _tracing = false);
    }
  }

  void _zoom(double factor) {
    final next = _transformCtrl.value.clone()..scaleByDouble(factor, factor, 1, 1);
    setState(() => _transformCtrl.value = next);
  }

  void _resetView() {
    setState(() => _transformCtrl.value = Matrix4.identity());
  }

  @override
  Widget build(BuildContext context) {
    if (_loadingProjects) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_projects.isEmpty) {
      return Center(
        child: EmptyStateCard(
          icon: Icons.account_tree_outlined,
          title: 'Create a project first',
          message: 'Upload a schema and source files inside a project to explore its dependency graph.',
          action: ElevatedButton(
            onPressed: () => widget.onNavigate(1),
            child: const Text('Go to My Projects'),
          ),
        ),
      );
    }

    final graph = _graph;
    final nodes = graph?.nodes ?? [];
    final edges = graph?.edges ?? [];
    final searchNorm = _searchCtrl.text.trim().toLowerCase();

    final visibleNodes = nodes.where((n) => _enabledTypes.contains(n.nodeType)).toList();
    final visibleIds = visibleNodes.map((n) => n.id).toSet();
    final visibleEdges = edges
        .where((e) => visibleIds.contains(e.source) && visibleIds.contains(e.target))
        .toList();

    final selectedNode = _selectedNodeId == null
        ? null
        : nodes.where((n) => n.id == _selectedNodeId).firstOrNull;
    final nodeLabelById = {for (final n in nodes) n.id: n.label};

    final hasTrace = _trace != null;
    final impactedNodes = _trace?.impactedNodeIds ?? const <String>{};
    final impactedEdges = _trace?.impactedEdgeIds ?? const <String>{};

    return Column(
      children: [
        // Top Toolbar
        Padding(
          padding: const EdgeInsets.fromLTRB(24, 20, 24, 12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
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
                      Text(
                        'Interactive Dependency Graph',
                        style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        'NetworkX BFS/DFS tracing • Drag nodes, zoom/pan, and select any table or column to inspect impact paths.',
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                    ],
                  ),
                  Wrap(
                    spacing: 10,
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
                            _loadGraph(v);
                          },
                        ),
                      ),
                      SegmentedButton<String>(
                        segments: const [
                          ButtonSegment(value: 'bfs', label: Text('BFS')),
                          ButtonSegment(value: 'dfs', label: Text('DFS')),
                        ],
                        selected: {_algorithm},
                        onSelectionChanged: (set) {
                          setState(() => _algorithm = set.first);
                          if (_selectedNodeId != null) {
                            _selectAndTrace(_selectedNodeId!);
                          }
                        },
                      ),
                      ElevatedButton.icon(
                        onPressed: _building ? null : _rebuildGraph,
                        icon: const Icon(Icons.hub_outlined, size: 17),
                        label: Text(_building ? 'Building...' : 'Build Graph'),
                      ),
                    ],
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  SizedBox(
                    width: 230,
                    child: TextField(
                      controller: _searchCtrl,
                      onChanged: (_) => setState(() {}),
                      decoration: const InputDecoration(
                        hintText: 'Highlight node...',
                        prefixIcon: Icon(Icons.search, size: 16),
                        isDense: true,
                      ),
                    ),
                  ),
                  ...['file', 'function', 'query', 'table', 'column'].map((t) {
                    final active = _enabledTypes.contains(t);
                    return FilterChip(
                      label: Text(t.toUpperCase(), style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700)),
                      selected: active,
                      selectedColor: _nodeColor(t).withValues(alpha: 0.22),
                      onSelected: (v) => setState(() {
                        if (v) {
                          _enabledTypes.add(t);
                        } else if (_enabledTypes.length > 1) {
                          _enabledTypes.remove(t);
                        }
                      }),
                    );
                  }),
                  IconButton(tooltip: 'Zoom in', onPressed: () => _zoom(1.18), icon: const Icon(Icons.zoom_in)),
                  IconButton(tooltip: 'Zoom out', onPressed: () => _zoom(0.84), icon: const Icon(Icons.zoom_out)),
                  IconButton(tooltip: 'Reset view', onPressed: _resetView, icon: const Icon(Icons.center_focus_strong_outlined)),
                ],
              ),
            ],
          ),
        ),

        // Main Area: Canvas + Impact Path Explorer
        Expanded(
          child: _loadingGraph
              ? const Center(child: CircularProgressIndicator())
              : nodes.isEmpty
                  ? Padding(
                      padding: const EdgeInsets.all(24),
                      child: EmptyStateCard(
                        icon: Icons.account_tree_outlined,
                        title: 'No dependency nodes yet',
                        message: 'Upload a PostgreSQL schema in Schema Explorer and Python/Java source code in Source Analyzer, then click Build Graph.',
                        action: Wrap(
                          spacing: 10,
                          children: [
                            ElevatedButton(
                              onPressed: () => widget.onNavigate(2, projectId: _selectedProjectId),
                              child: const Text('Upload Schema'),
                            ),
                            OutlinedButton(
                              onPressed: () => widget.onNavigate(3, projectId: _selectedProjectId),
                              child: const Text('Upload Source'),
                            ),
                          ],
                        ),
                      ),
                    )
                  : Padding(
                      padding: const EdgeInsets.fromLTRB(24, 0, 24, 20),
                      child: LayoutBuilder(
                        builder: (context, constraints) {
                          final wide = constraints.maxWidth >= 900;
                          final canvasCard = Card(
                            clipBehavior: Clip.antiAlias,
                            child: Column(
                              children: [
                                // Legend strip
                                Container(
                                  width: double.infinity,
                                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                                  decoration: BoxDecoration(
                                    border: Border(bottom: BorderSide(color: Theme.of(context).dividerColor)),
                                  ),
                                  child: Wrap(
                                    spacing: 14,
                                    runSpacing: 4,
                                    children: [
                                      Text(
                                        '${graph!.stats.totalNodes} nodes • ${graph.stats.totalEdges} edges',
                                        style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w700),
                                      ),
                                      _legendDot('Confirmed', AppColors.cyan),
                                      _legendDot('Uncertain / Dynamic', AppColors.warning),
                                      _legendDot('Impacted Path', AppColors.critical),
                                    ],
                                  ),
                                ),
                                Expanded(
                                  child: InteractiveViewer(
                                    transformationController: _transformCtrl,
                                    constrained: false,
                                    boundaryMargin: const EdgeInsets.all(200),
                                    minScale: 0.35,
                                    maxScale: 2.2,
                                    child: SizedBox(
                                      width: _canvasWidth,
                                      height: _canvasHeight,
                                      child: Stack(
                                        children: [
                                          // Edges layer
                                          Positioned.fill(
                                            child: CustomPaint(
                                              painter: _GraphEdgePainter(
                                                edges: visibleEdges,
                                                positions: _positions,
                                                hasTrace: hasTrace,
                                                impactedEdgeIds: impactedEdges,
                                              ),
                                            ),
                                          ),
                                          // Layer headers
                                          for (var i = 0; i < 5; i++)
                                            Positioned(
                                              left: 48 + i * 270.0,
                                              top: 12,
                                              child: Text(
                                                ['FILES', 'FUNCTIONS', 'SQL QUERIES', 'TABLES', 'COLUMNS'][i],
                                                style: TextStyle(
                                                  fontSize: 10,
                                                  fontWeight: FontWeight.w700,
                                                  letterSpacing: 1.4,
                                                  color: Colors.grey.shade500,
                                                ),
                                              ),
                                            ),
                                          // Draggable Nodes layer
                                          ...visibleNodes.map((node) {
                                            final pos = _positions[node.id] ?? Offset.zero;
                                            final isSelected = node.id == _selectedNodeId;
                                            final isImpacted = impactedNodes.contains(node.id);
                                            final isSearchMatch = searchNorm.isNotEmpty &&
                                                node.label.toLowerCase().contains(searchNorm);
                                            final dimmed = (hasTrace && !isImpacted) ||
                                                (searchNorm.isNotEmpty && !isSearchMatch);
                                            final baseColor = isSelected
                                                ? AppColors.critical
                                                : isImpacted
                                                    ? AppColors.highRisk
                                                    : node.confidenceLevel == 'uncertain'
                                                        ? AppColors.warning
                                                        : _nodeColor(node.nodeType);

                                            return Positioned(
                                              left: pos.dx,
                                              top: pos.dy,
                                              child: Opacity(
                                                opacity: dimmed ? 0.28 : 1.0,
                                                child: GestureDetector(
                                                  onTap: () => _selectAndTrace(node.id),
                                                  onPanUpdate: (details) {
                                                    setState(() {
                                                      _positions[node.id] = pos + details.delta;
                                                    });
                                                  },
                                                  child: Container(
                                                    width: _nodeWidth,
                                                    height: _nodeHeight,
                                                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                                                    decoration: BoxDecoration(
                                                      color: Theme.of(context).cardTheme.color,
                                                      borderRadius: BorderRadius.circular(10),
                                                      border: Border.all(
                                                        color: isSelected || isSearchMatch
                                                            ? baseColor
                                                            : baseColor.withValues(alpha: 0.6),
                                                        width: isSelected || isSearchMatch ? 2.2 : 1.2,
                                                      ),
                                                      boxShadow: [
                                                        if (isSelected || isImpacted)
                                                          BoxShadow(
                                                            color: baseColor.withValues(alpha: 0.3),
                                                            blurRadius: 10,
                                                          ),
                                                      ],
                                                    ),
                                                    child: Row(
                                                      children: [
                                                        Icon(_nodeIcon(node.nodeType), size: 16, color: baseColor),
                                                        const SizedBox(width: 8),
                                                        Expanded(
                                                          child: Column(
                                                            mainAxisAlignment: MainAxisAlignment.center,
                                                            crossAxisAlignment: CrossAxisAlignment.start,
                                                            children: [
                                                              Text(
                                                                node.label,
                                                                maxLines: 1,
                                                                overflow: TextOverflow.ellipsis,
                                                                style: GoogleFonts.jetBrainsMono(
                                                                  fontSize: 11,
                                                                  fontWeight: FontWeight.w700,
                                                                ),
                                                              ),
                                                              if (node.subtitle != null)
                                                                Text(
                                                                  node.subtitle!,
                                                                  maxLines: 1,
                                                                  overflow: TextOverflow.ellipsis,
                                                                  style: TextStyle(fontSize: 9.5, color: Colors.grey.shade500),
                                                                ),
                                                            ],
                                                          ),
                                                        ),
                                                      ],
                                                    ),
                                                  ),
                                                ),
                                              ),
                                            );
                                          }),
                                        ],
                                      ),
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          );

                          final inspector = Card(
                            child: Padding(
                              padding: const EdgeInsets.all(16),
                              child: ListView(
                                children: [
                                  const Text(
                                    'IMPACT PATH EXPLORER',
                                    style: TextStyle(
                                      color: AppColors.cyan,
                                      fontSize: 10,
                                      fontWeight: FontWeight.w700,
                                      letterSpacing: 1.2,
                                    ),
                                  ),
                                  const SizedBox(height: 8),
                                  if (selectedNode == null) ...[
                                    Text(
                                      'Select any table, column, or query node on the canvas to run live ${_algorithm.toUpperCase()} dependency tracing.',
                                      style: Theme.of(context).textTheme.bodySmall,
                                    ),
                                  ] else ...[
                                    Text(
                                      selectedNode.label,
                                      style: GoogleFonts.jetBrainsMono(fontSize: 14, fontWeight: FontWeight.w700),
                                    ),
                                    const SizedBox(height: 6),
                                    Wrap(
                                      spacing: 6,
                                      children: [
                                        StatusBadge(label: selectedNode.nodeType.toUpperCase(), color: _nodeColor(selectedNode.nodeType)),
                                        StatusBadge(
                                          label: selectedNode.confidenceLevel == 'uncertain' ? 'Needs Manual Review' : selectedNode.confidenceLevel,
                                          color: selectedNode.confidenceLevel == 'uncertain' ? AppColors.warning : AppColors.success,
                                        ),
                                      ],
                                    ),
                                    if (selectedNode.metadata['query_text'] != null) ...[
                                      const SizedBox(height: 10),
                                      Container(
                                        padding: const EdgeInsets.all(8),
                                        decoration: BoxDecoration(
                                          borderRadius: BorderRadius.circular(8),
                                          border: Border.all(color: Theme.of(context).dividerColor),
                                        ),
                                        child: SelectableText(
                                          selectedNode.metadata['query_text'].toString(),
                                          style: GoogleFonts.jetBrainsMono(fontSize: 10.5),
                                        ),
                                      ),
                                    ],
                                    const Divider(height: 22),
                                    if (_tracing)
                                      const Center(child: CircularProgressIndicator())
                                    else if (_trace != null) ...[
                                      Text(
                                        'Algorithm: ${_trace!.algorithm.toUpperCase()}',
                                        style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w700),
                                      ),
                                      const SizedBox(height: 10),
                                      Text('DIRECT DEPENDENTS (${_trace!.directDependents.length})', style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: AppColors.highRisk)),
                                      const SizedBox(height: 6),
                                      if (_trace!.directDependents.isEmpty)
                                        Text('None identified.', style: Theme.of(context).textTheme.bodySmall)
                                      else
                                        ..._trace!.directDependents.map((d) => _dependentTile(d)),
                                      const SizedBox(height: 12),
                                      Text('INDIRECT DEPENDENTS (${_trace!.indirectDependents.length})', style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: AppColors.purple)),
                                      const SizedBox(height: 6),
                                      if (_trace!.indirectDependents.isEmpty)
                                        Text('None identified.', style: Theme.of(context).textTheme.bodySmall)
                                      else
                                        ..._trace!.indirectDependents.map((d) => _dependentTile(d)),
                                      if (_trace!.paths.isNotEmpty) ...[
                                        const SizedBox(height: 12),
                                        const Text('DEPENDENCY PATHS', style: TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: AppColors.cyan)),
                                        const SizedBox(height: 6),
                                        ..._trace!.paths.take(8).map((p) => Container(
                                              margin: const EdgeInsets.only(bottom: 6),
                                              padding: const EdgeInsets.all(8),
                                              decoration: BoxDecoration(
                                                borderRadius: BorderRadius.circular(6),
                                                color: AppColors.cyan.withValues(alpha: 0.08),
                                              ),
                                              child: Text(
                                                p.map((id) => nodeLabelById[id] ?? id).join(' → '),
                                                style: GoogleFonts.jetBrainsMono(fontSize: 10),
                                              ),
                                            )),
                                      ],
                                    ],
                                    const SizedBox(height: 10),
                                    OutlinedButton(
                                      onPressed: () => setState(() {
                                        _selectedNodeId = null;
                                        _trace = null;
                                      }),
                                      child: const Text('Clear Selection'),
                                    ),
                                  ],
                                ],
                              ),
                            ),
                          );

                          if (wide) {
                            return Row(
                              children: [
                                Expanded(flex: 9, child: canvasCard),
                                const SizedBox(width: 16),
                                SizedBox(width: 310, child: inspector),
                              ],
                            );
                          }
                          return Column(
                            children: [
                              Expanded(flex: 3, child: canvasCard),
                              const SizedBox(height: 12),
                              Expanded(flex: 2, child: inspector),
                            ],
                          );
                        },
                      ),
                    ),
        ),
      ],
    );
  }

  Widget _legendDot(String label, Color color) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(width: 8, height: 8, decoration: BoxDecoration(color: color, shape: BoxShape.circle)),
        const SizedBox(width: 5),
        Text(label, style: TextStyle(fontSize: 11, color: Colors.grey.shade500)),
      ],
    );
  }

  Widget _dependentTile(TraceDependentModel d) {
    final c = d.confidenceLevel == 'uncertain' ? AppColors.warning : _nodeColor(d.nodeType);
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: Row(
        children: [
          Icon(_nodeIcon(d.nodeType), size: 13, color: c),
          const SizedBox(width: 6),
          Expanded(
            child: Text(
              d.label,
              overflow: TextOverflow.ellipsis,
              style: GoogleFonts.jetBrainsMono(fontSize: 11),
            ),
          ),
          if (d.confidenceLevel == 'uncertain')
            const StatusBadge(label: '?', color: AppColors.warning),
        ],
      ),
    );
  }
}

class _GraphEdgePainter extends CustomPainter {
  final List<GraphEdgeModel> edges;
  final Map<String, Offset> positions;
  final bool hasTrace;
  final Set<String> impactedEdgeIds;

  const _GraphEdgePainter({
    required this.edges,
    required this.positions,
    required this.hasTrace,
    required this.impactedEdgeIds,
  });

  @override
  void paint(Canvas canvas, Size size) {
    for (final edge in edges) {
      final p1 = positions[edge.source];
      final p2 = positions[edge.target];
      if (p1 == null || p2 == null) continue;

      final start = Offset(p1.dx + _nodeWidth, p1.dy + _nodeHeight / 2);
      final end = Offset(p2.dx, p2.dy + _nodeHeight / 2);
      final isImpacted = impactedEdgeIds.contains(edge.id);
      final isUncertain = edge.confidenceLevel == 'uncertain';

      final color = isImpacted
          ? AppColors.critical
          : isUncertain
              ? AppColors.warning
              : AppColors.cyan;
      final alpha = hasTrace && !isImpacted ? 0.12 : (isImpacted ? 0.95 : 0.45);

      final paint = Paint()
        ..color = color.withValues(alpha: alpha)
        ..strokeWidth = isImpacted ? 2.4 : 1.4
        ..style = PaintingStyle.stroke;

      final ctrlX = (start.dx + end.dx) / 2;
      final path = Path()
        ..moveTo(start.dx, start.dy)
        ..cubicTo(ctrlX, start.dy, ctrlX, end.dy, end.dx, end.dy);

      if (isUncertain) {
        _drawDashed(canvas, path, paint);
      } else {
        canvas.drawPath(path, paint);
      }

      // Draw arrowhead
      final arrowPaint = Paint()
        ..color = color.withValues(alpha: alpha)
        ..style = PaintingStyle.fill;
      final arrow = Path()
        ..moveTo(end.dx, end.dy)
        ..lineTo(end.dx - 7, end.dy - 4)
        ..lineTo(end.dx - 7, end.dy + 4)
        ..close();
      canvas.drawPath(arrow, arrowPaint);
    }
  }

  void _drawDashed(Canvas canvas, Path path, Paint paint) {
    for (final metric in path.computeMetrics()) {
      double dist = 0;
      while (dist < metric.length) {
        final next = math.min(dist + 6, metric.length);
        canvas.drawPath(metric.extractPath(dist, next), paint);
        dist += 11;
      }
    }
  }

  @override
  bool shouldRepaint(covariant _GraphEdgePainter oldDelegate) => true;
}
