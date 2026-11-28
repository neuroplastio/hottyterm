---
title: "Hover paints on the paint thread"
patch: 0074-hottyterm-hover-paints-on-the-paint-thread-and-waits.patch
upstream-fit: no
---

**What it changes:** a mouse move over a hotty surface no longer paints
that surface on the app's thread with the terminal's lock held. The move
is queued for the paint thread (`pending_hover`, taken with the other
pending input in `takePending`), as a finger's move already was, and
hover's restyle is painted there (`inputPaint`). A move never waits for
a paint under way.

**Why we carry it:** on a surface that animates, each move cost two whole
paints on the app's thread, and the renderer and the frame clock waited
on both: hover lagged and frames were dropped while the pointer moved.
Only `src/termio/hotty.zig` changes.

**For upstream:** no. It is hotty's own input path.
