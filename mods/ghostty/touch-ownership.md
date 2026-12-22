---
title: "Keep GTK touch ownership and cancels"
patch: 0053-hottyterm-keep-GTK-touch-ownership-and-cancels.patch
upstream-fit: no
---

**What it changes:** when a touch's press bubbles up to the click
gesture, hottyterm asks again whether hotty owns that touch, because
GTK's capture-phase drag can run before `surfaceTouch` has seen it. A
touch area's drag (SPEC §9.6), such as a pane divider, then keeps its
primary drag instead of becoming a click. A touch cancel that GDK sends
without a position still reaches hotty, so the finger's drag or gesture
ends cut rather than staying held.

Upstream lines: three in `apprt/gtk/class/surface.zig`'s press handler.

**Why we carry it:** both fix how touches reach hotty surfaces and areas
on GTK.

**For upstream:** no. Both serve hotty's touch routing.
