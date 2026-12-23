import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:provider/provider.dart';
import '../core/app_theme.dart';
import '../providers/theme_provider.dart';
import '../widgets/brand_logo.dart';
import '../widgets/status_badge.dart';
import 'login_screen.dart';
import 'register_screen.dart';

class _DemoScenario {
  final String id;
  final String label;
  final String change;
  final String risk;
  final String summary;
  final List<(String, String, String)> references;
  final String recommendation;

  const _DemoScenario({
    required this.id,
    required this.label,
    required this.change,
    required this.risk,
    required this.summary,
    required this.references,
    required this.recommendation,
  });
}

const _demoScenarios = [
  _DemoScenario(
    id: 'rename_col',
    label: 'Rename Column',
    change: 'students.student_name → students.full_name',
    risk: 'HIGH',
    summary: '2 confirmed queries and 2 repository methods reference students.student_name.',
    references: [
      ('student_service.py:10', 'StudentRepository.get_student_profile', 'Confirmed'),
      ('EnrollmentRepository.java:16', 'EnrollmentRepository.findEnrollmentsByStudent', 'Confirmed'),
      ('student_service.py:25', 'StudentRepository.search_students_dynamic', 'Needs Manual Review'),
    ],
    recommendation:
        'Add full_name as nullable, backfill existing records, dual-write during rollout, update all SQL queries, then drop student_name.',
  ),
  _DemoScenario(
    id: 'delete_tbl',
    label: 'Delete Table',
    change: 'DROP TABLE attendance',
    risk: 'CRITICAL',
    summary: 'Destructive change breaking both Python and Java attendance read/write paths.',
    references: [
      ('student_service.py:20', 'StudentRepository.delete_attendance_record', 'Confirmed'),
      ('EnrollmentRepository.java:27', 'EnrollmentRepository.recordAttendance', 'Confirmed'),
    ],
    recommendation:
        'Archive attendance rows first, remove application write paths behind a feature flag, and wait one release before dropping.',
  ),
  _DemoScenario(
    id: 'add_col',
    label: 'Add Column',
    change: 'ALTER TABLE students ADD COLUMN phone_number VARCHAR(20)',
    risk: 'LOW',
    summary: 'Additive nullable column with zero confirmed breaking dependencies.',
    references: [],
    recommendation:
        'Safe to apply as an expand migration. Verify explicit column lists in INSERT statements and add API validation tests.',
  ),
];

class LandingScreen extends StatefulWidget {
  const LandingScreen({super.key});

  @override
  State<LandingScreen> createState() => _LandingScreenState();
}

class _LandingScreenState extends State<LandingScreen> {
  String _selectedId = _demoScenarios.first.id;
  final ScrollController _scrollCtrl = ScrollController();
  final GlobalKey _demoKey = GlobalKey();

  void _openLogin() {
    Navigator.of(context).push(MaterialPageRoute(builder: (_) => const LoginScreen()));
  }

  void _openRegister() {
    Navigator.of(context).push(MaterialPageRoute(builder: (_) => const RegisterScreen()));
  }

  void _scrollToDemo() {
    final ctx = _demoKey.currentContext;
    if (ctx != null) {
      Scrollable.ensureVisible(ctx, duration: const Duration(milliseconds: 500), curve: Curves.easeOut);
    }
  }

  @override
  void dispose() {
    _scrollCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final themeProv = context.watch<ThemeProvider>();
    final isDark = themeProv.isDark;
    final scenario = _demoScenarios.firstWhere((s) => s.id == _selectedId);
    final riskColor = AppColors.riskColor(scenario.risk);
    final width = MediaQuery.of(context).size.width;
    final isWide = width >= 900;

    return Scaffold(
      appBar: AppBar(
        toolbarHeight: 68,
        titleSpacing: isWide ? 48 : 16,
        title: const BrandLogo(),
        bottom: PreferredSize(
          preferredSize: const Size.fromHeight(1),
          child: Divider(height: 1, color: Theme.of(context).dividerColor),
        ),
        actions: [
          if (isWide) ...[
            TextButton(onPressed: _scrollToDemo, child: const Text('Explore Demo')),
            const SizedBox(width: 8),
          ],
          IconButton(
            tooltip: isDark ? 'Switch to light mode' : 'Switch to dark mode',
            onPressed: themeProv.toggleTheme,
            icon: Icon(isDark ? Icons.light_mode_outlined : Icons.dark_mode_outlined),
          ),
          const SizedBox(width: 8),
          OutlinedButton(onPressed: _openLogin, child: const Text('Login')),
          const SizedBox(width: 10),
          ElevatedButton(onPressed: _openRegister, child: const Text('Get Started')),
          SizedBox(width: isWide ? 48 : 16),
        ],
      ),
      body: SingleChildScrollView(
        controller: _scrollCtrl,
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 1180),
            child: Padding(
              padding: EdgeInsets.symmetric(horizontal: isWide ? 32 : 16, vertical: 44),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  // Hero
                  Container(
                    padding: EdgeInsets.symmetric(horizontal: isWide ? 56 : 24, vertical: isWide ? 64 : 40),
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(24),
                      border: Border.all(
                        color: isDark ? AppColors.navy700 : AppColors.lightBorder,
                      ),
                      gradient: LinearGradient(
                        begin: Alignment.topLeft,
                        end: Alignment.bottomRight,
                        colors: isDark
                            ? [AppColors.navy900, const Color(0xFF10193A), const Color(0xFF171336)]
                            : [Colors.white, const Color(0xFFEFF6FF), const Color(0xFFF5F3FF)],
                      ),
                    ),
                    child: Column(
                      children: [
                        const StatusBadge(
                          label: 'Predict the Impact. Protect the Code.',
                          color: AppColors.cyan,
                          icon: Icons.verified_user_outlined,
                        ),
                        const SizedBox(height: 24),
                        Text(
                          "Database Changes Shouldn't\nBreak Your Application.",
                          textAlign: TextAlign.center,
                          style: Theme.of(context).textTheme.displaySmall?.copyWith(
                                fontWeight: FontWeight.w800,
                                height: 1.15,
                                letterSpacing: -1,
                              ),
                        ),
                        const SizedBox(height: 18),
                        ConstrainedBox(
                          constraints: const BoxConstraints(maxWidth: 680),
                          child: Text(
                            'SchemaTix helps developers analyze PostgreSQL schema modifications, identify affected Python & Java components, visualize dependencies, and receive explainable migration recommendations before making changes.',
                            textAlign: TextAlign.center,
                            style: Theme.of(context).textTheme.bodyLarge?.copyWith(
                                  height: 1.55,
                                  color: isDark ? const Color(0xFFCBD5E1) : const Color(0xFF475569),
                                ),
                          ),
                        ),
                        const SizedBox(height: 30),
                        Wrap(
                          spacing: 14,
                          runSpacing: 12,
                          alignment: WrapAlignment.center,
                          children: [
                            ElevatedButton.icon(
                              onPressed: _openRegister,
                              icon: const Icon(Icons.arrow_forward, size: 18),
                              label: const Text('Get Started'),
                            ),
                            OutlinedButton.icon(
                              onPressed: _scrollToDemo,
                              icon: const Icon(Icons.play_circle_outline, size: 18, color: AppColors.cyan),
                              label: const Text('Explore Demo'),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 52),

                  // Interactive Demo Preview
                  Container(
                    key: _demoKey,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'INTERACTIVE SAMPLE PREVIEW',
                          style: TextStyle(
                            color: AppColors.cyan,
                            fontSize: 11,
                            fontWeight: FontWeight.w700,
                            letterSpacing: 1.4,
                          ),
                        ),
                        const SizedBox(height: 6),
                        Wrap(
                          spacing: 12,
                          runSpacing: 12,
                          alignment: WrapAlignment.spaceBetween,
                          crossAxisAlignment: WrapCrossAlignment.center,
                          children: [
                            Text(
                              'Simulate a Migration Before Deploying',
                              style: Theme.of(context).textTheme.headlineSmall?.copyWith(
                                    fontWeight: FontWeight.w700,
                                  ),
                            ),
                            Wrap(
                              spacing: 8,
                              runSpacing: 8,
                              children: _demoScenarios.map((item) {
                                final active = item.id == _selectedId;
                                return ChoiceChip(
                                  label: Text(item.label),
                                  selected: active,
                                  selectedColor: AppColors.electricBlueDark,
                                  labelStyle: TextStyle(
                                    color: active ? Colors.white : null,
                                    fontWeight: FontWeight.w600,
                                    fontSize: 12,
                                  ),
                                  onSelected: (_) => setState(() => _selectedId = item.id),
                                );
                              }).toList(),
                            ),
                          ],
                        ),
                        const SizedBox(height: 16),
                        Card(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.stretch,
                            children: [
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
                                decoration: BoxDecoration(
                                  color: isDark ? AppColors.navy950 : const Color(0xFFF8FAFC),
                                  borderRadius: const BorderRadius.vertical(top: Radius.circular(14)),
                                  border: Border(bottom: BorderSide(color: Theme.of(context).dividerColor)),
                                ),
                                child: Wrap(
                                  spacing: 12,
                                  runSpacing: 8,
                                  alignment: WrapAlignment.spaceBetween,
                                  crossAxisAlignment: WrapCrossAlignment.center,
                                  children: [
                                    Text(
                                      scenario.change,
                                      style: GoogleFonts.jetBrainsMono(
                                        fontSize: 13,
                                        fontWeight: FontWeight.w600,
                                        color: isDark ? AppColors.cyan : AppColors.electricBlueDark,
                                      ),
                                    ),
                                    StatusBadge(label: '${scenario.risk} RISK', color: riskColor),
                                  ],
                                ),
                              ),
                              Padding(
                                padding: const EdgeInsets.all(20),
                                child: isWide
                                    ? Row(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        children: [
                                          Expanded(flex: 7, child: _buildScenarioRefs(context, scenario)),
                                          const SizedBox(width: 24),
                                          Expanded(flex: 5, child: _buildScenarioAdvice(context, scenario)),
                                        ],
                                      )
                                    : Column(
                                        crossAxisAlignment: CrossAxisAlignment.stretch,
                                        children: [
                                          _buildScenarioRefs(context, scenario),
                                          const SizedBox(height: 20),
                                          _buildScenarioAdvice(context, scenario),
                                        ],
                                      ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 56),

                  // Key Features
                  Text(
                    'Why SchemaTix?',
                    textAlign: TextAlign.center,
                    style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700),
                  ),
                  const SizedBox(height: 22),
                  LayoutBuilder(
                    builder: (context, constraints) {
                      final cols = constraints.maxWidth >= 900 ? 3 : constraints.maxWidth >= 600 ? 2 : 1;
                      final itemW = (constraints.maxWidth - (cols - 1) * 16) / cols;
                      final items = [
                        (Icons.storage_outlined, 'Database Schema Explorer', 'Parse PostgreSQL .sql files with SQLGlot to view tables, keys, constraints, and indexes.', AppColors.electricBlue),
                        (Icons.code_rounded, 'Source Code Analyzer', 'Analyze Python and Java statically via AST & Tree-sitter with dynamic SQL flagged for manual review.', AppColors.cyan),
                        (Icons.account_tree_outlined, 'Dependency Graph', 'Visualize paths from columns to SQL queries and backend functions with risk highlighting (Phase 3).', AppColors.purple),
                        (Icons.warning_amber_rounded, 'Migration Impact Analyzer', 'Simulate schema changes and compare What-If scenarios before running migrations (Phase 4).', AppColors.warning),
                        (Icons.auto_awesome_outlined, 'Explainable AI Assistant', 'RAG-grounded SQL & code suggestions backed strictly by verified findings (Phase 5).', AppColors.electricBlue),
                        (Icons.science_outlined, 'Isolated Regression Tests', 'Review and execute compatibility checks safely inside temporary Docker PostgreSQL (Phase 7).', AppColors.success),
                      ];
                      return Wrap(
                        spacing: 16,
                        runSpacing: 16,
                        children: items
                            .map((f) => SizedBox(
                                  width: itemW,
                                  child: Card(
                                    child: Padding(
                                      padding: const EdgeInsets.all(20),
                                      child: Column(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        children: [
                                          Container(
                                            padding: const EdgeInsets.all(10),
                                            decoration: BoxDecoration(
                                              color: f.$4.withValues(alpha: 0.14),
                                              borderRadius: BorderRadius.circular(10),
                                            ),
                                            child: Icon(f.$1, color: f.$4, size: 22),
                                          ),
                                          const SizedBox(height: 14),
                                          Text(
                                            f.$2,
                                            style: Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                                          ),
                                          const SizedBox(height: 6),
                                          Text(
                                            f.$3,
                                            style: Theme.of(context).textTheme.bodySmall?.copyWith(height: 1.5, fontSize: 13),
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
                  const SizedBox(height: 48),
                  const Divider(),
                  const SizedBox(height: 20),
                  Wrap(
                    alignment: WrapAlignment.spaceBetween,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    runSpacing: 12,
                    children: [
                      const BrandLogo(),
                      Text(
                        'SchemaTix • FastAPI + SQLGlot + Tree-sitter + Flutter',
                        style: Theme.of(context).textTheme.bodySmall,
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildScenarioRefs(BuildContext context, _DemoScenario scenario) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(scenario.summary, style: Theme.of(context).textTheme.bodyMedium),
        const SizedBox(height: 14),
        if (scenario.references.isEmpty)
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: AppColors.success.withValues(alpha: 0.1),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: AppColors.success.withValues(alpha: 0.3)),
            ),
            child: const Row(
              children: [
                Icon(Icons.check_circle_outline, color: AppColors.success, size: 20),
                SizedBox(width: 10),
                Expanded(
                  child: Text('No breaking SQL query or backend function dependencies detected.'),
                ),
              ],
            ),
          )
        else
          ...scenario.references.map((r) => Container(
                margin: const EdgeInsets.only(bottom: 10),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: Theme.of(context).dividerColor),
                ),
                child: Wrap(
                  spacing: 8,
                  runSpacing: 6,
                  alignment: WrapAlignment.spaceBetween,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          r.$1,
                          style: GoogleFonts.jetBrainsMono(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: AppColors.electricBlue,
                          ),
                        ),
                        Text(r.$2, style: GoogleFonts.jetBrainsMono(fontSize: 11)),
                      ],
                    ),
                    StatusBadge(
                      label: r.$3,
                      color: r.$3 == 'Confirmed' ? AppColors.success : AppColors.warning,
                    ),
                  ],
                ),
              )),
      ],
    );
  }

  Widget _buildScenarioAdvice(BuildContext context, _DemoScenario scenario) {
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: AppColors.purple.withValues(alpha: 0.08),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.purple.withValues(alpha: 0.25)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Icon(Icons.auto_awesome, size: 16, color: AppColors.purple),
              SizedBox(width: 6),
              Text(
                'SAFER MIGRATION STRATEGY',
                style: TextStyle(
                  color: AppColors.purple,
                  fontSize: 11,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 0.8,
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Text(scenario.recommendation, style: Theme.of(context).textTheme.bodyMedium?.copyWith(height: 1.5)),
          const SizedBox(height: 16),
          SizedBox(
            width: double.infinity,
            child: ElevatedButton.icon(
              onPressed: _openRegister,
              icon: const Icon(Icons.rocket_launch_outlined, size: 16),
              label: const Text('Analyze Your Own Schema'),
            ),
          ),
        ],
      ),
    );
  }
}
