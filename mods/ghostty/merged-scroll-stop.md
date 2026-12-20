---
title: "Consume the last scroll delta once on GTK"
patch: 0054-hottyterm-consume-merged-scroll-stops-on-GTK.patch
upstream-fit: no
---

GDK sometimes combines the last movement and the scroll stop. A Hotty
surface can take that movement, including when a paced canvas accumulates
several steps. Letting GTK's normal scroll controller see the same event
also sends wheel steps to the terminal. That can move a live pane under
the canvas.

Consume the combined event when Hotty took its movement. Let empty stops
reach GTK to finish its own scrolling, except for a captured PLX swipe.
Ordinary terminal scrolling still gets its full event stream. The two
input routes meet in the Hotty adapter, which is specific to this fork.
