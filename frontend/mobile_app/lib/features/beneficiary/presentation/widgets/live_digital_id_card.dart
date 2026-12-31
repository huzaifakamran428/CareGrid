import 'package:flutter/material.dart';

import '../../../../app/theme/brand_tokens.dart';
import 'live_components.dart';

/// Compact, server-backed identity and subsidy pass. Do not render profile
/// documents, CNIC, address or assessment reasons on a shareable card.
class LiveDigitalIdCard extends StatelessWidget {
  const LiveDigitalIdCard({
    super.key,
    required this.card,
    required this.profile,
  });

  final Data card, profile;

  String _value(String key, [String fallback = 'Not recorded']) =>
      card[key]?.toString().trim().isNotEmpty == true
          ? card[key].toString()
          : fallback;

  String _title(String value) {
    final words = value.replaceAll('_', ' ');
    return words.isEmpty ? 'Unavailable' : words[0].toUpperCase() + words.substring(1);
  }

  Widget _rate(String label, IconData icon, String value) => Expanded(
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 6),
          decoration: BoxDecoration(
            color: CareGridPalette.paleMint,
            border: Border.all(color: CareGridPalette.mintBorder),
            borderRadius: BorderRadius.circular(10),
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(children: [
                Icon(icon, size: 14, color: CareGridPalette.primaryDeep),
                const SizedBox(width: 4),
                Flexible(
                  child: Text(label,
                      style: const TextStyle(
                          fontSize: 10, height: 1.15, fontWeight: FontWeight.w700)),
                ),
              ]),
              const SizedBox(height: 2),
              Text(value,
                  style: const TextStyle(
                      fontSize: 20, height: 1.1,
                      fontWeight: FontWeight.w800,
                      color: CareGridPalette.primaryDeep)),
            ],
          ),
        ),
      );

  @override
  Widget build(BuildContext context) {
    final cardStatus = _value('status', 'unavailable');
    final active = cardStatus == 'active';
    final subsidy = card['subsidy'] as Data?;
    // Older servers expose welfare on the profile. Never use it when the
    // server explicitly reports missing subsidy data in the live card.
    final welfare = card.containsKey('subsidy')
        ? subsidy
        : (profile['dashboard'] as Data?)?['welfare'] as Data?;
    final status = subsidy?['status']?.toString() ??
        (welfare == null ? 'unavailable' : 'reported');
    String percentage(String key) {
      if (welfare == null || status == 'unassigned') return '—';
      final number = num.tryParse('${welfare[key]}');
      if (number == null) return '—';
      if (!active || (status != 'active' && status != 'reported')) return '0%';
      return '${number == number.roundToDouble() ? number.toInt() : number}%';
    }
    final name = _value('full_name', profile['full_name']?.toString() ?? 'Beneficiary');
    final issuer = _value('ngo_name', profile['ngo_name']?.toString() ?? 'Your NGO');
    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 420),
        child: Container(
          key: const ValueKey('live-compact-digital-id'),
          clipBehavior: Clip.antiAlias,
          decoration: BoxDecoration(
            color: const Color(0xfff7fcf9),
            borderRadius: BorderRadius.circular(16),
            border: Border.all(color: CareGridPalette.mintBorder),
            boxShadow: const [CareGridLayout.cardShadow],
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                decoration: const BoxDecoration(
                  gradient: CareGridPalette.headerGradient,
                ),
                padding: const EdgeInsets.fromLTRB(11, 8, 11, 8),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(children: [
                      Container(
                        width: 30,
                        height: 30,
                        padding: const EdgeInsets.all(3),
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Image.asset('assets/images/caregrid_logo.png'),
                      ),
                      const SizedBox(width: 7),
                      const Expanded(
                        child: Text('CareGrid',
                            style: TextStyle(color: Colors.white, fontSize: 15,
                                height: 1.1, fontWeight: FontWeight.w800)),
                      ),
                      const SizedBox(width: 5),
                      Flexible(
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
                          decoration: BoxDecoration(
                            color: Colors.white.withValues(alpha: .16),
                            borderRadius: BorderRadius.circular(20),
                          ),
                          child: Text(active ? 'ACTIVE' :
                              'Status: ${cardStatus.replaceAll('_', ' ').toUpperCase()}',
                              style: const TextStyle(color: Colors.white,
                                  fontSize: 10, height: 1.1, fontWeight: FontWeight.w700)),
                        ),
                      ),
                    ]),
                    const SizedBox(height: 5),
                    Text(issuer,
                        style: const TextStyle(color: Colors.white,
                            fontSize: 12, height: 1.15, fontWeight: FontWeight.w700)),
                  ],
                ),
              ),
              Container(height: 3, color: CareGridPalette.gold),
              Padding(
                padding: const EdgeInsets.fromLTRB(10, 9, 10, 7),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 47,
                          height: 55,
                          decoration: BoxDecoration(
                            color: CareGridPalette.paleMint,
                            border: Border.all(color: CareGridPalette.mintBorder),
                            borderRadius: BorderRadius.circular(10),
                          ),
                          child: const Icon(Icons.person_outline,
                              color: CareGridPalette.primary, size: 32),
                        ),
                        const SizedBox(width: 10),
                        Expanded(child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(name, style: const TextStyle(
                                fontSize: 14, height: 1.12, fontWeight: FontWeight.w800)),
                            if (active) ...[
                              const Text('Digital ID', style: TextStyle(
                                  fontSize: 10, color: CareGridPalette.secondaryText)),
                              Text(_value('digital_id'), style: const TextStyle(
                                  fontSize: 12, fontWeight: FontWeight.w700)),
                            ] else
                              const Text('ID unavailable for services',
                                  style: TextStyle(fontSize: 11, color: CareGridPalette.danger)),
                          ],
                        )),
                      ],
                    ),
                    const SizedBox(height: 8),
                    Row(children: [
                      _rate('Medicine subsidy', Icons.medication_outlined,
                          percentage('medicine_percent')),
                      const SizedBox(width: 7),
                      _rate('Laboratory subsidy', Icons.science_outlined,
                          percentage('lab_percent')),
                    ]),
                    const SizedBox(height: 7),
                    Wrap(spacing: 8, runSpacing: 3, children: [
                      Text('Subsidy status: ${_title(status)}',
                          style: const TextStyle(fontSize: 11, height: 1.12, fontWeight: FontWeight.w700)),
                      if (welfare != null)
                        Text('Monthly limit: ${money(subsidy?['monthly_limit'] ?? welfare['limit'])}',
                            style: const TextStyle(fontSize: 11)),
                    ]),
                    if (subsidy?['effective_from'] != null)
                      Padding(
                        padding: const EdgeInsets.only(top: 3),
                        child: Text(
                          'Rate validity: ${dateText(subsidy?['effective_from'])} — ${subsidy?['valid_through'] == null ? 'No fixed end date' : dateText(subsidy?['valid_through'])}',
                          style: const TextStyle(fontSize: 10, color: CareGridPalette.secondaryText),
                        ),
                      ),
                  ],
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                color: CareGridPalette.paleMint,
                child: Wrap(
                  alignment: WrapAlignment.spaceBetween,
                  spacing: 8,
                  runSpacing: 4,
                  children: [
                    Text('Issued: ${dateText(card['issued_at'])}',
                        style: const TextStyle(fontSize: 10)),
                    Text('Expires: ${dateText(card['expires_at'])}',
                        style: const TextStyle(fontSize: 10)),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
