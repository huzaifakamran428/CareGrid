import 'package:flutter/material.dart';
import 'caregrid_motion.dart';
import 'caregrid_brand.dart';

class PublicHelp extends StatelessWidget {
  const PublicHelp({super.key});
  @override
  Widget build(BuildContext context) => CareEntry(
      step: 4,
      child: FloatingActionButton(
          tooltip: 'Ask CareGrid',
          shape: const CircleBorder(),
          onPressed: () => showModalBottomSheet<void>(
              context: context,
              useSafeArea: true,
              isScrollControlled: true,
              builder: (_) => const _Guide()),
          child: const Icon(Icons.forum_rounded)));
}

class _Guide extends StatefulWidget {
  const _Guide();
  @override
  State<_Guide> createState() => _GuideState();
}

class _GuideState extends State<_Guide> {
  final field = TextEditingController();
  final messages = <String>[];
  @override
  void dispose() {
    field.dispose();
    super.dispose();
  }

  void ask(String q) {
    if (q.trim().isEmpty) return;
    bool has(String exp) => RegExp(exp, caseSensitive: false).hasMatch(q);
    final a = has('dose|pain|treat|diagnos')
        ? 'Ask a qualified healthcare professional.'
        : has('sponsor|donat')
            ? 'Choose Sponsor under Account type in the sign-up form, choose your NGO and provide the requested document. Verify your email at sign-in.'
            : has('food|meal')
                ? 'Ask your NGO about available meals, portions and pickup times.'
                : has('prescription|lab|medicine')
                    ? 'Use your beneficiary account to share a prescription or choose a lab test. Check your subsidy before booking.'
                    : has('eligib|register|beneficiar')
                        ? 'Choose Beneficiary and your NGO. Submit identity, photo and utility documents for review.'
                        : 'I could not match that topic. Please contact your NGO.';
    setState(() {
      messages.insert(0, '$q\n\n$a');
      field.clear();
    });
  }

  @override
  Widget build(BuildContext context) => Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(context).bottom),
      child: SafeArea(
          child: SizedBox(
              height: MediaQuery.sizeOf(context).height * .66,
              child: CareBackdrop(
                  child: ListView(padding: const EdgeInsets.all(18), children: [
                Row(children: [
                  const Expanded(child: CareGridPageTitle('Ask CareGrid')),
                  IconButton(
                      onPressed: () => Navigator.pop(context),
                      icon: const Icon(Icons.close))
                ]),
                const Text(
                    'Guided AI preview · Please keep personal details private.'),
                Wrap(spacing: 6, children: [
                  for (final q in [
                    'Sponsor',
                    'Eligibility',
                    'Prescription',
                    'Food'
                  ])
                    ActionChip(label: Text(q), onPressed: () => ask(q))
                ]),
                TextField(
                    controller: field,
                    maxLength: 180,
                    onSubmitted: ask,
                    decoration: InputDecoration(
                        labelText: 'Ask about CareGrid',
                        suffixIcon: IconButton(
                            onPressed: () => ask(field.text),
                            icon: const Icon(Icons.send_rounded)))),
                for (int i = 0; i < messages.length; i++)
                  CareEntry(
                      key: ValueKey(messages.length - i),
                      child: Card(
                          child: Padding(
                              padding: const EdgeInsets.all(14),
                              child: Text(messages[i]))))
              ])))));
}
