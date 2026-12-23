import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../providers/auth_provider.dart';
import '../providers/theme_provider.dart';
import '../screens/dashboard_screen.dart';
import '../screens/phase_placeholder_screen.dart';
import '../screens/projects_screen.dart';
import '../screens/schema_explorer_screen.dart';
import '../screens/settings_screen.dart';
import '../screens/source_analyzer_screen.dart';
import 'brand_logo.dart';
import 'status_badge.dart';

class _NavItem {
  final String label;
  final IconData icon;
  final String? phaseTag;
  const _NavItem(this.label, this.icon, [this.phaseTag]);
}

const _navItems = [
  _NavItem('Dashboard', Icons.dashboard_outlined),
  _NavItem('My Projects', Icons.folder_outlined),
  _NavItem('Schema Explorer', Icons.storage_outlined),
  _NavItem('Source Analyzer', Icons.code_rounded),
  _NavItem('Dependency Graph', Icons.account_tree_outlined, 'P3'),
  _NavItem('Migration Analyzer', Icons.warning_amber_rounded, 'P4'),
  _NavItem('Risk Assessment', Icons.shield_outlined, 'P4'),
  _NavItem('AI Assistant', Icons.auto_awesome_outlined, 'P5'),
  _NavItem('Regression Tests', Icons.science_outlined, 'P7'),
  _NavItem('Reports', Icons.description_outlined, 'P7'),
  _NavItem('Analysis History', Icons.history, 'P8'),
  _NavItem('Settings', Icons.settings_outlined),
];

class AppShell extends StatefulWidget {
  const AppShell({super.key});

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  int _selectedIndex = 0;
  bool _sidebarExpanded = true;
  String? _activeProjectId;

  void _navigate(int index, {String? projectId}) {
    setState(() {
      _selectedIndex = index;
      if (projectId != null) _activeProjectId = projectId;
    });
  }

  Widget _buildPage() {
    switch (_selectedIndex) {
      case 0:
        return DashboardScreen(onNavigate: _navigate);
      case 1:
        return ProjectsScreen(onNavigate: _navigate);
      case 2:
        return SchemaExplorerScreen(initialProjectId: _activeProjectId, onNavigate: _navigate);
      case 3:
        return SourceAnalyzerScreen(initialProjectId: _activeProjectId, onNavigate: _navigate);
      case 4:
        return const PhasePlaceholderScreen(
          title: 'Interactive Dependency Graph',
          phase: '3',
          description: 'Trace database tables, columns, SQL queries, backend functions, and files with NetworkX DFS/BFS traversal.',
          features: [
            'Draggable nodes with zoom, pan, search, and node-type filters.',
            'Risk-based highlighting (red/orange/green/gray) and Impact Path Explorer.',
          ],
        );
      case 5:
        return const PhasePlaceholderScreen(
          title: 'Migration Impact Analyzer',
          phase: '4',
          description: 'Simulate database schema changes and compare What-If scenarios before modifying your database.',
          features: [
            'Supports rename/delete/add table or column, data type changes, constraints, nullability, and foreign keys.',
            'What-If simulator comparing multiple migration proposals side by side.',
          ],
        );
      case 6:
        return const PhasePlaceholderScreen(
          title: 'Risk Assessment Center',
          phase: '4',
          description: 'Explainable rule-based Low, Medium, High, and Critical classifications with source evidence.',
          features: [
            'Explains what changed, affected component, why it fails, confidence, and recommended fixes.',
          ],
        );
      case 7:
        return const PhasePlaceholderScreen(
          title: 'AI Recommendation Assistant',
          phase: '5–6',
          description: 'RAG-grounded explanations and Ask SchemaTix chatbot built on verified analysis evidence.',
          features: [
            'pgvector embeddings + 5-agent LangGraph workflow.',
            'Separates verified findings, AI suggestions, and uncertain patterns.',
          ],
        );
      case 8:
        return const PhasePlaceholderScreen(
          title: 'Automated Regression Tests',
          phase: '6–7',
          description: 'Review recommended tests and run approved checks inside isolated Docker PostgreSQL containers.',
          features: [
            'Interactive test checklist (Not Started, In Progress, Passed, Failed).',
            'Temporary isolated database destroyed after execution.',
          ],
        );
      case 9:
        return const PhasePlaceholderScreen(
          title: 'Impact Reports',
          phase: '7',
          description: 'Generate downloadable PDF (ReportLab) and JSON migration impact reports.',
          features: ['Distinguishes confirmed findings from AI-generated recommendations.'],
        );
      case 10:
        return const PhasePlaceholderScreen(
          title: 'Analysis History',
          phase: '8',
          description: 'Search, compare, download, and manage historical migration analyses.',
          features: ['Side-by-side comparison across schema versions and archived reports.'],
        );
      case 11:
        return const SettingsScreen();
      default:
        return DashboardScreen(onNavigate: _navigate);
    }
  }

  Widget _buildSidebar({required bool isDrawer}) {
    final auth = context.watch<AuthProvider>();
    final expanded = isDrawer || _sidebarExpanded;

    return Container(
      width: expanded ? 248 : 74,
      decoration: BoxDecoration(
        color: Theme.of(context).cardTheme.color,
        border: Border(right: BorderSide(color: Theme.of(context).dividerColor)),
      ),
      child: Column(
        children: [
          Container(
            height: 64,
            padding: const EdgeInsets.symmetric(horizontal: 16),
            alignment: expanded ? Alignment.centerLeft : Alignment.center,
            decoration: BoxDecoration(
              border: Border(bottom: BorderSide(color: Theme.of(context).dividerColor)),
            ),
            child: BrandLogo(compact: !expanded),
          ),
          Expanded(
            child: ListView.builder(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 12),
              itemCount: _navItems.length,
              itemBuilder: (_, idx) {
                final item = _navItems[idx];
                final active = idx == _selectedIndex;
                return Padding(
                  padding: const EdgeInsets.only(bottom: 3),
                  child: Material(
                    color: active ? AppColors.electricBlue.withValues(alpha: 0.14) : Colors.transparent,
                    borderRadius: BorderRadius.circular(10),
                    child: InkWell(
                      borderRadius: BorderRadius.circular(10),
                      onTap: () {
                        _navigate(idx);
                        if (isDrawer) Navigator.of(context).pop();
                      },
                      child: Padding(
                        padding: EdgeInsets.symmetric(horizontal: expanded ? 12 : 0, vertical: 10),
                        child: Row(
                          mainAxisAlignment: expanded ? MainAxisAlignment.start : MainAxisAlignment.center,
                          children: [
                            Icon(
                              item.icon,
                              size: 19,
                              color: active ? AppColors.cyan : Colors.grey.shade500,
                            ),
                            if (expanded) ...[
                              const SizedBox(width: 12),
                              Expanded(
                                child: Text(
                                  item.label,
                                  overflow: TextOverflow.ellipsis,
                                  style: TextStyle(
                                    fontSize: 13,
                                    fontWeight: active ? FontWeight.w700 : FontWeight.w500,
                                    color: active ? AppColors.cyan : null,
                                  ),
                                ),
                              ),
                              if (item.phaseTag != null)
                                Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 2),
                                  decoration: BoxDecoration(
                                    color: Colors.grey.withValues(alpha: 0.15),
                                    borderRadius: BorderRadius.circular(4),
                                  ),
                                  child: Text(
                                    item.phaseTag!,
                                    style: const TextStyle(fontSize: 9, fontWeight: FontWeight.w600),
                                  ),
                                ),
                            ],
                          ],
                        ),
                      ),
                    ),
                  ),
                );
              },
            ),
          ),
          const Divider(height: 1),
          if (!isDrawer)
            ListTile(
              dense: true,
              leading: Icon(_sidebarExpanded ? Icons.chevron_left : Icons.chevron_right, size: 20),
              title: expanded ? const Text('Collapse', style: TextStyle(fontSize: 12)) : null,
              onTap: () => setState(() => _sidebarExpanded = !_sidebarExpanded),
            ),
          ListTile(
            dense: true,
            leading: const Icon(Icons.logout, size: 19, color: AppColors.critical),
            title: expanded ? const Text('Sign Out', style: TextStyle(fontSize: 13, color: AppColors.critical)) : null,
            onTap: () async {
              if (isDrawer) Navigator.of(context).pop();
              await auth.logout();
            },
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final themeProv = context.watch<ThemeProvider>();
    final user = context.watch<AuthProvider>().user;
    final isWide = MediaQuery.of(context).size.width >= 960;

    return Scaffold(
      drawer: isWide ? null : Drawer(child: SafeArea(child: _buildSidebar(isDrawer: true))),
      body: Row(
        children: [
          if (isWide) _buildSidebar(isDrawer: false),
          Expanded(
            child: Column(
              children: [
                Container(
                  height: 64,
                  padding: const EdgeInsets.symmetric(horizontal: 18),
                  decoration: BoxDecoration(
                    color: Theme.of(context).appBarTheme.backgroundColor,
                    border: Border(bottom: BorderSide(color: Theme.of(context).dividerColor)),
                  ),
                  child: Row(
                    children: [
                      if (!isWide)
                        Builder(
                          builder: (ctx) => IconButton(
                            icon: const Icon(Icons.menu),
                            onPressed: () => Scaffold.of(ctx).openDrawer(),
                          ),
                        ),
                      if (isWide)
                        const StatusBadge(
                          label: 'Phase 2 Active • Static Safe Analysis',
                          color: AppColors.success,
                          icon: Icons.verified_user_outlined,
                        ),
                      const Spacer(),
                      IconButton(
                        tooltip: themeProv.isDark ? 'Switch to light mode' : 'Switch to dark mode',
                        onPressed: themeProv.toggleTheme,
                        icon: Icon(themeProv.isDark ? Icons.light_mode_outlined : Icons.dark_mode_outlined),
                      ),
                      const SizedBox(width: 8),
                      InkWell(
                        borderRadius: BorderRadius.circular(10),
                        onTap: () => _navigate(11),
                        child: Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                          child: Row(
                            children: [
                              CircleAvatar(
                                radius: 16,
                                backgroundColor: AppColors.purple,
                                child: Text(
                                  getInitials(user?.fullName),
                                  style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w700),
                                ),
                              ),
                              if (isWide) ...[
                                const SizedBox(width: 10),
                                Column(
                                  mainAxisAlignment: MainAxisAlignment.center,
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(user?.fullName ?? '', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
                                    Text(user?.email ?? '', style: TextStyle(fontSize: 10, color: Colors.grey.shade500)),
                                  ],
                                ),
                              ],
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                Expanded(child: _buildPage()),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
