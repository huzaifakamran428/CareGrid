import 'package:flutter/material.dart';

/// Finite entrance, independent of the network request and the scroll position.
class DeliveryRoute extends StatelessWidget {
  const DeliveryRoute({super.key, this.inverse = false});
  final bool inverse;
  @override
  Widget build(BuildContext context) {
    final color = inverse ? const Color(0xffffd27a) : const Color(0xff087769);
    return ExcludeSemantics(
      child: RepaintBoundary(
        child: SizedBox(
          height: 36,
          child: Stack(
            alignment: Alignment.center,
            children: [
              Positioned(
                bottom: 6,
                left: 0,
                right: 0,
                child: DecoratedBox(
                  decoration: BoxDecoration(color: color.withAlpha(64)),
                  child: const SizedBox(height: 2),
                ),
              ),
              TweenAnimationBuilder<double>(
                duration: MediaQuery.disableAnimationsOf(context)
                    ? Duration.zero
                    : const Duration(milliseconds: 1850),
                tween: Tween(begin: 0.0, end: 1.0),
                curve: Curves.easeInOutCubic,
                child: Icon(
                  Icons.local_shipping_rounded,
                  size: 30,
                  color: color,
                ),
                builder: (_, progress, child) => Align(
                  alignment: Alignment(-1 + progress * 1.90, -.46),
                  child: child,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
