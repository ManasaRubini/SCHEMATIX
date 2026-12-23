import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../core/app_theme.dart';
import '../core/formatters.dart';
import '../providers/auth_provider.dart';
import '../providers/theme_provider.dart';
import '../services/project_service.dart';

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  final _nameCtrl = TextEditingController();
  final _currentPwCtrl = TextEditingController();
  final _newPwCtrl = TextEditingController();
  final _confirmPwCtrl = TextEditingController();
  bool _savingProfile = false;
  bool _savingPw = false;
  Map<String, dynamic>? _health;

  @override
  void initState() {
    super.initState();
    _nameCtrl.text = context.read<AuthProvider>().user?.fullName ?? '';
    ProjectService().getHealth().then((h) {
      if (mounted) setState(() => _health = h);
    }).catchError((_) {});
  }

  @override
  void dispose() {
    _nameCtrl.dispose();
    _currentPwCtrl.dispose();
    _newPwCtrl.dispose();
    _confirmPwCtrl.dispose();
    super.dispose();
  }

  void _msg(String text) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }

  Future<void> _saveProfile() async {
    if (_nameCtrl.text.trim().length < 2) {
      _msg('Full name must be at least 2 characters.');
      return;
    }
    setState(() => _savingProfile = true);
    try {
      await context.read<AuthProvider>().updateProfile(fullName: _nameCtrl.text.trim());
      _msg('Profile updated.');
    } catch (e) {
      _msg(extractApiError(e));
    } finally {
      if (mounted) setState(() => _savingProfile = false);
    }
  }

  Future<void> _savePassword() async {
    if (_currentPwCtrl.text.isEmpty || _newPwCtrl.text.length < 8) {
      _msg('Enter current password and a new password (min 8 characters).');
      return;
    }
    if (_newPwCtrl.text != _confirmPwCtrl.text) {
      _msg('New passwords do not match.');
      return;
    }
    setState(() => _savingPw = true);
    try {
      await context.read<AuthProvider>().updateProfile(
            currentPassword: _currentPwCtrl.text,
            newPassword: _newPwCtrl.text,
          );
      _currentPwCtrl.clear();
      _newPwCtrl.clear();
      _confirmPwCtrl.clear();
      _msg('Password updated securely.');
    } catch (e) {
      _msg(extractApiError(e));
    } finally {
      if (mounted) setState(() => _savingPw = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = context.watch<AuthProvider>().user;
    final themeProv = context.watch<ThemeProvider>();

    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Text('Settings', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
        const SizedBox(height: 4),
        Text('Manage your account, appearance, and backend connectivity.', style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: 20),

        Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Profile Information', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                const SizedBox(height: 14),
                TextField(
                  enabled: false,
                  decoration: InputDecoration(labelText: 'Email', hintText: user?.email ?? ''),
                  controller: TextEditingController(text: user?.email ?? ''),
                ),
                const SizedBox(height: 12),
                TextField(controller: _nameCtrl, decoration: const InputDecoration(labelText: 'Full Name')),
                const SizedBox(height: 14),
                ElevatedButton(
                  onPressed: _savingProfile ? null : _saveProfile,
                  child: Text(_savingProfile ? 'Saving...' : 'Save Profile'),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),

        Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Change Password', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                const SizedBox(height: 14),
                TextField(controller: _currentPwCtrl, obscureText: true, decoration: const InputDecoration(labelText: 'Current Password')),
                const SizedBox(height: 12),
                TextField(controller: _newPwCtrl, obscureText: true, decoration: const InputDecoration(labelText: 'New Password (min 8 chars)')),
                const SizedBox(height: 12),
                TextField(controller: _confirmPwCtrl, obscureText: true, decoration: const InputDecoration(labelText: 'Confirm New Password')),
                const SizedBox(height: 14),
                OutlinedButton(
                  onPressed: _savingPw ? null : _savePassword,
                  child: Text(_savingPw ? 'Updating...' : 'Update Password'),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),

        Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Appearance', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                const SizedBox(height: 12),
                SegmentedButton<ThemeMode>(
                  segments: const [
                    ButtonSegment(value: ThemeMode.dark, icon: Icon(Icons.dark_mode_outlined), label: Text('Dark (Default)')),
                    ButtonSegment(value: ThemeMode.light, icon: Icon(Icons.light_mode_outlined), label: Text('Light')),
                  ],
                  selected: {themeProv.themeMode},
                  onSelectionChanged: (set) => themeProv.setThemeMode(set.first),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),

        Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Icon(Icons.verified_user_outlined, color: AppColors.cyan, size: 18),
                    const SizedBox(width: 8),
                    Text('Backend Status', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                  ],
                ),
                const SizedBox(height: 12),
                if (_health == null)
                  Text('Backend status unavailable.', style: Theme.of(context).textTheme.bodySmall)
                else ...[
                  Text('Status: ${_health!['status']}'),
                  Text('Database: ${_health!['database']} (${_health!['dialect']})'),
                  Text('pgvector: ${_health!['pgvector_enabled'] == true ? 'Enabled' : 'Not enabled (Phase 5)'}'),
                  Text('Phase: ${_health!['phase']}'),
                ],
              ],
            ),
          ),
        ),
      ],
    );
  }
}
