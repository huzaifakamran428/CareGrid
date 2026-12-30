import 'dart:async';
import 'dart:math' as math;
import 'package:flutter/material.dart';

/// Replays on a changed section, without keeping the old form alive.
class CareEntry extends StatelessWidget {
  const CareEntry({super.key, required this.child, this.step = 0});
  final Widget child;
  final int step;
  @override
  Widget build(BuildContext context) {
    if (MediaQuery.disableAnimationsOf(context)) return child;
    final delay = step.clamp(0, 5) * 42;
    return TweenAnimationBuilder<double>(
        duration: Duration(milliseconds: 340 + delay),
        tween: Tween(begin: 0.0, end: 1.0),
        curve: Interval(delay / (340 + delay), 1, curve: Curves.easeOutCubic),
        child: child,
        builder: (_, v, c) => Opacity(
            opacity: v,
            child: Transform.translate(
                offset: Offset(0, 13 * (1 - v)), child: c)));
  }
}

class CareRoute extends PageTransitionsBuilder {
  const CareRoute();
  @override
  Widget buildTransitions<T>(
      PageRoute<T> route,
      BuildContext context,
      Animation<double> animation,
      Animation<double> secondaryAnimation,
      Widget child) {
    if (MediaQuery.disableAnimationsOf(context)) return child;
    final eased = animation.drive(CurveTween(curve: Curves.easeOutCubic));
    return FadeTransition(
        opacity: eased,
        child: SlideTransition(
            position: Tween(begin: const Offset(.045, .015), end: Offset.zero)
                .animate(eased),
            child: child));
  }
}

class CarePress extends StatefulWidget {
  const CarePress({super.key, required this.child});
  final Widget child;
  @override
  State<CarePress> createState() => _CarePressState();
}

class _CarePressState extends State<CarePress> {
  bool held = false;
  void hold(bool value) {
    if (value != held) setState(() => held = value);
  }

  @override
  Widget build(BuildContext context) => Listener(
      onPointerDown: (_) => hold(true),
      onPointerUp: (_) => hold(false),
      onPointerCancel: (_) => hold(false),
      child: AnimatedScale(
          scale: held ? 0.97 : 1.0,
          duration: MediaQuery.disableAnimationsOf(context)
              ? Duration.zero
              : const Duration(milliseconds: 135),
          curve: Curves.easeOut,
          child: widget.child));
}

class FadeTab extends StatelessWidget {
  const FadeTab({super.key, required this.active, required this.child});
  final bool active;
  final Widget child;
  @override
  Widget build(BuildContext context) => AnimatedOpacity(
      opacity: active ? 1 : 0,
      duration: !active || MediaQuery.disableAnimationsOf(context)
          ? Duration.zero
          : const Duration(milliseconds: 240),
      child: child);
}

/// Decorative layer only. The foreground stays still and interactive.
class CareHalo extends StatelessWidget {
  const CareHalo({super.key, required this.child});
  final Widget child;
  @override
  Widget build(BuildContext context) => ClipRRect(
      borderRadius: BorderRadius.circular(24),
      child: Stack(children: [
        Positioned.fill(
            child: IgnorePointer(
                child: Align(
                    alignment: Alignment.topRight,
                    child: TweenAnimationBuilder<double>(
                        tween: Tween(begin: 0.0, end: 1.0),
                        duration: MediaQuery.disableAnimationsOf(context)
                            ? Duration.zero
                            : const Duration(milliseconds: 1550),
                        curve: Curves.easeOutCubic,
                        builder: (_, t, c) => Transform.translate(
                            offset: Offset(80 - 40 * t, -60 + 25 * t),
                            child:
                                Transform.scale(scale: .75 + .4 * t, child: c)),
                        child: RepaintBoundary(
                            child:
                                Stack(alignment: Alignment.center, children: [
                          for (final size in [90.0, 150.0, 210.0])
                            Container(
                                width: size,
                                height: size,
                                decoration: BoxDecoration(
                                    shape: BoxShape.circle,
                                    color: const Color(0x07ffffff),
                                    border: Border.all(
                                        color: const Color(0x25ffffff))))
                        ])))))),
        child
      ]));
}

/// Repaint only the decorative canvas, never rebuild the form on each frame.
class CareBackdrop extends StatelessWidget {
  const CareBackdrop({super.key, required this.child});
  final Widget child;
  @override
  Widget build(BuildContext context) => DecoratedBox(
      decoration: const BoxDecoration(
          gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [
            Color(0xffc6f3e9),
            Color(0xfff5fbff),
            Color(0xffffeed8)
          ])),
      child: Stack(fit: StackFit.expand, children: [
        const Positioned.fill(
            child: IgnorePointer(child: RepaintBoundary(child: _LightField()))),
        child
      ]));
}

class _LightField extends StatefulWidget {
  const _LightField();
  @override
  State<_LightField> createState() => _LightFieldState();
}

class _LightFieldState extends State<_LightField>
    with SingleTickerProviderStateMixin {
  Timer? cycle;
  late final AnimationController flow =
      AnimationController(vsync: this, duration: const Duration(seconds: 10));
  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context) || !TickerMode.of(context)) {
      cycle?.cancel();
      cycle = null;
      flow.stop();
    } else if (cycle == null) {
      flow.forward(from: flow.isCompleted ? 0 : flow.value);
      cycle = Timer.periodic(const Duration(seconds: 12), (_) {
        if (!flow.isAnimating) flow.forward(from: 0);
      });
    }
  }

  @override
  void dispose() {
    cycle?.cancel();
    flow.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => CustomPaint(painter: _Waves(flow));
}

class _Waves extends CustomPainter {
  _Waves(this.progress) : super(repaint: progress);
  final Animation<double> progress;
  @override
  void paint(Canvas canvas, Size size) {
    final t = progress.value;
    final phase = t * math.pi * 2;
    void bloom(double x, double y, Color c) {
      final center = Offset(size.width * x, size.height * y);
      final radius = size.shortestSide * .74;
      final paint = Paint()
        ..shader = RadialGradient(colors: [c, c.withAlpha(0)])
            .createShader(Rect.fromCircle(center: center, radius: radius));
      canvas.drawCircle(center, radius, paint);
    }

    bloom(.16 + .21 * math.sin(phase), .14 + .11 * math.cos(phase),
        const Color(0x6629d6ae));
    bloom(.92 + .13 * math.sin(phase), .45 + .28 * math.cos(phase),
        const Color(0x4034bf9e));
    bloom(.48 + .32 * math.cos(phase), .94 + .09 * math.sin(phase),
        const Color(0x63ffb74b));
    final ribbons = const LinearGradient(colors: [
      Color(0x0625aaa1),
      Color(0x5372d1b6),
      Color(0x6503ad8a),
      Color(0x54e8a32c),
      Color(0x08f2ad56)
    ]).createShader(Offset.zero & size);
    final pen = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1;
    for (int row = 0; row < 2; row++) {
      for (int i = 0; i < 10; i++) {
        final y = size.height * (row == 0 ? 0.2 : 0.78) + i * 7;
        final path = Path()..moveTo(0, y);
        final bend = math.sin(i * .15 + phase) * 90;
        path.cubicTo(size.width * .35, y - bend, size.width * .65, y + bend,
            size.width, y - 20);
        pen.shader = ribbons;
        pen.strokeWidth = i == 4 ? 1.8 : .7;
        canvas.drawPath(path, pen);
        if (i % 3 == 0) {
          final x = (t + i * .19) % 1;
          final u = 1 - x;
          final dy = y + 3 * u * x * (x - u) * bend - 20 * x * x * x;
          canvas.drawCircle(
              Offset(
                  size.width *
                      (1.05 * x * u * u + 1.95 * x * x * u + x * x * x),
                  dy),
              3,
              Paint()..color = Color(row == 0 ? 0x8931ad96 : 0x99e3a33b));
        }
      }
    }
  }

  @override
  bool shouldRepaint(_Waves old) => old.progress != progress;
}

class CareTouches extends StatefulWidget {
  const CareTouches({required this.child, super.key});
  final Widget child;
  @override
  State<CareTouches> createState() => _CareTouchesState();
}

class _CareTouchesState extends State<CareTouches>
    with SingleTickerProviderStateMixin {
  late final AnimationController burst = AnimationController(
      vsync: this, duration: const Duration(milliseconds: 420), value: 1);
  Offset origin = Offset.zero;
  @override
  void dispose() {
    burst.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (MediaQuery.disableAnimationsOf(context)) return widget.child;
    return Listener(
        onPointerDown: (e) {
          origin = e.localPosition;
          burst.forward(from: 0);
        },
        child: Stack(fit: StackFit.expand, children: [
          widget.child,
          const IgnorePointer(child: EmeraldField()),
          IgnorePointer(
              child: RepaintBoundary(
                  child: AnimatedBuilder(
                      animation: burst,
                      builder: (_, child) =>
                          CustomPaint(painter: _Burst(origin, burst.value)))))
        ]));
  }
}

class _Burst extends CustomPainter {
  _Burst(this.origin, this.t);
  final Offset origin;
  final double t;
  @override
  void paint(Canvas canvas, Size size) {
    if (t == 1) return;
    final ripple = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.6
      ..color = Color.fromARGB((105 * (1 - t)).round(), 8, 157, 131);
    canvas.drawCircle(origin, 6 + 32 * Curves.easeOut.transform(t), ripple);
    const colors = [0xff0cb89c, 0xffffb844, 0xff56bcdc, 0xff7391dd];
    for (int i = 0; i < 8; i++) {
      final a = i * math.pi * 2 / 8;
      final p = origin +
          Offset(math.cos(a), math.sin(a)) *
              (10 + 30 * Curves.easeOut.transform(t));
      canvas.drawCircle(
          p, 2.6 * (1 - t), Paint()..color = Color(colors[i % 4]));
    }
  }

  @override
  bool shouldRepaint(_Burst old) => old.t != t || old.origin != origin;
}

/// The same timed cycle drives the auth emblem and the subtle screen edges.
/// Pause between cycles so screens can settle and an idle device can rest.
class EmeraldField extends StatefulWidget {
  const EmeraldField({super.key, this.emblem = false});
  final bool emblem;
  @override
  State<EmeraldField> createState() => _EmeraldFieldState();
}

class _EmeraldFieldState extends State<EmeraldField>
    with SingleTickerProviderStateMixin {
  late final AnimationController flow = AnimationController(
      vsync: this, duration: const Duration(seconds: 7));
  Timer? timer;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context) || !TickerMode.of(context)) {
      timer?.cancel();
      timer = null;
      flow.stop();
    } else if (timer == null) {
      flow.forward(from: 0);
      timer = Timer.periodic(const Duration(seconds: 9), (_) {
        if (!flow.isAnimating) flow.forward(from: 0);
      });
    }
  }

  @override
  void dispose() {
    timer?.cancel();
    flow.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final field = CustomPaint(painter: _EmeraldPainter(flow, widget.emblem));
    if (!widget.emblem) return RepaintBoundary(child: field);
    return SizedBox.square(
      dimension: 154,
      child: RepaintBoundary(child: Stack(alignment: Alignment.center, children: [
        Positioned.fill(child: field),
        ClipRRect(borderRadius: BorderRadius.circular(17),
          child: Image.asset('assets/images/caregrid_logo.png', width: 60, height: 60)),
        for (final item in const [
          (Alignment(-.76,-.62), Icons.favorite_border, false),
          (Alignment(.84,-.45), Icons.soup_kitchen_outlined, true),
          (Alignment(-.65,.68), Icons.medication_outlined, true),
          (Alignment(.63,.70), Icons.verified_user_outlined, false),
        ])
          Align(alignment: item.$1, child: AnimatedBuilder(
            animation: flow,
            child: Container(padding: const EdgeInsets.all(6),
              decoration: BoxDecoration(color: const Color(0xff097867),
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: const Color(0x779fffe5))),
              child: Icon(item.$2, size: 18,
                color: item.$3 ? const Color(0xffffda83) : Colors.white)),
            builder: (_, child) => Transform.translate(
              offset: Offset(0, 4 * math.sin(flow.value * math.pi * 2) * item.$1.x),
              child: child))),
      ])),
    );
  }
}

class _EmeraldPainter extends CustomPainter {
  _EmeraldPainter(this.flow, this.emblem) : super(repaint: flow);
  final Animation<double> flow;
  final bool emblem;
  @override
  void paint(Canvas canvas, Size size) {
    final a = flow.value * math.pi * 2;
    final pen = Paint()..style = PaintingStyle.stroke..strokeWidth = .9;
    if (emblem) {
      final center = size.center(Offset.zero);
      for (var i=0; i<3; i++) {
        final radius = size.shortestSide * (.32 + .08*i);
        pen.color = const Color(0x47baffec);
        canvas.drawCircle(center, radius, pen);
        final point = center + Offset.fromDirection((i.isEven ? a : -a)+i*2.5, radius);
        canvas.drawCircle(point, 2.8, Paint()..color =
          i.isEven ? const Color(0xff8bffdf) : const Color(0xffffce70));
      }
      return;
    }
    for (final side in [0,1]) {
      canvas.save();
      if (side==1) {
        canvas.translate(size.width,size.height);
        canvas.rotate(math.pi);
      }
      for (int i=0;i<9;i++) {
        final y = i*3.4;
        final w = size.width;
        final bend = 22*math.sin(a+i*.1);
        pen.color = side==0 ? const Color(0x3104a887) : const Color(0x37df9e29);
        canvas.drawPath(Path()..moveTo(0,y)
          ..cubicTo(.32*w,y+25+bend,.68*w, -28-bend,w,y*.7),pen);
      }
      canvas.restore();
    }
  }
  @override
  bool shouldRepaint(_EmeraldPainter old) => old.flow!=flow || old.emblem!=emblem;
}
