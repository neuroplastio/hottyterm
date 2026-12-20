---
title: "Composite translated pane pairs on GTK"
patch: 0056-hottyterm-composite-translated-pane-pairs-on-GTK.patch
upstream-fit: no
---

A sliding pair of clipped panes can cost a complete CPU raster and
buffer copy on every move. GTK already keeps three textures for a
Hotty feedback group. Use those slots for a background and two panes
and move each pane independently, including fractional translations.
The placement clips the result. A pose references the same buffers as
the first frame, even when the user reverses direction.

The adapter asks for version 3 of the hotty-blitz feedback presenter.
Older libraries and HOTTY_PANE_LAYERS=0 keep the single moving group.
Reject malformed descriptors or missing textures and request a flat
frame. The descriptor and scene state belong to Hotty's C interface.
