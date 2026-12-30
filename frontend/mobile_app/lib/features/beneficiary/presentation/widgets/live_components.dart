import 'package:caregrid_mobile/core/widgets/caregrid_motion.dart';
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../../../../app/theme/brand_tokens.dart';

typedef Data = Map<String, dynamic>;
String money(dynamic amount) =>
    'Rs. ${NumberFormat('#,##0.##', 'en').format(num.tryParse('$amount') ?? 0)}';

String dateText(dynamic value, {bool time = false}) {
  final date = DateTime.tryParse('$value');
  if (date == null) return 'Not recorded';
  return DateFormat(time ? 'd MMM y · h:mm a' : 'd MMM y', 'en_US')
      .format(date.toLocal());
}

class Panel extends StatelessWidget {
  const Panel({super.key, required this.children, this.padding = 16});
  final List<Widget> children;
  final double padding;
  @override
  Widget build(BuildContext context) => CareEntry(child: Card(
      elevation: 0,
      color: Colors.white,
      shape: RoundedRectangleBorder(
          side: const BorderSide(color: CareGridPalette.line),
          borderRadius: BorderRadius.circular(16)),
      child: Padding(
          padding: EdgeInsets.all(padding),
          child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: children))));
}

class Tag extends StatelessWidget {
  const Tag(this.text, {super.key, this.gold = false});
  final String text;
  final bool gold;
  @override
  Widget build(BuildContext context) => Container(
      decoration: BoxDecoration(
          color: gold ? CareGridPalette.goldTint : CareGridPalette.paleMint,
          borderRadius: BorderRadius.circular(8)),
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
      child: Text(text,
          style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.w700,
              color: gold
                  ? CareGridPalette.goldDeep
                  : CareGridPalette.primaryDeep)));
}

class Choices extends StatelessWidget {
  const Choices(this.labels, this.selected, this.choose, {super.key});
  final List<String> labels;
  final String selected;
  final ValueChanged<String> choose;
  @override
  Widget build(BuildContext context) =>
      Wrap(spacing: 7, runSpacing: 4, children: [
        for (final s in labels)
          ChoiceChip(
              showCheckmark: false,
              selectedColor: CareGridPalette.primary,
              backgroundColor: Colors.white,
              labelStyle: TextStyle(
                  color: selected == s ? Colors.white : CareGridPalette.ink,
                  fontWeight: FontWeight.w700,
                  fontSize: 12),
              label: Text(s),
              selected: selected == s,
              onSelected: (_) => choose(s))
      ]);
}

class ActionTile extends StatelessWidget {
  const ActionTile(this.icon, this.title, this.subtitle, this.onTap,
      {super.key});
  final IconData icon;
  final String title, subtitle;
  final VoidCallback onTap;
  @override
  Widget build(BuildContext context) => CarePress(child: Material(
      color: Colors.white,
      shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(15),
          side: const BorderSide(color: CareGridPalette.line)),
      child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(15),
          child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(children: [
                      Container(
                          padding: const EdgeInsets.all(8),
                          decoration: BoxDecoration(
                              borderRadius: BorderRadius.circular(10),
                              color: CareGridPalette.paleMint),
                          child: Icon(icon,
                              size: 21, color: CareGridPalette.primary)),
                      const Spacer(),
                      const Icon(Icons.arrow_forward_ios_rounded,
                          size: 13, color: CareGridPalette.secondaryText)
                    ]),
                    const SizedBox(height: 12),
                    Text(title,
                        style: const TextStyle(
                            fontWeight: FontWeight.w800, fontSize: 14)),
                    const SizedBox(height: 3),
                    Text(subtitle,
                        style: const TextStyle(
                            fontSize: 12, color: CareGridPalette.secondaryText))
                  ])))));
}
