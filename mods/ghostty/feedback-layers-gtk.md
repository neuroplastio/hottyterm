---
title: Present held canvas feedback with GTK and retained GL textures
patch: 0041-gtk-present-a-held-canvas-from-three-retained-paint-.patch
upstream-fit: no
---

GTK can request three ordered paint runs from hotty-blitz when a held
canvas translates. The store takes complete generations, updates damaged
moving tiles and publishes poses without copying pixels. GTK clips and
positions the runs over the existing terminal frame. A native Wayland
placement moves into GTK composition when it needs the split.

A full frame replaces the three runs together when the answer arrives
or the group becomes ineligible. A busy GL slot keeps the previous
complete presentation visible. Repeated failure requests a full frame
for the same generation. An ordinary GTK memory texture can display
the fallback if GL allocation fails.

The optional C symbol keeps the older pinned hotty-blitz usable. An
already-presented group wakes GTK directly. Ready-only acknowledgments
still pass through the normal stream parser and host without forcing
a terminal redraw. Trace events distinguish actual uploads, store
copies and presented poses. The callback and its input semantics belong
to hottyterm.
