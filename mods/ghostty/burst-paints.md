---
title: "Coalesce burst paints on the GTK frame clock"
patch: 0052-hottyterm-coalesce-burst-paints-on-the-GTK-frame-clo.patch
upstream-fit: no
---

When a program sends delta frames faster than the display can show them,
the paint thread can spend most of a refresh rasterizing two poses of
one overlay. Sample GTK's refresh interval and allow a short wait for a
second delta when the timing indicates that both poses target the same
refresh. Parse every delta and keep the terminal's synchronized output
hold. Release on the next pose, other work or a bounded timeout. A pause
must leave the latest pose visible.

The two hooks connect the GTK snapshot and the completed stream batch
to the Hotty paint thread. The delta format, holds and worker are specific
to Hotty.
