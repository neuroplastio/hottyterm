---
title: "A surface that a scroll cut keeps its cut"
patch: 0067-hottyterm-a-surface-that-a-scroll-cut-keeps-its-cut.patch
upstream-fit: no
---

**What it changes:** a placed surface knows how many rows the terminal
has cut at its top and at its bottom. The terminal cuts a kitty
placement that a scroll takes partly out of what scrolls: at a margin of
a scroll region, and at the top of a screen with no scrollback. After
each batch of output hottyterm reads the cut from the placement itself
(the rows that are left, and the image row it starts at). The pointer's
place in the surface and the rectangle the surface is seen in come from
the rows that are left, and a frame at a new cell size keeps the same
cut. A surface shown again is whole again.

**Why we carry it:** a surface's placement behaves as a kitty placement
does (SPEC §5.4), so the terminal's cut is right, and hottyterm has to
follow it. It kept the rectangle as placed: on a surface cut by a row at
the top, a press landed a row above what was under the pointer, the rows
below the cut surface still took the pointer, and the next change of the
cell size (a zoom, another font) brought the cut rows back over cells
that are not the surface's.

**For upstream:** no. All of it is in `src/termio/hotty.zig`, and
upstream's own cut is used as it is.
