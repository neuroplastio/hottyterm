---
title: "A vertical scroll in surface units is precise (GTK)"
patch: 0033-gtk-a-vertical-scroll-in-surface-units-is-precise.patch
upstream-fit: maybe
---

**What it changes:** `ecMouseScroll` took a vertical scroll as precise
only between the controller's scroll-begin and scroll-end. A scroll whose first
events came before scroll-begin, or from a device that sends no begin,
went as wheel notches, so every event of a touchpad's swipe scrolled a
whole row. The controller's unit now decides as well:
`GDK_SCROLL_UNIT_SURFACE` is a touchpad's or another precise device's.
Upstream lines: two changed and one added in
`src/apprt/gtk/class/surface.zig`.

**Why we carry it:** found while porting to hotty 0.10. A virtual pointer's
finger scroll on a headless sway jumped by rows. A real touchpad can do the
same at a swipe's first events.

**For upstream:** maybe. It is a small, generic fix in upstream's style.
Upstream would want it shown on a real touchpad first, and we have checked
it only on a virtual one.
