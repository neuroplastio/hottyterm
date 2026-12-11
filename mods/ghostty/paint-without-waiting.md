---
title: "A hold's end, hover and deltas paint without waiting on the host"
patch: 0028-hottyterm-a-hold-s-end-hover-and-deltas-paint-withou.patch
upstream-fit: no
---

**What it changes:** the end of the renderer's hold queues a render only
if it kept a frame back. A mouse move over a surface is queued for the
paint thread (`pending_hover`) instead of painting on the app's thread
with the terminal's lock held, and never waits for a paint under way.
While the paint thread has the host, the stream hands each hotty command
to the host's inlet (`hotty_inlet_osc`): a chunk or a delta is queued for
a surface rendering away, and only a command the inlet holds waits.

**Why we carry it:** every paint ended in a terminal frame, each move over
an animating surface cost two paints on the app's thread, and the stream
thread spent much of its time waiting on paints: animations drew the
whole terminal, hover lagged, and frames dropped.

**For upstream:** no. The hold, the paint thread and the inlet are hotty's.
