---
title: "Fingers laid on the touchpad stop what coasts (GTK)"
patch: 0072-hottyterm-fingers-laid-on-the-touchpad-stop-what-coa.patch
upstream-fit: no
---

**What it changes:** a scroll that ends with a speed coasts on in a
surface (SPEC §5.3), and the user's next scroll stops it where it is. Now
fingers laid on the touchpad stop it too, before they move. GDK tells of
them since 4.6, where the compositor does, as a touchpad hold event; the
legacy controller that already reads GDK's scroll and pinch events hands
its begin to the host as a touchpad's scroll that moves nothing, in no
phase and with no keys, at the pointer. That is what the host already
hears from AppKit while fingers may begin a scroll. So it begins no
gesture, and no swipe or wheel of a zone's: a program hears nothing of
it. The hold's end is not told, and a hold in the middle of a scroll is
that scroll's fingers resting. 60 lines, all in `src/termio/hotty.zig`;
none in upstream's files.

**Why we carry it:** without it a coast runs on under resting fingers,
which no other scrolling on the desktop does.

**For upstream:** no. Ghostty's own scrollback doesn't coast on Linux, so
there is nothing for a hold to stop; it only means something with hotty's
surfaces.
