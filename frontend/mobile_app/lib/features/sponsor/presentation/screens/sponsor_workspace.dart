import 'package:flutter/material.dart';
import '../../../auth/domain/entities/portal_user.dart';
import 'Sponser.dart' as donation;

class SponsorWorkspace extends StatelessWidget {
  final PortalUser user;
  final VoidCallback onSignOut;
  const SponsorWorkspace(
      {super.key, required this.user, required this.onSignOut});
  @override
  Widget build(BuildContext context) => donation.SponsorSession(
        onSignOut: onSignOut,
        child: Navigator(
            onGenerateRoute: (_) => MaterialPageRoute(
                builder: (_) => const donation.DonateNgoSelectionScreen())),
      );
}
