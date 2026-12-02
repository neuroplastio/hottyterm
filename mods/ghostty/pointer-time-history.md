---
title: "Pointer input carries the device's time, a pen's pressure and GTK's merged motions"
patch: 0038-hottyterm-pointer-input-carries-the-device-s-time-a-.patch
upstream-fit: maybe
---

**What it changes:** every pointer input handed to hotty-blitz carries
the device's event time and a pen's pressure (`hotty_input.time`,
`.pressure`). On GTK, the capture-phase controller that already sees
every press, release, motion and touch records them from the event; on
macOS, `hotty.zig` reads them from `NSApp.currentEvent`. GTK merges the
pointer motions of one frame into a single event, and keeps the others
in its history while a button is down or for a pen. The motion handler
now passes each merged motion first, with its own time and pressure, then
the event itself. Upstream lines: five in the GTK surface, where the
motion handler calls the history and then its own body, split out as
`motionAt`.

**Why we carry it:** a hotty element with `path` hears a drag's every
point, timed from the press on the device's clock, with a pen's pressure
(SPEC §9.1): a brush or a lasso keeps its shape. Without the history a
1000 Hz mouse reaches the surface at the frame rate, about 60 steps a
second.

**For upstream:** maybe, for the history. A paint program in the
terminal that reads mouse reports would see every step too, but
Ghostty's mouse reports carry no time, and the extra reports cost a
little at high rates. The times and the pressure are hotty's alone.
