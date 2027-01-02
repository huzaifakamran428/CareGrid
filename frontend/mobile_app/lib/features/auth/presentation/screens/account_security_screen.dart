import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../../../app/theme/brand_tokens.dart';
import '../../../../core/network/mobile_api.dart';
import '../../../../core/widgets/caregrid_brand.dart';

/// The server's security-only browser session requires fresh verification.
/// No session token, password or one-time code is transferred to the browser.
class AccountSecurityScreen extends StatelessWidget {
  const AccountSecurityScreen({super.key, required this.api});

  final MobileApi api;

  Future<void> _openPreferences(BuildContext context) async {
    try {
      final url = api.portalUri('/account/security/');
      if (await launchUrl(url, mode: LaunchMode.externalApplication)) return;
    } catch (_) {
      // The system browser or configured CareGrid host may be unavailable.
    }
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
        content: Text('Could not open CareGrid security settings. Please try again.'),
      ));
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const CareGridPageTitle('Security Preferences')),
    body: ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Text('Account security', style: Theme.of(context).textTheme.headlineMedium),
        const SizedBox(height: 8),
        const Text('Manage your sign-in methods and verified email.'),
        const SizedBox(height: 16),
        const Card(
          elevation: 0,
          child: Column(children: [
            ListTile(
              leading: Icon(Icons.mark_email_read_outlined, color: CareGridPalette.primary),
              title: Text('Verified email'),
              subtitle: Text('Verify or update your registered email address.'),
            ),
            Divider(height: 1),
            ListTile(
              leading: Icon(Icons.verified_user_outlined, color: CareGridPalette.primary),
              title: Text('Two-step verification'),
              subtitle: Text('Choose email verification or Google Authenticator.'),
            ),
            Divider(height: 1),
            ListTile(
              leading: Icon(Icons.key_outlined, color: CareGridPalette.primary),
              title: Text('Authenticator recovery'),
              subtitle: Text('Set up an authenticator and save its recovery codes securely.'),
            ),
            Divider(height: 1),
            ListTile(
              leading: Image(image: AssetImage('assets/images/google-g-logo.png'), width: 24, height: 24),
              title: Text('Google Sign-In'),
              subtitle: Text('Link or disconnect your Google account when available.'),
            ),
          ]),
        ),
        const SizedBox(height: 16),
        FilledButton.icon(
          key: const Key('open-security-preferences'),
          onPressed: () => _openPreferences(context),
          icon: const Icon(Icons.lock_outline),
          label: const Text('Open secure settings'),
        ),
        const SizedBox(height: 8),
        const Text(
          'Settings open in your browser. Sign in if prompted, then verify your password and current second factor before changing anything.',
          style: TextStyle(color: CareGridPalette.secondaryText),
        ),
      ],
    ),
  );
}
