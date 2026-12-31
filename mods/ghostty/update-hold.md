---
title: "An update's hold lasts until its surfaces' frames are in"
patch: 0064-hottyterm-an-update-s-hold-lasts-until-its-surfaces-.patch
upstream-fit: no
---

**What it changes:** the renderer's hold after a synchronized update ends
when the surfaces that the update named have given their frames, not when
hotty-blitz has nothing dirty. The stream tells hotty-blitz where an
update begins and ends (`hotty_inlet_set_updating`), and the hold asks
which update still waits for a frame (`hotty_host_update_owed`). Only a
change of layout holds: an update in which a surface was placed anew,
moved, resized, hidden or deleted. A placement that says what the surface
has already is no change; one of a hidden surface is, and its frame is
asked for anew (the hidden-layer patch), so that update waits for it. An
update of content alone is shown as it comes, its cells at once, so typing
waits for nothing. When the oldest update is in and a later one still
waits, the renderer draws a frame before it is held again. The hold ends
250 ms after the end of the oldest update that isn't shown (it was 100
ms), and reaching that is stamped in the trace (`term.hold.limit`).

**Why we carry it:** a terminal must not show a state from inside a
synchronized update (SPEC §6.3). A surface drawn on another thread is
clean once its frame is asked for, and the frame comes later, so the
hold ended too early: the cells of a new layout were shown beside a
surface at its old place or with its old picture. The price: when a
program moves a slow surface together with cells, the cells wait for its
paint, where they came at once before. In our test on a simulated
display that was about 80 ms at the median for a paint of 60 to 75 ms,
and it is 250 ms at most. One limit stays: there is one grid of cells,
so when layout updates end faster than their surfaces paint, a picture
can show newer cells beside an older surface.

**For upstream:** no. The hold and the paint thread are hotty's, and all
of it is in `src/termio/hotty.zig`.
