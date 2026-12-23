import 'package:flutter/material.dart';
import '../core/app_theme.dart';
import '../widgets/status_badge.dart';

class PhasePlaceholderScreen extends StatelessWidget {
  final String title;
  final String phase;
  final String description;
  final List<String> features;

  const PhasePlaceholderScreen({
    super.key,
    required this.title,
    required this.phase,
    required this.description,
    required this.features,
  });

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Align(
          alignment: Alignment.centerLeft,
          child: StatusBadge(label: 'Planned for Phase $phase', color: AppColors.purple, icon: Icons.schedule),
        ),
        const SizedBox(height: 12),
        Text(title, style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
        const SizedBox(height: 6),
        Text(description, style: Theme.of(context).textTheme.bodyMedium),
        const SizedBox(height: 20),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(22),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'NO MOCK DATA DISPLAYED — SCHEDULED IMPLEMENTATION',
                  style: Theme.of(context).textTheme.labelSmall?.copyWith(
                        letterSpacing: 1,
                        fontWeight: FontWeight.w700,
                        color: AppColors.cyan,
                      ),
                ),
                const SizedBox(height: 14),
                ...features.map((f) => Padding(
                      padding: const EdgeInsets.only(bottom: 10),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Icon(Icons.check_circle_outline, size: 16, color: AppColors.electricBlue),
                          const SizedBox(width: 10),
                          Expanded(child: Text(f)),
                        ],
                      ),
                    )),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
