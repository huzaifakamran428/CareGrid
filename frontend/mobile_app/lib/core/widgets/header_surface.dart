import 'package:flutter/material.dart';

/// Keeps titles and actions readable while the route transition runs.
class HeaderSurface extends StatelessWidget {
  const HeaderSurface({super.key});
  @override
  Widget build(BuildContext context) => const DecoratedBox(
    decoration: BoxDecoration(
      gradient: LinearGradient(
        colors: [Color(0xfff4fcf8), Color(0xffd3f1e7), Color(0xfffff5dd)],
      ),
      border: Border(bottom: BorderSide(color: Color(0xffb8dece))),
    ),
  );
}
