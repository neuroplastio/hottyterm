---
title: "A touchpad's pinch reaches a surface that takes gestures (GTK)"
patch: 0084-gtk-a-touchpad-s-pinch-reaches-a-surface-that-takes-.patch
upstream-fit: no
---

**What it changes:** the legacy controller hands GDK's touchpad pinch
events to `hotty_host_pinch`, from begin to end or cancel. Each carries the
scale since the begin, the angle summed from GDK's deltas in degrees, and
how far the fingers' centre moved, so a pinch pans as it zooms. Over an
element with `gesture` in its `data-on` it is the program's (SPEC §9.8),
and the surface the pointer was over at the begin keeps it to the end.
Anywhere else it is the terminal's, which does nothing with it, as before.
This replaces the workbench's GestureZoom, which saw neither rotation nor
the centre. No upstream lines change.

**Why we carry it:** hotty 0.10 programs zoom and rotate with two fingers
on a touchpad as on a touchscreen.

**For upstream:** no. Ghostty does nothing with a pinch.
