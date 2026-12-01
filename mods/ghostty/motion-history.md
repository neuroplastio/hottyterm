---
title: "Merged pointer motions and their device times reach hotty"
patch: 0036-gtk-pass-a-motion-s-merged-history-and-device-time-t.patch
upstream-fit: maybe
---

**What it changes:** GTK merges the pointer motions of one frame into a
single event and keeps the rest in its history, while a button is down or
for a pen. The motion handler now passes each merged motion first, with its
own event time and pressure, then the event itself. The hotty side takes
every pointer input's device time and pressure from them
(`hotty_input.time`, `.pressure`). After a press over a surface, until the
release, moves skip the hover path that keeps only the latest move before
the next paint, so the host sees every step even when the surface did not
capture the button.

**Why we carry it:** hotty 0.11's precise drags (V11-01, provisional) send a
brush every step the device made, timed by the device. Without the history
a 1000 Hz mouse reaches the surface at the frame rate, about 60 steps a
second, and the stroke loses its shape.

**What upstream would make of it:** the history replay is useful to any
program that draws with mouse reporting, such as a paint program in the
terminal, but ghostty's mouse reports carry no time, and the extra reports
cost a little at high rates. The hotty half is ours alone.
