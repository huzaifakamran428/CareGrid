import 'package:caregrid_mobile/core/widgets/header_surface.dart';
import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:file_picker/file_picker.dart';
import 'package:caregrid_mobile/core/widgets/caregrid_brand.dart';
import 'package:caregrid_mobile/core/widgets/caregrid_motion.dart';
import 'package:caregrid_mobile/app/theme/brand_tokens.dart';

import 'package:caregrid_mobile/core/network/mobile_api.dart';

String workspaceLabel(String role) => switch (role) {
  'ngo-admin' => 'AI Agents',
  'pharmacy' => 'Prescription OCR',
  _ => 'Unavailable',
};

class StudioLink extends StatelessWidget {
  const StudioLink({super.key, required this.api, required this.role});
  final MobileApi api;
  final String role;
  @override
  Widget build(BuildContext context) => CarePress(
    child: FilledButton.icon(
      icon: const Icon(Icons.auto_awesome_rounded, color: CareGridPalette.gold),
      label: Text(workspaceLabel(role)),
      onPressed: () => Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => AiStudio(api: api, role: role),
        ),
      ),
    ),
  );
}

class AiStudio extends StatefulWidget {
  const AiStudio({super.key, required this.api, required this.role, this.openPortal});
  final MobileApi api;
  final String role;
  final Future<bool> Function(Uri)? openPortal;
  @override
  State<AiStudio> createState() => _AiStudioState();
}

class _AiStudioState extends State<AiStudio> {
  List<int> get allowed => switch (widget.role) {
    'ngo-admin' => [0, 1, 2, 4],
    'pharmacy' => [3],
    _ => [],
  };
  @override
  void initState() {
    super.initState();
    if (allowed.isNotEmpty) tab = allowed.first;
  }

  static const names = [
    'Fundraising Agent',
    'Verification AI',
    'Resource Allocation',
    'Prescription OCR',
    'Ask CareGrid',
  ];
  static const titles = [
    'Choose a task',
    'Review an application',
    'Plan fair assistance',
    'Prescription reader',
    'Platform assistant',
  ];
  static const icons = [
    Icons.campaign_outlined,
    Icons.verified_user_outlined,
    Icons.bar_chart_rounded,
    Icons.document_scanner_outlined,
    Icons.forum_outlined,
  ];
  int tab = 0, budget = 60;
  bool resolved = false, closed = false, scan = false;
  String plan = '';
  PlatformFile? file;
  final notes = TextEditingController(), query = TextEditingController();
  final history = <String>[], answers = <String>[];
  @override
  void dispose() {
    notes.dispose();
    query.dispose();
    super.dispose();
  }

  String stamp() => TimeOfDay.now().format(context);
  void alert(String text) =>
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  Widget box(String text, {bool warning = false}) => Container(
    decoration: BoxDecoration(
      color: warning ? CareGridPalette.goldTint : CareGridPalette.paleMint,
      borderRadius: BorderRadius.circular(14),
    ),
    padding: const EdgeInsets.all(15),
    child: Text(
      text,
      style: TextStyle(
        height: 1.5,
        color: warning ? CareGridPalette.goldDeep : CareGridPalette.ink,
      ),
    ),
  );
  Widget title(String t) =>
      Text(t, style: Theme.of(context).textTheme.titleLarge);
  Widget options(List<Widget> items) =>
      Wrap(spacing: 8, runSpacing: 6, children: items);
  Widget action(String label, VoidCallback? fn) => CarePress(
    child: FilledButton(
      onPressed: fn,
      child: Text(label, textAlign: TextAlign.center),
    ),
  );
  Widget meter(double target) => TweenAnimationBuilder<double>(
    tween: Tween(begin: 0.0, end: target),
    duration: MediaQuery.disableAnimationsOf(context)
        ? Duration.zero
        : const Duration(milliseconds: 600),
    curve: Curves.easeOutCubic,
    builder: (_, v, c) => LinearProgressIndicator(
      value: v,
      minHeight: 9,
      borderRadius: BorderRadius.circular(12),
      backgroundColor: CareGridPalette.paleMint,
    ),
  );
  List<Widget> agentMenu() => [
    if (widget.role == 'ngo-admin')
      ListTile(
        contentPadding: EdgeInsets.zero,
        leading: const CircleAvatar(
          backgroundColor: CareGridPalette.paleMint,
          child: Icon(Icons.link, color: CareGridPalette.primaryDeep),
        ),
        title: const Text(
          'Social media connections',
          style: TextStyle(fontWeight: FontWeight.w800),
        ),
        subtitle: const Text('Manage linked Pages, approvals and activity'),
        trailing: const Icon(Icons.open_in_new),
        onTap: () => openFundraising(social: true),
      ),
    for (final i in allowed)
      ListTile(
        contentPadding: EdgeInsets.zero,
        leading: CircleAvatar(
          backgroundColor: CareGridPalette.paleMint,
          child: Icon(icons[i], color: CareGridPalette.primaryDeep),
        ),
        title: Text(
          names[i],
          style: const TextStyle(fontWeight: FontWeight.w800),
        ),
        subtitle: Text(
          i == 0 ? 'Review funding needs and bilingual appeals' : titles[i],
        ),
        trailing: const Icon(Icons.chevron_right),
        onTap: () => choose(i),
      ),
  ];
  Future<void> openFundraising({bool social = false}) async {
    try {
      final uri = widget.api.portalUri('/fundraising/');
      final target = social ? uri.replace(queryParameters: {'tab': 'social'}) : uri;
      final opened = await (widget.openPortal?.call(target) ??
          launchUrl(target, mode: LaunchMode.externalApplication));
      if (!opened && mounted) alert('Unable to open the CareGrid portal');
    } catch (_) {
      if (mounted) alert('Unable to open the CareGrid portal');
    }
  }

  Future<void> choose(int i) async {
    if (!allowed.contains(i)) return;
    if (i == 0) {
      await openFundraising();
      return;
    }
    setState(() => tab = i);
  }

  void review(String decision) {
    if (notes.text.trim().isEmpty) {
      alert('Add a reviewer note first');
      return;
    }
    setState(() {
      history.insert(
        0,
        '${stamp()} · Reviewer · $decision\n${notes.text.trim()}',
      );
      notes.clear();
      closed = decision != 'Request evidence';
    });
  }

  List<Widget> verify() => [
    title('Application review'),
    box('Identity · 98% match\nID and application both end in 4182.'),
    box(
      'PKR 18,000 declared vs 21,000 on payslip. Missing second page and cropped stamp.',
      warning: true,
    ),
    box(
      'Potential duplicate · 72% similarity\nShared phone, different names. A flag does not prove fraud.',
      warning: true,
    ),
    if (!resolved && !closed)
      action(
        'Compare follow-up evidence',
        () => setState(() => resolved = true),
      ),
    if (resolved)
      box(
        'Original stamp visible. Separate household verified. Page two shows a one-time PKR 3,000 bonus.',
      ),
    if (!closed) ...[
      TextField(
        controller: notes,
        maxLength: 200,
        decoration: const InputDecoration(labelText: 'Reviewer note'),
      ),
      options([
        for (final d in ['Approve', 'Request evidence', 'Decline'])
          action(d, d == 'Approve' && !resolved ? null : () => review(d)),
      ]),
    ],
    title('Decision history'),
    if (history.isEmpty) const Text('Awaiting a human decision.'),
    for (final item in history) box(item),
  ];
  List<Widget> allocate() {
    final free = budget - 20,
        a = free.clamp(0, 30),
        b = (free - a).clamp(0, 25),
        gap = 55 - a - b;
    return [
      title('PKR $free,000 free'),
      const Text('Total budget • PKR 20,000 protected commitments'),
      options([
        for (final n in [40, 60, 75])
          ChoiceChip(
            label: Text('${n}k'),
            selected: budget == n,
            onSelected: (_) => setState(() {
              budget = n;
              plan = '';
            }),
          ),
      ]),
      box(
        '01 · Medicine · ${a}k / 30k\nUrgent medicine · 5 dependants · Low verified income · No recent aid',
      ),
      meter(a / 30),
      box(
        '02 · Lab support · ${b}k / 25k\nLab support · 2 dependants · Prior aid this month',
      ),
      meter(b / 25),
      const Text('Third request excluded pending verification.'),
      title('Fairness review'),
      Text(
        'Healthcare earmark respected. Urgent need first. ${b == 0 ? "Escalate uncovered case Lab support." : "Both households receive assistance."}',
      ),
      box(
        gap == 0
            ? 'Full coverage'
            : 'PKR $gap,000 short. Recommend a separate appeal.',
        warning: gap > 0,
      ),
      action(
        plan.isEmpty ? 'Approve plan' : 'Reviewer approved • $plan',
        plan.isEmpty ? () => setState(() => plan = stamp()) : null,
      ),
    ];
  }

  Future<void> pick() async {
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['png', 'jpg', 'jpeg', 'pdf'],
        withData: true,
      );
      if (result == null || !mounted) return;
      final f = result.files.single;
      if (f.size > 5242880 || f.bytes == null) {
        alert('Choose a readable file up to 5 MB.');
        return;
      }
      setState(() {
        file = f;
        scan = false;
      });
    } catch (_) {
      if (mounted) alert('File unavailable. Try a different sample.');
    }
  }

  Future<void> save() async {
    try {
      await FilePicker.platform.saveFile(
        fileName: file!.name,
        bytes: file!.bytes,
      );
    } catch (_) {
      if (mounted) alert('Saving is unavailable on this device.');
    }
  }

  List<Widget> prescription() => [
    title(file?.name ?? 'Sample RX-105'),
    const Text('Fictional PNG, JPEG or PDF • Up to 5 MB'),
    if (file != null && file!.extension?.toLowerCase() != 'pdf')
      Image.memory(
        file!.bytes!,
        height: 180,
        cacheWidth: 640,
        errorBuilder: (_, __, ___) => const Text('Preview unavailable'),
      ),
    options([
      action(file == null ? 'Choose file' : 'Replace', pick),
      if (file != null)
        action(
          'Remove',
          () => setState(() {
            file = null;
            scan = false;
          }),
        ),
    ]),
    action('Show sample OCR', () => setState(() => scan = true)),
    if (scan)
      box(
        'RX-105 · Demo Clinic\nMedicine A · 96% confidence\nQuantity unclear. Pharmacy review required.',
      ),
    const Text('Fixed sample unrelated to the chosen file. No medical advice.'),
    if (file != null) action('Save local copy', save),
  ];
  void ask(String text) {
    final q = text.trim();
    if (q.isEmpty) return;
    bool has(String pattern) =>
        RegExp(pattern, caseSensitive: false).hasMatch(q);
    final a = has('dose|diagnos|treat|symptom|should i take')
        ? 'Ask a qualified healthcare professional.'
        : has('prescription|pharmacy|upload')
        ? 'Select a prescription, review it and replace or remove it if needed.\nCareGrid · Prescription guide'
        : has('donat|sponsor')
        ? 'Check the verified gap and use the approved donation channel.\nCareGrid · Donations guide'
        : has('verif|eligib')
        ? 'NGO staff compare your application and evidence before a human decision.\nCareGrid · Application review'
        : 'No matching source. Ask your NGO for help.';
    setState(() {
      answers.insert(0, '$q\n\n$a');
      query.clear();
    });
  }

  List<Widget> chat() => [
    const Text('Sample answers from CareGrid v2. No medical advice.'),
    options([
      for (final q in ['Prescription', 'Verification', 'Donations'])
        ActionChip(label: Text(q), onPressed: () => ask(q)),
    ]),
    TextField(
      controller: query,
      maxLength: 180,
      onSubmitted: ask,
      decoration: InputDecoration(
        labelText: 'Your question',
        suffixIcon: IconButton(
          tooltip: 'Send',
          onPressed: () => ask(query.text),
          icon: const Icon(Icons.send_rounded),
        ),
      ),
    ),
    for (final item in answers) box(item),
  ];
  @override
  Widget build(BuildContext context) {
    if (!allowed.contains(tab))
      return const Scaffold(body: Center(child: Text("Access restricted")));
    final parts = [agentMenu, verify, allocate, prescription, chat][tab]();
    return Scaffold(
      appBar: AppBar(
        flexibleSpace: const HeaderSurface(),
        leading: tab != 0 && widget.role == 'ngo-admin'
            ? BackButton(onPressed: () => setState(() => tab = 0))
            : null,
        title: CareGridPageTitle(workspaceLabel(widget.role)),
      ),
      body: CareBackdrop(
        child: SafeArea(
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 720),
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  RepaintBoundary(
                    child: Container(
                      padding: const EdgeInsets.all(22),
                      decoration: BoxDecoration(
                        gradient: CareGridPalette.headerGradient,
                        borderRadius: BorderRadius.circular(24),
                      ),
                      child: CareHalo(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            CareEntry(
                              key: ValueKey(tab),
                              child: Text(
                                titles[tab],
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontSize: 24,
                                  fontWeight: FontWeight.w800,
                                ),
                              ),
                            ),
                            const SizedBox(height: 8),
                            const Text(
                              'Fictional records only. Changes stay on this screen.',
                              style: TextStyle(color: Color(0xffdef8ed)),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 12),
                  if (tab != 0 && allowed.length > 1)
                    options([
                      for (final i in allowed)
                        ChoiceChip(
                          avatar: Icon(icons[i], size: 17),
                          showCheckmark: false,
                          label: Text(names[i]),
                          selected: i == tab,
                          onSelected: (_) => choose(i),
                        ),
                    ]),
                  const SizedBox(height: 12),
                  CareEntry(
                    key: ValueKey('body$tab'),
                    child: Card(
                      color: Colors.white,
                      elevation: 0,
                      child: Padding(
                        padding: const EdgeInsets.all(18),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            for (int i = 0; i < parts.length; i++)
                              Padding(
                                padding: const EdgeInsets.only(bottom: 14),
                                child: parts[i],
                              ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
