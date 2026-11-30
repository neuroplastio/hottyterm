---
title: "hotty surfaces paint off the terminal's lock, straight into their image"
patch: 0021-hottyterm-surfaces-paint-off-the-terminal-s-lock-str.patch
upstream-fit: no
---

**What it changes:** hotty-blitz paints a surface with the terminal's lock
let go, on a thread of its own, `hotty-paint`, and the stream parses on
meanwhile. A first frame stays on `io-reader`, in order. While a paint
runs, anything else that calls hotty-blitz waits on a condition, and the
painter applies its frames once it has the lock back, ahead of the stream.
A frame's changed rectangles are converted into the image's pixels in
place, a row at a time and only translucent pixels fixed, and logged as a
frame edit logs them, instead of each going through a kitty `a=f` command
and two more copies. Scrolls and a finger's moves that pan a surface mark
the host dirty and wake the painter rather than painting on GTK's main
thread; the latest move and the sum of the scrolls wait for a paint under
way, so a lift never goes ahead of its moves. The renderer waits for each
paint, so one frame shows the cells and the surfaces drawn for them, and
after a synchronized update for its repaint (SPEC §6.3), at most 100 ms.

**Why we carry it:** gov R-22 S1: `io-reader` held the lock for the whole
of each paint, 35–50 ms when plx opens a palette, and a key in another
window waited that long. On a 10 Hz dashboard, delivering a frame fell
from about 4.8M instructions to 1.9M.

**For upstream:** no. It is hotty's painting.
