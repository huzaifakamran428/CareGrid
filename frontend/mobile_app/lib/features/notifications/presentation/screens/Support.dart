// CareGrid - Support & Alerts Module (single file)
// Home: Activity Notifications -> Registration Decision / Complaints / Feedback



import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

void main() {
  runApp(const CareGridSupportApp());
}

// ============================================================================
// THEME
// ============================================================================
const Color kGreen = Color(0xFF155E42);
const Color kDarkGreen = Color(0xFF0E4D37);
const Color kMint = Color(0xFFECFDF5);
const Color kMintBorder = Color(0xFFA7F3D0);
const Color kAmber = Color(0xFFF59E0B);
const Color kAmberBg = Color(0xFFFFFBEB);
const Color kAmberText = Color(0xFF92400E);
const Color kRed = Color(0xFFDC2626);
const Color kInk = Color(0xFF111827);
const Color kText = Color(0xFF374151);
const Color kMuted = Color(0xFF6B7280);
const Color kBorder = Color(0xFFD1DDD6);
const Color kSurface = Color(0xFFF8FAFC);

const TextStyle kLabelStyle = TextStyle(
  fontSize: 11,
  fontWeight: FontWeight.bold,
  color: kText,
  letterSpacing: 0.5,
);

class CareGridSupportApp extends StatelessWidget {
  const CareGridSupportApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'CareGrid',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: kGreen),
        useMaterial3: true,
        fontFamily: 'Roboto',
      ),
      home: const ActivityNotificationsScreen(),
    );
  }
}

// ============================================================================
// BENEFICIARY SAMPLE DATA
// ============================================================================
const String kApplicantName = 'Ayesha Bibi';
const String kNgoName = 'Al-Khidmat Foundation';
const String kDecisionDate = '14 Nov 2026';
const String kDigitalId = 'CG-BEN-2026-009481';
const String kApprovedRef = '#APP-2026-0842';
const String kRejectedRef = '#APP-2026-0839';
const String kRejectionReason =
    'Submitted CNIC front/back scan was blurred and household income certificate was missing.';

// ============================================================================
// MODELS
// ============================================================================
enum AlertTarget { registration, complaints, feedback }

class ActivityAlert {
  ActivityAlert({
    required this.id,
    required this.category,
    required this.title,
    required this.subtitle,
    required this.statusLine,
    required this.target,
    this.timeLabel = 'Just now',
    this.refId,
    this.isRead = false,
  });

  final int id;
  final String category; // 'lab' | 'medicine' | 'account'
  final String title;
  final String subtitle;
  final String statusLine;
  final AlertTarget target;
  final String timeLabel;
  final String? refId; // service id ya complaint ref
  bool isRead;

  String get code => 'NTF-$id';
}

class ComplaintCategory {
  const ComplaintCategory(this.id, this.label, this.icon, this.color);

  final String id;
  final String label;
  final IconData icon;
  final Color color;
}

const String kNoCategory = 'select_category';

const List<ComplaintCategory> kComplaintCategories = [
  ComplaintCategory(kNoCategory, 'Select Category', Icons.help_outline,
      Color(0xFF9CA3AF)),
  ComplaintCategory('pharmacy_copay', 'Subsidized Pharmacy Dispensing Issue',
      Icons.medication, Color(0xFFEF4444)),
  ComplaintCategory('lab_delay', 'Diagnostic Lab Appointment & Slot Delay',
      Icons.biotech, Color(0xFF0284C7)),
  ComplaintCategory('food_ration', 'Food Ration & Surplus Distribution Issue',
      Icons.volunteer_activism, kGreen),
  ComplaintCategory('registration', 'Registration & Application Issue',
      Icons.assignment_ind, Color(0xFF7C3AED)),
];

class Complaint {
  Complaint({
    required this.ref,
    required this.categoryId,
    required this.details,
    required this.reply,
    required this.replyMeta,
    this.isOpen = true,
  });

  final String ref;
  final String categoryId;
  final String details;
  String reply;
  String replyMeta;
  bool isOpen;
}

class ServiceOption {
  const ServiceOption(
      this.id,
      this.title,
      this.provider,
      this.recordCode,
      this.completionLabel, {
        this.eligible = true,
      });

  final String id;
  final String title;
  final String provider;
  final String recordCode;
  final String completionLabel;
  final bool eligible;
}

const List<ServiceOption> kServices = [
  ServiceOption('srv_505', 'Shifa Diagnostic Lab (HbA1c Test)',
      'Shifa Diagnostic Lab', '#BK-505', 'Completed Today'),
  ServiceOption('srv_512', 'Al-Khidmat Mobile Clinic (General Checkup)',
      'Al-Khidmat Mobile Clinic', '#BK-512', 'Completed 2 Days Ago'),
  ServiceOption('srv_519', 'City Care Pharmacy (Subsidized Insulin)',
      'City Care Pharmacy', '#BK-519', 'Completed 4 Days Ago'),
  ServiceOption('srv_524', 'Lahore Relief Meal Hub (Evening Ration)',
      'Lahore Relief Meal Hub', '#BK-524', 'Pending Verification (Ineligible)',
      eligible: false),
];

class FeedbackEntry {
  const FeedbackEntry(this.code, this.rating, this.comment);

  final String code;
  final int rating;
  final String comment;
}

// ============================================================================
// SHARED STORE (in-memory, app restart par reset)
// ============================================================================
class SupportStore extends ChangeNotifier {
  int _nextAlert = 9922;
  int _nextComplaint = 4419;
  int _nextFeedback = 3310;
  bool pushActive = true;

  final List<ActivityAlert> alerts = [
    ActivityAlert(
      id: 9921,
      category: 'lab',
      title: 'Booking #BK-505 Confirmed',
      subtitle: 'Shifa Diagnostic Lab • Sun 15 Nov, 09:30 AM',
      statusLine: 'Rate this service after your visit',
      target: AlertTarget.feedback,
      refId: 'srv_505',
      timeLabel: '2 mins ago',
    ),
    ActivityAlert(
      id: 9920,
      category: 'medicine',
      title: 'Prescription Subsidized (80% Covered)',
      subtitle: 'CarePlus Medicos • Claim #TXN-9042 Verified',
      statusLine: 'Targeted delivery to $kApplicantName',
      target: AlertTarget.complaints,
      timeLabel: '1 hr ago',
    ),
    ActivityAlert(
      id: 9919,
      category: 'account',
      title: 'Digital ID & Profile Synced',
      subtitle: 'Annual eligibility renewal verified by NGO',
      statusLine: 'Registration decision available',
      target: AlertTarget.registration,
      timeLabel: 'Yesterday',
    ),
  ];

  final List<Complaint> complaints = [
    Complaint(
      ref: '#CMP-2026-4418',
      categoryId: 'pharmacy_copay',
      details:
      'Partner pharmacy asked for 40% co-pay instead of my approved 20% chronic care tier on Transaction #TXN-9038.',
      reply:
      '"We verified #TXN-9038 and credited PKR 300 excess co-pay back to your subsidy balance. Pharmacy billing rule has been corrected."',
      replyMeta: 'Replied by: System Admin • 14 Nov 2026',
      isOpen: false,
    ),
  ];

  final Map<String, FeedbackEntry> feedback = {};

  bool get isAccountFlagged => complaints.any((c) => c.isOpen);
  int get unreadCount => alerts.where((a) => !a.isRead).length;

  void _addAlert({
    required String category,
    required String title,
    required String subtitle,
    required AlertTarget target,
    String? refId,
  }) {
    final id = _nextAlert++;
    alerts.insert(
      0,
      ActivityAlert(
        id: id,
        category: category,
        title: title,
        subtitle: subtitle,
        statusLine: 'Stored in Notification Ledger #NTF-$id',
        target: target,
        refId: refId,
      ),
    );
  }

  void addTestAlert() {
    _addAlert(
      category: 'lab',
      title: 'Sample Report Ready #LAB-$_nextAlert',
      subtitle: 'Shifa Diagnostic Lab • Verified Digital Copy',
      target: AlertTarget.feedback,
      refId: 'srv_505',
    );
    notifyListeners();
  }

  void markRead(ActivityAlert alert) {
    alert.isRead = true;
    notifyListeners();
  }

  void togglePush() {
    pushActive = !pushActive;
    notifyListeners();
  }

  Complaint submitComplaint(String categoryId, String details) {
    final complaint = Complaint(
      ref: '#CMP-2026-${_nextComplaint++}',
      categoryId: categoryId,
      details: details,
      reply:
      '"Complaint logged with System Administrator. Assigned for subsidy & service verification."',
      replyMeta: 'Queued for System Admin • Just Now',
    );
    complaints.insert(0, complaint);
    _addAlert(
      category: 'account',
      title: 'Complaint ${complaint.ref} Submitted',
      subtitle: 'Status: OPEN • Sent to System Admin',
      target: AlertTarget.complaints,
      refId: complaint.ref,
    );
    notifyListeners();
    return complaint;
  }

  /// Demo: admin ka jawab simulate karta hai.
  void resolveComplaint(Complaint complaint) {
    complaint.isOpen = false;
    complaint.reply =
    '"Your complaint has been verified and resolved. Thank you for reporting it."';
    complaint.replyMeta = 'Replied by: System Admin • Just Now';
    _addAlert(
      category: 'account',
      title: 'Complaint ${complaint.ref} Resolved',
      subtitle: 'Admin reply is now available',
      target: AlertTarget.complaints,
      refId: complaint.ref,
    );
    notifyListeners();
  }

  FeedbackEntry submitFeedback(ServiceOption service, int rating, String text) {
    final entry = FeedbackEntry('#FBK-${_nextFeedback++}', rating, text);
    feedback[service.id] = entry;
    _addAlert(
      category: 'account',
      title: 'Feedback Saved ${entry.code}',
      subtitle: '${service.provider} • $rating.0/5.0',
      target: AlertTarget.feedback,
      refId: service.id,
    );
    notifyListeners();
    return entry;
  }
}

final SupportStore store = SupportStore();

// ============================================================================
// NAVIGATION + HELPERS
// ============================================================================
void openScreen(BuildContext context, Widget screen) {
  ScaffoldMessenger.of(context).hideCurrentSnackBar();
  Navigator.of(context).push(MaterialPageRoute(builder: (_) => screen));
}

void showNotice(BuildContext context, String text, {Color color = kGreen}) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(
        content: Text(text),
        backgroundColor: color,
        behavior: SnackBarBehavior.floating,
      ),
    );
}

// ============================================================================
// SHARED WIDGETS
// ============================================================================


class CareGridLogo extends StatelessWidget {
  const CareGridLogo({super.key, this.size = 40});

  final double size;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      padding: const EdgeInsets.all(2),
      decoration: BoxDecoration(
        color: const Color(0xFFF4F9F2),
        borderRadius: BorderRadius.circular(size * 0.26),
      ),
      child: Image.asset(
        'assets/images/caregrid_logo.png',
        fit: BoxFit.contain,
        filterQuality: FilterQuality.medium,
        semanticLabel: 'CareGrid logo',
      ),
    );
  }
}

/// Har screen ka same layout: header (back + logo + title) aur white sheet.
class CareGridPage extends StatelessWidget {
  const CareGridPage({
    super.key,
    required this.title,
    required this.subtitle,
    required this.caption,
    required this.child,
    this.showBack = true,
  });

  final String title;
  final String subtitle;
  final String caption;
  final Widget child;
  final bool showBack;

  @override
  Widget build(BuildContext context) {
    final double textIndent = showBack ? 12 : 0;

    return Scaffold(
      backgroundColor: kGreen,
      body: SafeArea(
        bottom: false,
        child: Column(
          children: [
            Padding(
              padding: EdgeInsets.fromLTRB(showBack ? 8 : 20, 16, 16, 16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      if (showBack)
                        IconButton(
                          onPressed: () => Navigator.of(context).maybePop(),
                          tooltip: 'Back',
                          visualDensity: VisualDensity.compact,
                          icon: const Icon(Icons.chevron_left,
                              color: Colors.white, size: 28),
                        ),
                      const CareGridLogo(),
                      const SizedBox(width: 10),
                      Expanded(
                        child: FittedBox(
                          fit: BoxFit.scaleDown,
                          alignment: Alignment.centerLeft,
                          child: Text(
                            title,
                            style: const TextStyle(
                              color: Colors.white,
                              fontSize: 22,
                              fontWeight: FontWeight.bold,
                              letterSpacing: -0.3,
                            ),
                          ),
                        ),
                      ),
                    ],
                  ),
                  Padding(
                    padding: EdgeInsets.only(left: textIndent, top: 6),
                    child: Text(
                      subtitle,
                      style: const TextStyle(
                        color: Color(0xFFD1FAE5),
                        fontSize: 13.5,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                  ),
                  Padding(
                    padding: EdgeInsets.only(left: textIndent, top: 2),
                    child: Text(
                      caption,
                      style: const TextStyle(
                          color: kMintBorder, fontSize: 12.5),
                    ),
                  ),
                ],
              ),
            ),
            Expanded(
              child: Container(
                width: double.infinity,
                clipBehavior: Clip.antiAlias,
                decoration: const BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.vertical(top: Radius.circular(30)),
                ),
                child: SingleChildScrollView(
                  padding: EdgeInsets.fromLTRB(
                      18, 18, 18, 18 + MediaQuery.of(context).padding.bottom),
                  child: child,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class PrimaryButton extends StatelessWidget {
  const PrimaryButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.icon = Icons.arrow_forward,
    this.color = kGreen,
  });

  final String label;
  final VoidCallback? onPressed;
  final IconData icon;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: double.infinity,
      height: 50,
      child: ElevatedButton(
        style: ElevatedButton.styleFrom(
          backgroundColor: color,
          foregroundColor: Colors.white,
          disabledBackgroundColor: const Color(0xFFD1D5DB),
          disabledForegroundColor: kMuted,
          elevation: 0,
          shape:
          RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        ),
        onPressed: onPressed,
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Flexible(
              child: Text(
                label,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                    fontSize: 14.5, fontWeight: FontWeight.bold),
              ),
            ),
            const SizedBox(width: 8),
            Icon(icon, size: 18),
          ],
        ),
      ),
    );
  }
}

class CareChip extends StatelessWidget {
  const CareChip({
    super.key,
    required this.label,
    required this.selected,
    required this.onTap,
  });

  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(right: 8),
      child: ChoiceChip(
        label: Text(
          label,
          style: TextStyle(
            fontSize: 11.5,
            fontWeight: FontWeight.bold,
            color: selected ? Colors.white : kGreen,
          ),
        ),
        selected: selected,
        showCheckmark: false,
        selectedColor: kGreen,
        backgroundColor: kMint,
        side: const BorderSide(color: kMintBorder),
        onSelected: (_) => onTap(),
      ),
    );
  }
}

class ChipStrip extends StatelessWidget {
  const ChipStrip({super.key, required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: Row(children: children),
    );
  }
}

class ErrorLine extends StatelessWidget {
  const ErrorLine(this.message, {super.key});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 5),
      child: Text(
        message,
        style: const TextStyle(
            color: kRed, fontSize: 11.5, fontWeight: FontWeight.w600),
      ),
    );
  }
}

BoxDecoration boxStyle(Color fill, Color border, {double radius = 14}) {
  return BoxDecoration(
    color: fill,
    borderRadius: BorderRadius.circular(radius),
    border: Border.all(color: border, width: 1.2),
  );
}

InputDecoration areaDecoration(String hint, String? error) {
  OutlineInputBorder border(Color color, double width) => OutlineInputBorder(
    borderRadius: BorderRadius.circular(14),
    borderSide: BorderSide(color: color, width: width),
  );

  return InputDecoration(
    filled: true,
    fillColor: const Color(0xFFFAFAFA),
    counterText: '',
    hintText: hint,
    hintStyle: const TextStyle(color: Color(0xFF9CA3AF), fontSize: 13),
    errorText: error,
    errorMaxLines: 3,
    contentPadding: const EdgeInsets.all(14),
    enabledBorder: border(const Color(0xFFD1D5DB), 1.1),
    focusedBorder: border(kGreen, 1.6),
    errorBorder: border(kRed, 1.3),
    focusedErrorBorder: border(kRed, 1.6),
  );
}

// ============================================================================
// SCREEN 1 (HOME): ACTIVITY NOTIFICATIONS
// ============================================================================
class ActivityNotificationsScreen extends StatefulWidget {
  const ActivityNotificationsScreen({super.key});

  @override
  State<ActivityNotificationsScreen> createState() =>
      _ActivityNotificationsScreenState();
}

class _ActivityNotificationsScreenState
    extends State<ActivityNotificationsScreen> {
  static const Map<String, String> _filters = {
    'all': 'All',
    'lab': 'Lab Appointment',
    'medicine': 'Medicine Subsidy',
    'account': 'Account Activity',
  };

  String _filter = 'all';
  int? _expandedId = 9921;

  void _openAlert(ActivityAlert alert) {
    switch (alert.target) {
      case AlertTarget.registration:
        openScreen(context, const RegistrationDecisionScreen());
        break;
      case AlertTarget.complaints:
        openScreen(context, WelfareComplaintsScreen(viewRef: alert.refId));
        break;
      case AlertTarget.feedback:
        openScreen(context, ServiceFeedbackScreen(serviceId: alert.refId));
        break;
    }
  }

  @override
  Widget build(BuildContext context) {
    return CareGridPage(
      showBack: false,
      title: 'Activity Notifications',
      subtitle: 'Beneficiary, Sponsor, Restaurant & Provider App',
      caption: 'Targeted alerts stored in user inbox',
      child: ListenableBuilder(
        listenable: store,
        builder: (context, _) {
          final visible = store.alerts
              .where((a) => _filter == 'all' || a.category == _filter)
              .toList();

          return Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Quick access
              Row(
                children: [
                  _shortcut(Icons.assignment_turned_in, 'Registration',
                      const RegistrationDecisionScreen()),
                  const SizedBox(width: 8),
                  _shortcut(Icons.report_problem_outlined, 'Complaints',
                      const WelfareComplaintsScreen()),
                  const SizedBox(width: 8),
                  _shortcut(Icons.star_outline_rounded, 'Feedback',
                      const ServiceFeedbackScreen()),
                ],
              ),
              const SizedBox(height: 12),
              Container(
                padding:
                const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
                decoration: boxStyle(kSurface, kBorder),
                child: Row(
                  children: [
                    const Icon(Icons.notifications_active,
                        color: kAmber, size: 18),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Inbox (${visible.length} Alerts) • ${store.unreadCount} Unread',
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(
                          color: kInk,
                          fontWeight: FontWeight.bold,
                          fontSize: 12.5,
                        ),
                      ),
                    ),
                    InkWell(
                      onTap: () {
                        store.addTestAlert();
                        setState(() {
                          _filter = 'all';
                          _expandedId = store.alerts.first.id;
                        });
                      },
                      child: const Text(
                        '+ Test Alert',
                        style: TextStyle(
                          color: kGreen,
                          fontWeight: FontWeight.bold,
                          fontSize: 11.5,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 8),
              ChipStrip(
                children: _filters.entries
                    .map((e) => CareChip(
                  label: e.value,
                  selected: _filter == e.key,
                  onTap: () => setState(() => _filter = e.key),
                ))
                    .toList(),
              ),
              const SizedBox(height: 8),
              if (visible.isEmpty)
                Container(
                  width: double.infinity,
                  margin: const EdgeInsets.only(bottom: 12),
                  padding: const EdgeInsets.all(20),
                  decoration: boxStyle(kSurface, kBorder),
                  child: const Text(
                    'No notifications in this category filter.',
                    textAlign: TextAlign.center,
                    style: TextStyle(color: kMuted, fontSize: 13),
                  ),
                )
              else
                ...visible.map(_alertCard),
              const SizedBox(height: 4),
              PrimaryButton(
                label: 'View Registration Alerts',
                onPressed: () =>
                    openScreen(context, const RegistrationDecisionScreen()),
              ),
              const SizedBox(height: 10),
              InkWell(
                onTap: store.togglePush,
                borderRadius: BorderRadius.circular(12),
                child: Container(
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(vertical: 14),
                  decoration: BoxDecoration(
                    color: store.pushActive
                        ? const Color(0xFFDDF5E8)
                        : const Color(0xFFF3F4F6),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text(
                    store.pushActive
                        ? '● Push & In-App Alerts Active'
                        : '○ Push & In-App Alerts Paused',
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: store.pushActive ? kGreen : kMuted,
                      fontWeight: FontWeight.bold,
                      fontSize: 13.5,
                    ),
                  ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }

  Widget _shortcut(IconData icon, String label, Widget screen) {
    return Expanded(
      child: InkWell(
        onTap: () => openScreen(context, screen),
        borderRadius: BorderRadius.circular(14),
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 10),
          decoration: boxStyle(kMint, kMintBorder),
          child: Column(
            children: [
              Icon(icon, color: kGreen, size: 22),
              const SizedBox(height: 4),
              Text(
                label,
                style: const TextStyle(
                  color: kGreen,
                  fontSize: 11.5,
                  fontWeight: FontWeight.bold,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _alertCard(ActivityAlert alert) {
    final expanded = _expandedId == alert.id;
    final highlight = expanded || !alert.isRead;

    final String badge;
    final IconData badgeIcon;
    final Color badgeBg;
    final Color badgeFg;
    switch (alert.category) {
      case 'lab':
        badge = 'LAB APPOINTMENT';
        badgeIcon = Icons.biotech;
        badgeBg = kDarkGreen;
        badgeFg = Colors.white;
        break;
      case 'medicine':
        badge = 'MEDICINE SUBSIDY';
        badgeIcon = Icons.medication;
        badgeBg = const Color(0xFFF3F4F6);
        badgeFg = kText;
        break;
      default:
        badge = 'ACCOUNT ACTIVITY';
        badgeIcon = Icons.credit_card;
        badgeBg = kAmberBg;
        badgeFg = kAmberText;
    }

    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: InkWell(
        onTap: () {
          setState(() => _expandedId = expanded ? null : alert.id);
          store.markRead(alert);
        },
        borderRadius: BorderRadius.circular(16),
        child: Container(
          width: double.infinity,
          padding: const EdgeInsets.all(14),
          decoration: boxStyle(
            highlight ? kMint : kSurface,
            highlight ? kGreen : const Color(0xFFD1D5DB),
            radius: 16,
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Container(
                    padding:
                    const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                    decoration: BoxDecoration(
                      color: badgeBg,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(badgeIcon, color: badgeFg, size: 13),
                        const SizedBox(width: 5),
                        Text(
                          badge,
                          style: TextStyle(
                            color: badgeFg,
                            fontWeight: FontWeight.bold,
                            fontSize: 10.5,
                          ),
                        ),
                      ],
                    ),
                  ),
                  Text(
                    alert.timeLabel,
                    style: const TextStyle(color: kMuted, fontSize: 11.5),
                  ),
                ],
              ),
              const SizedBox(height: 9),
              Text(
                alert.title,
                style: const TextStyle(
                  color: kInk,
                  fontWeight: FontWeight.bold,
                  fontSize: 14.5,
                ),
              ),
              const SizedBox(height: 3),
              Text(alert.subtitle,
                  style: const TextStyle(color: kText, fontSize: 12.5)),
              const SizedBox(height: 6),
              Text(
                '✓ ${alert.statusLine}',
                style: const TextStyle(
                  color: kGreen,
                  fontWeight: FontWeight.bold,
                  fontSize: 12,
                ),
              ),
              if (expanded) ...[
                const Divider(color: kBorder),
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        'Alert ID: ${alert.code} • ${alert.isRead ? "Read" : "Unread"}',
                        style: const TextStyle(
                          color: Color(0xFF065F46),
                          fontSize: 11.5,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                    InkWell(
                      onTap: () {
                        store.markRead(alert);
                        _openAlert(alert);
                      },
                      child: const Text(
                        'Inspect Details →',
                        style: TextStyle(
                          color: kGreen,
                          fontSize: 12,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ),
                  ],
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

// ============================================================================
// SCREEN 2: REGISTRATION DECISION
// ============================================================================
class RegistrationDecisionScreen extends StatefulWidget {
  const RegistrationDecisionScreen({super.key});

  @override
  State<RegistrationDecisionScreen> createState() =>
      _RegistrationDecisionScreenState();
}

class _RegistrationDecisionScreenState
    extends State<RegistrationDecisionScreen> {
  String _viewMode = 'both'; // 'both' | 'approved' | 'rejected'
  String _selectedCard = 'approved';

  void _openDigitalIdPass() {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (sheetContext) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(22),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Row(
                children: [
                  CareGridLogo(size: 36),
                  SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      'CareGrid Beneficiary Digital ID',
                      style: TextStyle(
                        fontSize: 17,
                        fontWeight: FontWeight.bold,
                        color: kGreen,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              const Text(
                'Beneficiary: $kApplicantName\nPartner NGO: $kNgoName\nDigital ID: $kDigitalId\nApplication Ref: $kApprovedRef',
                style: TextStyle(fontSize: 13.5, color: kInk, height: 1.5),
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: () {
                        Clipboard.setData(
                            const ClipboardData(text: kDigitalId));
                        Navigator.pop(sheetContext);
                        showNotice(context, 'Copied $kDigitalId to clipboard.');
                      },
                      icon: const Icon(Icons.copy, size: 16),
                      label: const Text('Copy ID'),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: FilledButton(
                      onPressed: () => Navigator.pop(sheetContext),
                      child: const Text('Done'),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final showApproved = _viewMode != 'rejected';
    final showRejected = _viewMode != 'approved';
    final idEnabled = showApproved && _selectedCard == 'approved';
    final rejectedSelected = _selectedCard == 'rejected';

    return CareGridPage(
      title: 'Registration Decision',
      subtitle: 'Beneficiary Application Approval / Rejection',
      caption: 'Includes decision status & rejection reason',
      child: Column(
        children: [
          Row(
            children: [
              _modeChip('Both', 'both'),
              const SizedBox(width: 8),
              _modeChip('Approved', 'approved'),
              const SizedBox(width: 8),
              _modeChip('Rejected', 'rejected'),
            ],
          ),
          const SizedBox(height: 14),
          if (showApproved) _approvedCard(),
          if (showApproved && showRejected) const SizedBox(height: 14),
          if (showRejected) _rejectedCard(),
          const SizedBox(height: 16),
          PrimaryButton(
            label: 'Open Digital ID Pass',
            onPressed: idEnabled ? _openDigitalIdPass : null,
          ),
          const SizedBox(height: 10),
          PrimaryButton(
            label: 'Need Help? Submit a Complaint',
            icon: Icons.support_agent,
            color: kDarkGreen,
            onPressed: () => openScreen(
              context,
              WelfareComplaintsScreen(
                initialCategory: 'registration',
                initialDetails:
                'I need help with my application ${rejectedSelected ? kRejectedRef : kApprovedRef}: ',
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _modeChip(String label, String value) {
    final selected = _viewMode == value;
    return Expanded(
      child: InkWell(
        onTap: () => setState(() {
          _viewMode = value;
          if (value != 'both') _selectedCard = value;
        }),
        borderRadius: BorderRadius.circular(10),
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 8),
          alignment: Alignment.center,
          decoration: boxStyle(selected ? kGreen : kMint,
              selected ? kGreen : kMintBorder,
              radius: 10),
          child: Text(
            label,
            style: TextStyle(
              fontSize: 12,
              fontWeight: FontWeight.bold,
              color: selected ? Colors.white : kGreen,
            ),
          ),
        ),
      ),
    );
  }

  Widget _decisionBadge(String text, IconData icon, Color color) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: color,
        borderRadius: BorderRadius.circular(8),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, color: Colors.white, size: 13),
          const SizedBox(width: 5),
          Text(
            text,
            style: const TextStyle(
              color: Colors.white,
              fontWeight: FontWeight.bold,
              fontSize: 10.5,
            ),
          ),
        ],
      ),
    );
  }

  Widget _approvedCard() {
    return InkWell(
      onTap: () => setState(() => _selectedCard = 'approved'),
      borderRadius: BorderRadius.circular(18),
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.all(16),
        decoration: boxStyle(
            kMint, _selectedCard == 'approved' ? kGreen : kMintBorder,
            radius: 18),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                _decisionBadge('DECISION: APPROVED', Icons.check, kDarkGreen),
                const Text(
                  kDecisionDate,
                  style: TextStyle(
                    color: kGreen,
                    fontWeight: FontWeight.bold,
                    fontSize: 12,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            const Text(
              'Congratulations, $kApplicantName!',
              style: TextStyle(
                  color: kInk, fontWeight: FontWeight.bold, fontSize: 16),
            ),
            const SizedBox(height: 4),
            const Text(
              'Your CareGrid beneficiary registration via $kNgoName has been APPROVED.',
              style: TextStyle(color: kText, fontSize: 13, height: 1.38),
            ),
            const SizedBox(height: 12),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(12),
              decoration: boxStyle(Colors.white, kGreen, radius: 12),
              child: const Text(
                'Digital ID: $kDigitalId',
                textAlign: TextAlign.center,
                style: TextStyle(
                  color: kDarkGreen,
                  fontWeight: FontWeight.bold,
                  fontSize: 14,
                ),
              ),
            ),
            const SizedBox(height: 10),
            const Text(
              '✓ Eligible for Subsidized Meds, Labs & Food',
              style: TextStyle(
                  color: kGreen, fontWeight: FontWeight.bold, fontSize: 12.5),
            ),
            const SizedBox(height: 3),
            const Text('Application Ref: $kApprovedRef',
                style: TextStyle(color: kMuted, fontSize: 12)),
          ],
        ),
      ),
    );
  }

  Widget _rejectedCard() {
    const rose = Color(0xFFBE123C);
    return InkWell(
      onTap: () => setState(() => _selectedCard = 'rejected'),
      borderRadius: BorderRadius.circular(18),
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.all(16),
        decoration: boxStyle(
          const Color(0xFFFEF2F2),
          _selectedCard == 'rejected' ? kRed : const Color(0xFFFECACA),
          radius: 18,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                _decisionBadge('DECISION: REJECTED', Icons.close, kRed),
                const Text(
                  'Sample Notice',
                  style: TextStyle(
                      color: rose, fontWeight: FontWeight.bold, fontSize: 12),
                ),
              ],
            ),
            const SizedBox(height: 12),
            const Text(
              'Application $kRejectedRef Declined',
              style: TextStyle(
                  color: kInk, fontWeight: FontWeight.bold, fontSize: 15.5),
            ),
            const SizedBox(height: 4),
            const Text(
              'Your registration request could not be approved during NGO & Admin verification.',
              style: TextStyle(color: kText, fontSize: 13, height: 1.38),
            ),
            const SizedBox(height: 12),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(12),
              decoration: boxStyle(Colors.white, const Color(0xFFFECACA),
                  radius: 12),
              child: const Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'DOCUMENTED REJECTION REASON:',
                    style: TextStyle(
                        color: rose, fontWeight: FontWeight.bold, fontSize: 11),
                  ),
                  SizedBox(height: 5),
                  Text(
                    kRejectionReason,
                    style: TextStyle(color: kText, fontSize: 13, height: 1.38),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 10),
            const Text(
              'Visit nearest NGO desk to re-apply with valid ID.',
              style: TextStyle(color: kMuted, fontSize: 12),
            ),
          ],
        ),
      ),
    );
  }
}

// ============================================================================
// SCREEN 3: WELFARE COMPLAINTS
// ============================================================================
class WelfareComplaintsScreen extends StatefulWidget {
  const WelfareComplaintsScreen({
    super.key,
    this.initialCategory,
    this.initialDetails,
    this.viewRef,
  });

  final String? initialCategory;
  final String? initialDetails;
  final String? viewRef;

  @override
  State<WelfareComplaintsScreen> createState() =>
      _WelfareComplaintsScreenState();
}

class _WelfareComplaintsScreenState extends State<WelfareComplaintsScreen> {
  static const int _minChars = 15;
  static const int _maxChars = 500;

  late final TextEditingController _details;
  late String _categoryId;
  late String _activeRef;
  String _scenario = '';

  @override
  void initState() {
    super.initState();
    _details = TextEditingController(text: widget.initialDetails ?? '');
    _categoryId = widget.initialCategory ?? kNoCategory;
    _activeRef = widget.viewRef ?? store.complaints.first.ref;
  }

  @override
  void dispose() {
    _details.dispose();
    super.dispose();
  }

  Complaint get _active => store.complaints.firstWhere(
        (c) => c.ref == _activeRef,
    orElse: () => store.complaints.first,
  );

  String? get _categoryError => _categoryId == kNoCategory
      ? 'Please choose a valid welfare service category.'
      : null;

  String? get _detailsError {
    final raw = _details.text;
    // Sirf negative number block hota hai; "co-pay" ya "TXN-9038" allowed hain.
    if (RegExp(r'(^|\s)-\s*\d').hasMatch(raw)) {
      return 'Negative values are not allowed in complaint details.';
    }
    final trimmed = raw.trim();
    if (trimmed.isEmpty) {
      return 'Complaint details cannot be empty or spaces only.';
    }
    if (trimmed.length < _minChars) {
      return 'Provide at least $_minChars characters (${trimmed.length}/$_minChars).';
    }
    if (trimmed == widget.initialDetails?.trim()) {
      return 'Describe your issue after the reference number.';
    }
    if (trimmed.length > _maxChars) {
      return 'Exceeds maximum limit of $_maxChars characters.';
    }
    return null;
  }

  bool get _canSubmit => _categoryError == null && _detailsError == null;

  void _applyScenario(String scenario) {
    setState(() {
      _scenario = scenario;
      switch (scenario) {
        case 'Valid Case':
          _categoryId = 'pharmacy_copay';
          _details.text =
          'Partner pharmacy asked for 40% co-pay instead of my approved 20% tier.';
          break;
        case 'Empty Details':
          _categoryId = 'pharmacy_copay';
          _details.text = '   ';
          break;
        case 'Negative Input':
          _categoryId = 'lab_delay';
          _details.text = 'Wait time was -15 minutes on booking slot.';
          break;
        case 'Unselected Category':
          _categoryId = kNoCategory;
          _details.text =
          'Unable to view my assigned food ration pickup pass for today.';
          break;
      }
    });
  }

  void _submit() {
    FocusScope.of(context).unfocus();
    final complaint =
    store.submitComplaint(_categoryId, _details.text.trim());
    setState(() {
      _activeRef = complaint.ref;
      _categoryId = kNoCategory;
      _details.clear();
      _scenario = '';
    });
    showNotice(
        context, 'Complaint submitted. Issued Reference ${complaint.ref}.');
  }

  void _rateService() {
    const serviceForCategory = {
      'pharmacy_copay': 'srv_519',
      'lab_delay': 'srv_505',
      'food_ration': 'srv_524',
    };
    openScreen(
      context,
      ServiceFeedbackScreen(
          serviceId: serviceForCategory[_active.categoryId]),
    );
  }

  @override
  Widget build(BuildContext context) {
    // Pristine form par error na dikhe.
    final touched = _details.text.isNotEmpty || _scenario.isNotEmpty;
    final categoryError = touched ? _categoryError : null;
    final detailsError = touched ? _detailsError : null;

    return CareGridPage(
      title: 'Welfare Complaints',
      subtitle: 'Beneficiary Mobile App • Report Issues',
      caption: 'Unique Ref # issued & "Complaint" status set',
      child: ListenableBuilder(
        listenable: store,
        builder: (context, _) {
          final active = _active;
          final flagged = store.isAccountFlagged;

          return Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text('TEST SCENARIO PRESETS', style: kLabelStyle),
              ChipStrip(
                children: [
                  'Valid Case',
                  'Empty Details',
                  'Negative Input',
                  'Unselected Category',
                ]
                    .map((p) => CareChip(
                  label: p,
                  selected: _scenario == p,
                  onTap: () => _applyScenario(p),
                ))
                    .toList(),
              ),
              const SizedBox(height: 10),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(12),
                decoration: boxStyle(
                    flagged ? kAmberBg : kMint, flagged ? kAmber : kGreen),
                child: Text(
                  flagged
                      ? '⚠ Account Flagged: "COMPLAINT" STATUS'
                      : '✓ Account Flag Cleared: Normal Standing',
                  style: TextStyle(
                    color: flagged ? kAmberText : kGreen,
                    fontWeight: FontWeight.bold,
                    fontSize: 13,
                  ),
                ),
              ),
              const SizedBox(height: 16),
              const Text('WELFARE SERVICE CATEGORY *', style: kLabelStyle),
              const SizedBox(height: 8),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 14),
                decoration: boxStyle(const Color(0xFFFAFAFA),
                    categoryError == null ? kGreen : kRed,
                    radius: 12),
                child: DropdownButtonHideUnderline(
                  child: DropdownButton<String>(
                    value: _categoryId,
                    isExpanded: true,
                    dropdownColor: Colors.white,
                    items: kComplaintCategories
                        .map((cat) => DropdownMenuItem(
                      value: cat.id,
                      child: Row(
                        children: [
                          Icon(cat.icon, color: cat.color, size: 18),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              cat.label,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                color: kInk,
                                fontWeight: FontWeight.bold,
                                fontSize: 13.5,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ))
                        .toList(),
                    onChanged: (id) => setState(() {
                      _categoryId = id ?? kNoCategory;
                      _scenario = '';
                    }),
                  ),
                ),
              ),
              if (categoryError != null) ErrorLine(categoryError),
              const SizedBox(height: 16),
              Row(
                children: [
                  const Expanded(
                    child: Text('COMPLAINT DETAILS *', style: kLabelStyle),
                  ),
                  Text('${_details.text.trim().length}/$_maxChars',
                      style: kLabelStyle),
                ],
              ),
              const SizedBox(height: 8),
              TextField(
                controller: _details,
                maxLines: 4,
                maxLength: _maxChars,
                onChanged: (_) => setState(() => _scenario = ''),
                style: const TextStyle(color: kText, fontSize: 13.5),
                decoration: areaDecoration(
                  'Describe the issue clearly with transaction or service details...',
                  detailsError,
                ),
              ),
              const SizedBox(height: 14),
              PrimaryButton(
                label: 'Submit Complaint & Get Ref #',
                onPressed: _canSubmit ? _submit : null,
              ),
              const SizedBox(height: 18),
              const Text('MY COMPLAINTS', style: kLabelStyle),
              ChipStrip(
                children: store.complaints
                    .map((c) => CareChip(
                  label: c.ref,
                  selected: c.ref == active.ref,
                  onTap: () => setState(() => _activeRef = c.ref),
                ))
                    .toList(),
              ),
              const SizedBox(height: 8),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(14),
                decoration: boxStyle(kMint, kGreen, radius: 16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Expanded(
                          child: Text('ADMIN RESPONSE', style: kLabelStyle),
                        ),
                        Text(
                          'Status: ${active.isOpen ? "OPEN" : "RESOLVED"}',
                          style: TextStyle(
                            color: active.isOpen ? kAmberText : kGreen,
                            fontWeight: FontWeight.bold,
                            fontSize: 12,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Text(
                      'Your complaint: ${active.details}',
                      style: const TextStyle(color: kMuted, fontSize: 12),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      'Ref ${active.ref} — Official Reply:',
                      style: const TextStyle(
                        color: kInk,
                        fontWeight: FontWeight.bold,
                        fontSize: 13.5,
                      ),
                    ),
                    const SizedBox(height: 5),
                    Text(
                      active.reply,
                      style: const TextStyle(
                          color: kText, fontSize: 13, height: 1.38),
                    ),
                    const SizedBox(height: 6),
                    Text(active.replyMeta,
                        style:
                        const TextStyle(color: kMuted, fontSize: 11.5)),
                    if (active.isOpen)
                      TextButton(
                        onPressed: () => store.resolveComplaint(active),
                        child: const Text('Demo: Admin Resolve'),
                      ),
                  ],
                ),
              ),
              const SizedBox(height: 14),
              PrimaryButton(
                label: 'Rate & Give Feedback',
                color: const Color(0xFF062E20),
                onPressed: _rateService,
              ),
              const SizedBox(height: 10),
              PrimaryButton(
                label: 'Copy Reference ${active.ref}',
                icon: Icons.copy,
                onPressed: () {
                  Clipboard.setData(ClipboardData(text: active.ref));
                  showNotice(context, 'Reference ${active.ref} copied.');
                },
              ),
            ],
          );
        },
      ),
    );
  }
}

// ============================================================================
// SCREEN 4: SERVICE FEEDBACK
// ============================================================================
class ServiceFeedbackScreen extends StatefulWidget {
  const ServiceFeedbackScreen({super.key, this.serviceId});

  final String? serviceId;

  @override
  State<ServiceFeedbackScreen> createState() => _ServiceFeedbackScreenState();
}

class _ServiceFeedbackScreenState extends State<ServiceFeedbackScreen> {
  static const int _minChars = 10;
  static const int _maxChars = 400;

  final _comment = TextEditingController();
  late String _serviceId;
  int _rating = 0;
  String _scenario = '';

  @override
  void initState() {
    super.initState();
    _serviceId = widget.serviceId ?? kServices.first.id;
    _loadSaved();
  }

  @override
  void dispose() {
    _comment.dispose();
    super.dispose();
  }

  ServiceOption get _service =>
      kServices.firstWhere((s) => s.id == _serviceId);

  FeedbackEntry? get _saved => store.feedback[_serviceId];

  /// Agar is service ka feedback pehle diya hai to wohi dikhao.
  void _loadSaved() {
    _rating = _saved?.rating ?? 0;
    _comment.text = _saved?.comment ?? '';
  }

  String get _ratingDescriptor {
    const labels = [
      'Select Star Rating',
      'Poor Service',
      'Below Expectations',
      'Satisfactory Service',
      'Very Good Service',
      'Excellent Service',
    ];
    return labels[_rating];
  }

  String? get _serviceError => _service.eligible
      ? null
      : 'Feedback is only enabled for verified completed services.';

  String? get _ratingError =>
      _rating < 1 ? 'Select a rating between 1 and 5 stars.' : null;

  String? get _commentError {
    final trimmed = _comment.text.trim();
    if (trimmed.isEmpty) {
      return 'Feedback cannot be empty or spaces only.';
    }
    if (trimmed.length < _minChars) {
      return 'Enter at least $_minChars characters (${trimmed.length}/$_minChars).';
    }
    return null;
  }

  bool get _canSubmit =>
      _saved == null &&
          _serviceError == null &&
          _ratingError == null &&
          _commentError == null;

  void _applyScenario(String scenario) {
    setState(() {
      _scenario = scenario;
      switch (scenario) {
        case 'Valid 5-Star':
          _serviceId = 'srv_505';
          _rating = 5;
          _comment.text =
          'Fast sample collection using my Digital ID. Suggestion: Add early 7:30 AM fasting slots.';
          break;
        case 'Low Rating (2★)':
          _serviceId = 'srv_512';
          _rating = 2;
          _comment.text =
          'Waiting time exceeded 45 minutes. Suggestion: Separate queue for elderly beneficiaries.';
          break;
        case 'Empty Text':
          _serviceId = 'srv_505';
          _rating = 4;
          _comment.text = '   ';
          break;
        case 'Zero Stars':
          _serviceId = 'srv_505';
          _rating = 0;
          _comment.text =
          'Smooth consultation and clear guidance from clinic staff.';
          break;
        case 'Ineligible Service':
          _serviceId = 'srv_524';
          _rating = 4;
          _comment.text =
          'Testing submission guard on a service not yet verified.';
          break;
      }
    });
  }

  void _submit() {
    FocusScope.of(context).unfocus();
    final entry =
    store.submitFeedback(_service, _rating, _comment.text.trim());
    setState(() => _scenario = '');
    showNotice(
      context,
      'Feedback saved (${entry.code}) for ${_service.provider} ($_rating.0/5.0).',
    );
  }

  @override
  Widget build(BuildContext context) {
    final saved = _saved;
    final serviceError = _serviceError;
    final locked = saved != null;
    final commentError =
    _comment.text.isEmpty || locked ? null : _commentError;

    return CareGridPage(
      title: 'Service Feedback',
      subtitle: 'Beneficiary Rating & Improvement Suggestions',
      caption: 'Saved on service & reviewed by Administrators',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text('TEST SCENARIO PRESETS', style: kLabelStyle),
          ChipStrip(
            children: [
              'Valid 5-Star',
              'Low Rating (2★)',
              'Empty Text',
              'Zero Stars',
              'Ineligible Service',
            ]
                .map((p) => CareChip(
              label: p,
              selected: _scenario == p,
              onTap: () => _applyScenario(p),
            ))
                .toList(),
          ),
          const SizedBox(height: 12),
          const Text('SELECT COMPLETED CAREGRID SERVICE *',
              style: kLabelStyle),
          const SizedBox(height: 8),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
            decoration: boxStyle(const Color(0xFFF3F6F4),
                serviceError == null ? kGreen : kRed),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                DropdownButtonHideUnderline(
                  child: DropdownButton<String>(
                    value: _serviceId,
                    isExpanded: true,
                    dropdownColor: Colors.white,
                    items: kServices
                        .map((s) => DropdownMenuItem(
                      value: s.id,
                      child: Text(
                        s.title,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(
                          color: kInk,
                          fontWeight: FontWeight.bold,
                          fontSize: 13.5,
                        ),
                      ),
                    ))
                        .toList(),
                    onChanged: (id) {
                      if (id == null) return;
                      setState(() {
                        _serviceId = id;
                        _scenario = '';
                        _loadSaved();
                      });
                    },
                  ),
                ),
                Text(
                  'Service Record ${_service.recordCode} • ${_service.completionLabel}',
                  style: TextStyle(
                    color: _service.eligible ? kText : kRed,
                    fontSize: 12,
                  ),
                ),
              ],
            ),
          ),
          if (serviceError != null) ErrorLine(serviceError),
          const SizedBox(height: 16),
          const Text('RATE YOUR SERVICE EXPERIENCE *', style: kLabelStyle),
          const SizedBox(height: 8),
          Container(
            width: double.infinity,
            padding: const EdgeInsets.symmetric(vertical: 10),
            decoration: boxStyle(kMint, kGreen),
            child: Column(
              children: [
                Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: List.generate(5, (index) {
                    final filled = index < _rating;
                    return IconButton(
                      visualDensity: VisualDensity.compact,
                      onPressed: locked
                          ? null
                          : () => setState(() {
                        _rating = index + 1;
                        _scenario = '';
                      }),
                      icon: Icon(
                        filled
                            ? Icons.star_rounded
                            : Icons.star_outline_rounded,
                        color: filled ? kAmber : const Color(0xFF9CA3AF),
                        size: 34,
                      ),
                    );
                  }),
                ),
                Text(
                  '$_rating.0 / 5.0 — $_ratingDescriptor',
                  style: const TextStyle(
                    color: kInk,
                    fontWeight: FontWeight.bold,
                    fontSize: 13.5,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              const Expanded(
                child: Text('FEEDBACK & IMPROVEMENT SUGGESTION *',
                    style: kLabelStyle),
              ),
              Text('${_comment.text.trim().length}/$_maxChars',
                  style: kLabelStyle),
            ],
          ),
          const SizedBox(height: 8),
          TextField(
            controller: _comment,
            readOnly: locked,
            maxLines: 4,
            maxLength: _maxChars,
            onChanged: (_) => setState(() => _scenario = ''),
            style: const TextStyle(color: kText, fontSize: 13.5),
            decoration: areaDecoration(
              'Share your service experience and suggestions for improvement...',
              commentError,
            ),
          ),
          const SizedBox(height: 14),
          Container(
            width: double.infinity,
            padding: const EdgeInsets.all(14),
            decoration: boxStyle(kAmberBg, kAmber),
            child: Text(
              'Feedback Binding & Admin Visibility:\n'
                  '• Linked to Service: ${_service.provider} (${_service.recordCode})\n'
                  '• Rating ($_rating.0/5.0) & comments stored in Feedback DB\n'
                  '✓ Visible to authorized System Administrators',
              style: const TextStyle(
                  color: kAmberText, fontSize: 12.5, height: 1.6),
            ),
          ),
          const SizedBox(height: 16),
          PrimaryButton(
            label: saved != null
                ? 'Feedback Saved (${saved.code})'
                : 'Submit Service Feedback',
            icon: Icons.check,
            onPressed: _canSubmit ? _submit : null,
          ),
          const SizedBox(height: 10),
          PrimaryButton(
            label: 'Back to Notifications',
            icon: Icons.notifications,
            color: kDarkGreen,
            onPressed: () =>
                Navigator.of(context).popUntil((route) => route.isFirst),
          ),
        ],
      ),
    );
  }
}

// ============================================================================
