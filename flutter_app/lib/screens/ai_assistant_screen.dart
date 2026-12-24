import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../models/project_model.dart';
import '../services/ai_service.dart';
import '../services/project_service.dart';
import '../widgets/empty_state.dart';
import '../widgets/status_badge.dart';

class _ChatMessage {
  final bool isUser;
  final String text;
  final bool grounded;
  final List<Map<String, dynamic>> sources;

  const _ChatMessage({
    required this.isUser,
    required this.text,
    this.grounded = true,
    this.sources = const [],
  });
}

class AiAssistantScreen extends StatefulWidget {
  final String? initialProjectId;
  final void Function(int navIndex, {String? projectId}) onNavigate;

  const AiAssistantScreen({
    super.key,
    this.initialProjectId,
    required this.onNavigate,
  });

  @override
  State<AiAssistantScreen> createState() => _AiAssistantScreenState();
}

class _AiAssistantScreenState extends State<AiAssistantScreen> {
  final _projectService = ProjectService();
  final _aiService = AiService();
  final _chatCtrl = TextEditingController();

  List<ProjectModel> _projects = [];
  String? _selectedProjectId;
  Map<String, dynamic>? _ragStatus;
  Map<String, dynamic>? _workflowResult;
  List<Map<String, dynamic>> _savedRecs = [];
  List<Map<String, dynamic>> _savedTests = [];
  final List<_ChatMessage> _messages = [];

  int _tabIndex = 0;
  bool _loadingProjects = true;
  bool _indexing = false;
  bool _generating = false;
  bool _asking = false;

  @override
  void initState() {
    super.initState();
    _selectedProjectId = widget.initialProjectId;
    _loadProjects();
  }

  @override
  void dispose() {
    _chatCtrl.dispose();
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
        await _loadProjectAiState(_selectedProjectId!);
      }
    } catch (e) {
      _toast(extractApiError(e));
    } finally {
      if (mounted) setState(() => _loadingProjects = false);
    }
  }

  Future<void> _loadProjectAiState(String projectId) async {
    try {
      final status = await _aiService.getRagStatus(projectId);
      final saved = await _aiService.listRecommendations(projectId);
      if (!mounted) return;
      setState(() {
        _ragStatus = status;
        _savedRecs = (saved['recommendations'] as List? ?? [])
            .map((e) => Map<String, dynamic>.from(e as Map))
            .toList();
        _savedTests = (saved['regression_tests'] as List? ?? [])
            .map((e) => Map<String, dynamic>.from(e as Map))
            .toList();
        _workflowResult = null;
        _messages.clear();
      });
    } catch (e) {
      _toast(extractApiError(e));
    }
  }

  Future<void> _indexContext() async {
    if (_selectedProjectId == null) return;
    setState(() => _indexing = true);
    try {
      final res = await _aiService.indexRag(_selectedProjectId!);
      final status = await _aiService.getRagStatus(_selectedProjectId!);
      if (mounted) setState(() => _ragStatus = status);
      _toast('Indexed ${res['total_chunks']} chunks (${res['embedding_backend']}).');
    } catch (e) {
      _toast(extractApiError(e));
    } finally {
      if (mounted) setState(() => _indexing = false);
    }
  }

  Future<void> _runWorkflow() async {
    if (_selectedProjectId == null) return;
    setState(() => _generating = true);
    try {
      final res = await _aiService.generateRecommendations(_selectedProjectId!);
      if (!mounted) return;
      setState(() {
        _workflowResult = res;
        _savedRecs = (res['recommendations'] as List? ?? [])
            .map((e) => Map<String, dynamic>.from(e as Map))
            .toList();
        _savedTests = (res['regression_tests'] as List? ?? [])
            .map((e) => Map<String, dynamic>.from(e as Map))
            .toList();
      });
      _toast('5-agent LangGraph analysis complete.');
    } catch (e) {
      _toast(extractApiError(e, 'Run a migration analysis first.'));
    } finally {
      if (mounted) setState(() => _generating = false);
    }
  }

  Future<void> _sendQuestion([String? preset]) async {
    final q = (preset ?? _chatCtrl.text).trim();
    if (q.length < 3 || _selectedProjectId == null) return;
    if (preset == null) _chatCtrl.clear();

    setState(() {
      _messages.add(_ChatMessage(isUser: true, text: q));
      _asking = true;
    });
    try {
      final res = await _aiService.askQuestion(_selectedProjectId!, q);
      if (!mounted) return;
      setState(() {
        _messages.add(_ChatMessage(
          isUser: false,
          text: res['answer'] as String? ?? '',
          grounded: res['grounded'] as bool? ?? false,
          sources: (res['sources'] as List? ?? [])
              .map((e) => Map<String, dynamic>.from(e as Map))
              .toList(),
        ));
      });
    } catch (e) {
      _toast(extractApiError(e));
    } finally {
      if (mounted) setState(() => _asking = false);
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
          icon: Icons.auto_awesome_outlined,
          title: 'Create a project first',
          message: 'Upload a schema, source code, and run a migration analysis to unlock RAG-grounded recommendations.',
          action: ElevatedButton(onPressed: () => widget.onNavigate(1), child: const Text('Go to My Projects')),
        ),
      );
    }

    final llmStatus = (_ragStatus?['llm_status'] as Map?) ?? {};
    final externalEnabled = llmStatus['external_ai_enabled'] == true;
    final indexedChunks = _ragStatus?['indexed_chunks'] ?? 0;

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
                Text('AI Recommendation Assistant', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
                const SizedBox(height: 4),
                Text('RAG-grounded explanations & 5-agent LangGraph orchestration anchored in verified findings.', style: Theme.of(context).textTheme.bodySmall),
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
                  _loadProjectAiState(v);
                },
              ),
            ),
          ],
        ),
        const SizedBox(height: 16),

        // RAG & Privacy Status Bar
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Wrap(
              spacing: 12,
              runSpacing: 10,
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    StatusBadge(
                      label: '$indexedChunks RAG chunks',
                      color: AppColors.cyan,
                      icon: Icons.layers_outlined,
                    ),
                    StatusBadge(
                      label: externalEnabled ? 'External LLM Approved' : 'Local Safe Mode',
                      color: externalEnabled ? AppColors.purple : AppColors.success,
                      icon: Icons.lock_outline,
                    ),
                    StatusBadge(
                      label: '${_ragStatus?['embedding_backend'] ?? 'local-hashed-384d'}',
                      color: AppColors.electricBlue,
                    ),
                  ],
                ),
                Wrap(
                  spacing: 8,
                  children: [
                    OutlinedButton.icon(
                      onPressed: _indexing ? null : _indexContext,
                      icon: const Icon(Icons.sync, size: 16),
                      label: Text(_indexing ? 'Indexing...' : 'Index Project'),
                    ),
                    ElevatedButton.icon(
                      onPressed: _generating ? null : _runWorkflow,
                      icon: const Icon(Icons.auto_awesome, size: 16),
                      label: Text(_generating ? 'Running Agents...' : 'Run 5-Agent Analysis'),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),

        SegmentedButton<int>(
          segments: const [
            ButtonSegment(value: 0, icon: Icon(Icons.lightbulb_outline, size: 16), label: Text('Recommendations & Agents')),
            ButtonSegment(value: 1, icon: Icon(Icons.chat_bubble_outline, size: 16), label: Text('Ask SchemaTix')),
          ],
          selected: {_tabIndex},
          onSelectionChanged: (s) => setState(() => _tabIndex = s.first),
        ),
        const SizedBox(height: 18),

        if (_tabIndex == 0) _buildRecommendationsTab() else _buildChatTab(),
      ],
    );
  }

  Widget _buildRecommendationsTab() {
    final agentTrace = (_workflowResult?['agent_trace'] as List? ?? []).map((e) => e.toString()).toList();
    if (_savedRecs.isEmpty && _savedTests.isEmpty) {
      return EmptyStateCard(
        icon: Icons.auto_awesome_outlined,
        title: 'No recommendations generated yet',
        message: 'Run at least one migration proposal in Migration Analyzer, then click "Run 5-Agent Analysis" above.',
        action: ElevatedButton(
          onPressed: () => widget.onNavigate(5, projectId: _selectedProjectId),
          child: const Text('Open Migration Analyzer'),
        ),
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (agentTrace.isNotEmpty) ...[
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Wrap(
                spacing: 8,
                runSpacing: 8,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  const Text('LANGGRAPH PIPELINE:', style: TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: AppColors.cyan, letterSpacing: 1)),
                  ...agentTrace.map((a) => StatusBadge(label: a, color: AppColors.purple, icon: Icons.check)),
                ],
              ),
            ),
          ),
          const SizedBox(height: 16),
        ],

        Text('Recommendations & Suggested Fixes (${_savedRecs.length})', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: 10),
        ..._savedRecs.map((rec) {
          final conf = rec['confidence_label']?.toString() ?? 'deterministic_suggestion';
          final color = conf == 'uncertain_notice'
              ? AppColors.warning
              : conf == 'ai_suggestion'
                  ? AppColors.purple
                  : AppColors.cyan;
          final badgeLabel = conf == 'uncertain_notice'
              ? 'Needs Manual Review'
              : conf == 'ai_suggestion'
                  ? 'AI Suggestion'
                  : 'Grounded Suggestion';
          final sources = (rec['supporting_sources'] as List? ?? []).map((e) => e.toString()).toList();
          return Card(
            margin: const EdgeInsets.only(bottom: 12),
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Expanded(
                        child: Text(rec['title']?.toString() ?? '', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
                      ),
                      StatusBadge(label: badgeLabel, color: color),
                      IconButton(
                        tooltip: 'Copy recommendation',
                        icon: const Icon(Icons.copy, size: 16),
                        onPressed: () {
                          Clipboard.setData(ClipboardData(text: rec['content']?.toString() ?? ''));
                          _toast('Copied to clipboard.');
                        },
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  SelectableText(
                    rec['content']?.toString() ?? '',
                    style: GoogleFonts.jetBrainsMono(fontSize: 12, height: 1.45),
                  ),
                  if (sources.isNotEmpty) ...[
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      children: sources.map((s) => StatusBadge(label: s, color: AppColors.electricBlue)).toList(),
                    ),
                  ],
                ],
              ),
            ),
          );
        }),

        if (_savedTests.isNotEmpty) ...[
          const SizedBox(height: 18),
          Text('Generated Regression Test Candidates (${_savedTests.length})', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: 10),
          ..._savedTests.map((t) => Card(
                margin: const EdgeInsets.only(bottom: 10),
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Wrap(
                        spacing: 8,
                        runSpacing: 6,
                        crossAxisAlignment: WrapCrossAlignment.center,
                        children: [
                          Text(t['test_name']?.toString() ?? '', style: const TextStyle(fontWeight: FontWeight.w700)),
                          StatusBadge(label: t['priority']?.toString() ?? 'MEDIUM', color: AppColors.riskColor(t['priority']?.toString() ?? 'MEDIUM')),
                          const StatusBadge(label: 'Generated (Review Required)', color: AppColors.purple),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Text(t['purpose']?.toString() ?? '', style: const TextStyle(fontSize: 12.5)),
                    ],
                  ),
                ),
              )),
        ],
      ],
    );
  }

  Widget _buildChatTab() {
    final presets = [
      'Why is this migration considered high risk?',
      'Which functions depend on student_name?',
      'Suggest a safer migration approach.',
      'Which regression tests should I perform?',
    ];

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: presets
                  .map((p) => ActionChip(
                        label: Text(p, style: const TextStyle(fontSize: 11.5)),
                        onPressed: _asking ? null : () => _sendQuestion(p),
                      ))
                  .toList(),
            ),
            const Divider(height: 24),
            if (_messages.isEmpty)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 28),
                child: Text(
                  'Ask SchemaTix about your uploaded schema, detected SQL queries, dependencies, or migration risks. Answers cite real project context only.',
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              )
            else
              ..._messages.map((m) => Container(
                    margin: const EdgeInsets.only(bottom: 12),
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(12),
                      color: m.isUser
                          ? AppColors.electricBlue.withValues(alpha: 0.14)
                          : Theme.of(context).scaffoldBackgroundColor,
                      border: Border.all(
                        color: m.isUser
                            ? AppColors.electricBlue.withValues(alpha: 0.35)
                            : Theme.of(context).dividerColor,
                      ),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          m.isUser ? 'You' : 'SchemaTix (${m.grounded ? 'Grounded' : 'Insufficient Context'})',
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w700,
                            color: m.isUser ? AppColors.electricBlue : (m.grounded ? AppColors.cyan : AppColors.warning),
                          ),
                        ),
                        const SizedBox(height: 6),
                        SelectableText(m.text, style: const TextStyle(fontSize: 13, height: 1.45)),
                        if (m.sources.isNotEmpty) ...[
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 6,
                            runSpacing: 6,
                            children: m.sources
                                .map((s) => StatusBadge(
                                      label: '${s['source_file']}${s['start_line'] != null ? ':${s['start_line']}' : ''} (${s['score']})',
                                      color: AppColors.purple,
                                    ))
                                .toList(),
                          ),
                        ],
                      ],
                    ),
                  )),
            const SizedBox(height: 8),
            Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _chatCtrl,
                    decoration: const InputDecoration(
                      hintText: 'Ask about your schema, risks, or safe migration steps...',
                    ),
                    onSubmitted: (_) => _sendQuestion(),
                  ),
                ),
                const SizedBox(width: 10),
                ElevatedButton.icon(
                  onPressed: _asking ? null : () => _sendQuestion(),
                  icon: const Icon(Icons.send, size: 16),
                  label: Text(_asking ? '...' : 'Ask'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
