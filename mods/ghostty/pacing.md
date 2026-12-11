---
title: "Motion follows reduced motion and the display's rate, and plays only in view"
patch: 0024-hottyterm-motion-follows-reduced-motion-and-the-refr.patch
upstream-fit: no
---

**What it changes:** `prefers-reduced-motion` follows GtkSettings'
`gtk-enable-animations` and macOS's `accessibilityDisplayShouldReduceMotion`,
watched and sent to `hotty_host_set_reduced_motion`. The display's refresh
rate goes to `hotty_host_set_refresh_rate`, so CSS animations, transitions
and fading scrollbars ask for frames at that rate rather than 60 Hz: on
GTK from the monitor the window's surface is on, on macOS from the screen.
The terminal tells hotty-blitz which surfaces can be seen
(`hotty_host_set_seen`): placed on the screen that shows, on rows of the
view, in a visible window; what plays out of view asks for no frames.
Upstream lines: the GTK lifecycle calls, a small embedded C bridge and its
header, and AppKit's observers.

**Why we carry it:** an accessibility setting a browser follows; motion at
the display's own rate; and no paints nobody sees.

**For upstream:** no. Each feeds hotty-blitz.
