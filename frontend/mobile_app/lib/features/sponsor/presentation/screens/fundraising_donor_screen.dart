import 'package:caregrid_mobile/core/widgets/delivery_route.dart';
import 'package:flutter/services.dart';
import 'package:intl/intl.dart' show NumberFormat;
import 'package:caregrid_mobile/core/widgets/header_surface.dart';
import 'package:flutter/material.dart';
import 'package:caregrid_mobile/core/widgets/caregrid_motion.dart';

/// Session-only fixture. Never sends data to the finance or messaging services.
class FundraisingLink extends StatelessWidget {
  const FundraisingLink({super.key, required this.donor});
  final bool donor;
  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 12),
    child: OutlinedButton.icon(
      icon: const Icon(Icons.auto_awesome),
      label: Text(donor ? 'Donor Guide' : 'Fundraising Agent'),
      onPressed: () => Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => FundraisingDonorScreen(donor: donor),
        ),
      ),
    ),
  );
}

class FundraisingDonorScreen extends StatefulWidget {
  const FundraisingDonorScreen({super.key, required this.donor});
  final bool donor;
  @override
  State<FundraisingDonorScreen> createState() => _FundraisingState();
}

class _FundraisingState extends State<FundraisingDonorScreen> {
  static const captions = [
    'Help close a PKR 50,000 food support gap. Explore ways to help in CareGrid.',
    'خوراک کے لیے پچاس ہزار روپے کی کمی پوری کرنے میں مدد کریں۔ تفصیل کیئر گرڈ میں دیکھیں۔',
  ];
  static const languages = ['English', 'Urdu'];
  static const destination = 'https://caregrid.example/donate/food';
  final question = TextEditingController();
  final available = TextEditingController(text: '100000');
  final requiredFunds = TextEditingController(text: '150000');
  int get shortfall =>
      ((int.tryParse(requiredFunds.text) ?? 0) -
              (int.tryParse(available.text) ?? 0))
          .clamp(0, 999999999)
          .toInt();
  bool get matchesPackage =>
      available.text == '100000' && requiredFunds.text == '150000';
  Widget amount(TextEditingController field, String label) => Padding(
    padding: const EdgeInsets.only(top: 12),
    child: TextField(
      controller: field,
      keyboardType: TextInputType.number,
      inputFormatters: [
        FilteringTextInputFormatter.digitsOnly,
        LengthLimitingTextInputFormatter(9),
      ],
      decoration: InputDecoration(labelText: label, prefixText: 'PKR '),
      onChanged: (_) => setState(() {
        budget = false;
        need = false;
      }),
    ),
  );

  final sent = <int>{};
  bool budget = false, need = false, confirmed = false, stopped = false;
  int step = 0, language = 0, replies = 0, escalations = 0;
  String answer = '';
  @override
  void dispose() {
    available.dispose();
    requiredFunds.dispose();
    question.dispose();
    super.dispose();
  }

  void ask(String message) {
    final text = message.trim().toLowerCase().replaceFirst(
      RegExp(r'[?؟.!]+$'),
      '',
    );
    if (text.isEmpty) return;
    setState(() {
      question.clear();
      if (['stop', 'unsubscribe', 'بند کریں'].contains(text)) stopped = true;
      if (stopped) {
        answer = 'Opted out · No reply';
      } else if ([
        'donate',
        'how can i donate',
        'عطیہ کیسے دیں',
      ].contains(text)) {
        replies++;
        answer = text.contains('عطیہ')
            ? 'نمونہ لنک، رقم نہ بھیجیں\n$destination'
            : 'Test destination only. Do not send money.\n$destination';
      } else if (['thanks', 'thank you', 'شکریہ'].contains(text)) {
        replies++;
        answer = text == 'شکریہ'
            ? 'آپ کا شکریہ'
            : 'Thank you for supporting the community.';
      } else {
        escalations++;
        answer = 'Escalated to NGO staff in this preview. No automated reply.';
      }
    });
  }

  Widget check(String label, bool value, ValueChanged<bool> update) =>
      CheckboxListTile(
        contentPadding: EdgeInsets.zero,
        title: Text(label),
        value: value,
        onChanged: (v) => setState(() => update(v ?? false)),
      );

  @override
  Widget build(BuildContext context) {
    final donor = widget.donor;
    final theme = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(
        flexibleSpace: const HeaderSurface(),
        title: Text(donor ? 'Donor Guide' : 'Fundraising Agent'),
      ),
      body: CareBackdrop(
        child: ListView(
          padding: const EdgeInsets.all(18),
          children: [
            Container(
              padding: const EdgeInsets.all(22),
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(24),
                gradient: const LinearGradient(
                  colors: [Color(0xff032e31), Color(0xff087866)],
                ),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const DeliveryRoute(inverse: true),
                  Text(
                    'FOOD SUPPORT',
                    style: TextStyle(
                      color: Color(0xffffda83),
                      fontWeight: FontWeight.w800,
                      letterSpacing: 1.4,
                    ),
                  ),
                  Text(
                    "PKR ${NumberFormat.decimalPattern('en_US').format(shortfall)}",
                    style: TextStyle(
                      fontSize: 32,
                      color: Colors.white,
                      fontWeight: FontWeight.w900,
                    ),
                  ),
                  Text(
                    'Fictional gap · December 2026\nNo live AI, publication or payments.',
                    style: TextStyle(color: Colors.white),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),
            CareEntry(
              key: ValueKey(step),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(18),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      if (!donor && step == 0) ...[
                        Text('Verify inputs', style: theme.titleLarge),
                        const Text('Evidence · Monthly finance record'),
                        amount(available, 'Authorized budget'),
                        amount(requiredFunds, 'Verified need'),
                        if (!matchesPackage)
                          Text(
                            shortfall == 0
                                ? 'No shortfall. A campaign is unnecessary.'
                                : 'The prepared captions use a budget of 100,000 and a need of 150,000.',
                          ),
                        check(
                          'I confirm the budget',
                          budget,
                          (v) => budget = v,
                        ),
                        check('I reviewed the evidence', need, (v) => need = v),
                        FilledButton(
                          onPressed: matchesPackage && budget && need
                              ? () => setState(() => step = 1)
                              : null,
                          child: const Text('Preview run 01'),
                        ),
                      ],
                      if (donor || step == 1) ...[
                        Text(
                          donor ? 'Sample appeal' : 'Run 01 · Review caption',
                          style: theme.titleLarge,
                        ),
                        const SizedBox(height: 12),
                        Wrap(
                          spacing: 8,
                          children: [
                            for (var i = 0; i < 2; i++)
                              ChoiceChip(
                                label: Text(languages[i]),
                                selected: language == i,
                                onSelected: (_) => setState(() {
                                  language = i;
                                  confirmed = false;
                                }),
                              ),
                          ],
                        ),
                        Padding(
                          padding: const EdgeInsets.symmetric(vertical: 16),
                          child: CareEntry(
                            key: ValueKey(language),
                            child: Text(
                              captions[language],
                              style: theme.titleMedium,
                              textDirection: language == 1
                                  ? TextDirection.rtl
                                  : TextDirection.ltr,
                            ),
                          ),
                        ),
                        if (!donor) ...[
                          const Text(
                            'CareGrid Test Page · Sandbox · Now\n$destination\nFull MP4 and subtitle review is available in the web portal.',
                          ),
                          if (!sent.contains(language)) ...[
                            check(
                              'Approve this sample caption for local simulation',
                              confirmed,
                              (v) => confirmed = v,
                            ),
                            FilledButton(
                              onPressed: confirmed
                                  ? () => setState(() {
                                      sent.add(language);
                                      confirmed = false;
                                    })
                                  : null,
                              child: const Text('Simulate publication'),
                            ),
                          ] else ...[
                            Text(
                              'Simulated · sandbox:facebook:${101 + language}',
                            ),
                            FilledButton(
                              onPressed: () => setState(() => step = 2),
                              child: const Text('Test viewer replies'),
                            ),
                          ],
                        ],
                      ],
                      if (donor || step == 2) ...[
                        const Divider(),
                        Text('Donor assistance', style: theme.titleLarge),
                        const Text(
                          'Use fictional details. Send STOP to opt out.',
                        ),
                        TextButton(
                          onPressed: () => ask('How can I donate?'),
                          child: const Text('How can I donate?'),
                        ),
                        TextButton(
                          onPressed: () => ask('عطیہ کیسے دیں؟'),
                          child: const Text('عطیہ کیسے دیں؟'),
                        ),
                        TextField(
                          controller: question,
                          maxLength: 220,
                          onSubmitted: ask,
                          decoration: InputDecoration(
                            labelText: 'Ask a question',
                            suffixIcon: IconButton(
                              tooltip: 'Preview reply',
                              icon: const Icon(Icons.send_outlined),
                              onPressed: () => ask(question.text),
                            ),
                          ),
                        ),
                        Semantics(liveRegion: true, child: Text(answer)),
                        if (!donor) ...[
                          const Divider(),
                          Text('Session results', style: theme.titleMedium),
                          Text(
                            '${sent.length} simulated · $replies replies · $escalations escalated',
                          ),
                          Text(
                            escalations > 0
                                ? 'Review unknown questions with staff.'
                                : 'Review replies before expanding the campaign.',
                          ),
                          TextButton(
                            onPressed: () => setState(() => step = 1),
                            child: const Text('Back to drafts'),
                          ),
                        ],
                      ],
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
