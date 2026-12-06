---
title: "A surface's finger moves during a paint go to the paint thread"
patch: 0047-hottyterm-a-surface-s-finger-moves-during-a-paint-go.patch
upstream-fit: no
---

**What it changes:** while the paint thread has hotty-blitz, the moves of
any finger a surface has (one it pans, one it drags, either finger of a
pinch) queue in the order they came, every step kept, and the paint
thread hands them over before its next paint. Before, only a finger that
panned had its latest move handed over this way. A full queue (32 moves)
keeps a finger's latest move in place of its last one waiting.

**Why we carry it:** a two-finger pinch on the touchscreen called into
the host on GTK's main thread for every move, each waiting out the paint
under way: the main thread waited 245 ms of every 250, and the frame
clock presented nothing until the fingers lifted.

**For upstream:** no. It is hotty-blitz's input path.
