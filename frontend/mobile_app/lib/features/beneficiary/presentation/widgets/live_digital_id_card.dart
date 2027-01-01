import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../../../app/theme/brand_tokens.dart';
import 'live_components.dart';

/// Compact, server-backed identity and subsidy pass. Do not render profile
/// documents, CNIC, address or assessment reasons on a shareable card.
class LiveDigitalIdCard extends StatelessWidget {
  const LiveDigitalIdCard({
    super.key,
    required this.card,
    required this.profile,
    this.photo,
  });

  final Data card, profile;
  final Uint8List? photo;

  String _value(String key, [String fallback = 'Not recorded']) =>
      card[key]?.toString().trim().isNotEmpty == true
          ? card[key].toString()
          : fallback;

  String _title(String value) {
    final words = value.replaceAll('_', ' ');
    return words.isEmpty ? 'Unavailable' : words[0].toUpperCase() + words.substring(1);
  }

  String _pakistanDate(dynamic value) {
    final date = DateTime.tryParse('$value');
    if (date == null) return 'Not recorded';
    final local = date.isUtc ? date.add(const Duration(hours: 5)) : date;
    return DateFormat('d MMM y', 'en_US').format(local);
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
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(9),
                            child: _CardPortrait(photo: active ? photo : null),
                          ),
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
                    if (status != 'active' &&
                        subsidy?['inactive_reason']?.toString().isNotEmpty == true)
                      Padding(
                        padding: const EdgeInsets.only(top: 4),
                        child: Text(subsidy!['inactive_reason'].toString(),
                            style: const TextStyle(fontSize: 10,
                                color: CareGridPalette.secondaryText)),
                      ),
                    if (subsidy?['effective_from'] != null)
                      Padding(
                        padding: const EdgeInsets.only(top: 3),
                        child: Text(
                          'Rate validity: ${_pakistanDate(subsidy?['effective_from'])} — ${subsidy?['valid_through'] == null ? 'No fixed end date' : _pakistanDate(subsidy?['valid_through'])}',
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


// The thumbnail is held only for the live card. Evict decoded images when
// replaced, blocked or signed out rather than leaving them in the image cache.
class _CardPortrait extends StatefulWidget {
  const _CardPortrait({required this.photo});
  final Uint8List? photo;

  @override
  State<_CardPortrait> createState() => _CardPortraitState();
}

class _CardPortraitState extends State<_CardPortrait> {
  static const _fallback = Icon(
    Icons.person_outline,
    key: ValueKey('digital-id-photo-fallback'),
    color: CareGridPalette.primary,
    size: 32,
  );

  @override
  void didUpdateWidget(covariant _CardPortrait oldWidget) {
    super.didUpdateWidget(oldWidget);
    final previous = oldWidget.photo;
    if (previous != null && !identical(previous, widget.photo)) {
      MemoryImage(previous).evict();
    }
  }

  @override
  void dispose() {
    final photo = widget.photo;
    if (photo != null) MemoryImage(photo).evict();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final photo = widget.photo;
    if (photo == null || photo.isEmpty) return _fallback;
    return Image(
      key: const ValueKey('digital-id-photo'),
      image: MemoryImage(photo),
      fit: BoxFit.cover,
      width: double.infinity,
      height: double.infinity,
      semanticLabel: 'Beneficiary photograph',
      errorBuilder: (context, error, stackTrace) => _fallback,
    );
  }
}
