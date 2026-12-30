import 'package:caregrid_mobile/core/widgets/header_surface.dart';
import 'package:caregrid_mobile/core/widgets/caregrid_brand.dart';
/// Private conversation history from the CareGrid platform help service.
import 'package:flutter/material.dart';
import '../../../../core/network/mobile_api.dart';
import '../../../../app/theme/brand_tokens.dart';

class LiveHelpScreen extends StatefulWidget {
  const LiveHelpScreen({super.key, required this.api});
  final MobileApi api;
  @override
  State<LiveHelpScreen> createState() => _LiveHelpScreenState();
}

class _LiveHelpScreenState extends State<LiveHelpScreen> {
  final _input = TextEditingController();
  final _scroll = ScrollController();
  List<dynamic> _messages = [];
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _sync();
  }

  @override
  void dispose() {
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _sync({bool send = false}) async {
    final message = _input.text.trim();
    if (_busy || send && message.isEmpty) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      if (send) {
        await widget.api.workflowAction(
            'assistant', {'action': 'ask', 'question': message}, {});
        if (!mounted) return;
        _input.clear();
      }
      final data = await widget.api.request('workflows/assistant/');
      if (mounted) {
        setState(() => _messages = data['records'] as List);
        if (_scroll.hasClients) _scroll.jumpTo(0);
      }
    } catch (e) {
      if (mounted)
        setState(() => _error = e is MobileApiException
            ? e.message
            : 'Help is currently unavailable.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget _bubble(String s, bool mine) => Align(
      alignment: mine ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
          constraints: const BoxConstraints(maxWidth: 520),
          padding: const EdgeInsets.all(14),
          margin: const EdgeInsets.only(bottom: 10),
          decoration: BoxDecoration(
              color: mine ? CareGridPalette.primary : Colors.white,
              borderRadius: BorderRadius.circular(18)),
          child: SelectableText(s,
              style: TextStyle(
                  color: mine ? Colors.white : CareGridPalette.ink))));

  @override
  Widget build(BuildContext context) => Scaffold(
      appBar: AppBar(flexibleSpace: const HeaderSurface(), title: const CareGridPageTitle('CareGrid AI Chat'), actions: [
        IconButton(
            onPressed: _busy ? null : () => _sync(),
            icon: const Icon(Icons.refresh))
      ]),
      body: SafeArea(
          child: Center(
              child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 760),
                  child: Column(children: [
                    const Padding(
                        padding: EdgeInsets.all(12),
                        child: Text(
                            'Search CareGrid help topics. Questions are saved to your account. Keep medical and ID details private.')),
                    if (_busy) const LinearProgressIndicator(),
                    if (_error != null)
                      Text(_error!,
                          style:
                              const TextStyle(color: CareGridPalette.danger)),
                    Expanded(
                        child: ListView.builder(
                            controller: _scroll,
                            reverse: true,
                            padding: const EdgeInsets.all(16),
                            itemCount: _messages.length + 1,
                            itemBuilder: (c, i) {
                              if (i == _messages.length)
                                return _bubble(
                                    'How can I help with appointments, prescriptions, subsidies or your Digital ID?',
                                    false);
                              final item = _messages[i];
                              return Column(children: [
                                _bubble(item['title'], true),
                                _bubble(item['details']['Answer'], false)
                              ]);
                            })),
                    Padding(
                        padding: const EdgeInsets.all(12),
                        child: Row(children: [
                          Expanded(
                              child: TextField(
                                  controller: _input,
                                  enabled: !_busy,
                                  maxLength: 500,
                                  decoration: const InputDecoration(
                                      hintText: 'Ask about CareGrid…',
                                      counterText: ''),
                                  onSubmitted: (_) => _sync(send: true))),
                          IconButton(
                              tooltip: 'Send',
                              icon: const Icon(Icons.send),
                              onPressed: _busy ? null : () => _sync(send: true))
                        ]))
                  ])))));
}
