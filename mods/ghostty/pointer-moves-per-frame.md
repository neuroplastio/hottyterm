---
title: "A held or hovered surface takes a frame's merged motions as one"
patch: 0044-hottyterm-a-held-or-hovered-surface-takes-a-frame-s-.patch
upstream-fit: no
---

**What it changes:** GTK merges a frame's pointer motions into one event
and keeps the others in its history while a button is down or for a pen
(`pointer-time-history.md` passes each through the motion handler). While
a surface holds the pointer (a press it took) or the pointer hovers one,
the merged motions now wait in a thread-local trail for the event's own
move, and `hotty.zig` hands them to hotty-blitz with it in one call,
`hotty_host_input_moves`: one lock, one wait for a paint under way, one
hit test, one render and one round of events a frame. Each merged motion
keeps its own position, time and pressure, so a precise drag's `pts`, its
ink and its release's velocity are what they were (SPEC §9.1, §9.11).
Elsewhere, the cells and a program that holds the pointer still see each
merged motion. Upstream lines: in the GTK surface, the scale passed to the
history, and a still pointer goes on when merged motions moved.

**Why we carry it:** a 1000 Hz mouse sent about 800 moves a second to
hotty-blitz, each under the terminal's lock and followed by a render;
while a paced surface was dragged, each also waited for the paint thread,
440 ms a second, and the window fell from about 140 frames a second to 46.

**For upstream:** no. It feeds hotty-blitz; the cells keep upstream's
handling.
