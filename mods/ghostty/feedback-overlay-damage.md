---
title: Update stationary feedback layers while the canvas moves
patch: 0042-gtk-patch-retained-canvas-paint-runs-together.patch
upstream-fit: no
---

The diagnostics overlay in hotty-draw updates its SVG charts and text
twice a second. GTK negotiates version 2 of the feedback callback so a
change in the above run can reuse the moving and below textures. It
still accepts version 1 from an older host.

The store validates and reserves all changed runs before publishing any
of them. GTK stages their textures together. While a texture slot for
a stationary update is busy, the canvas can move over the last complete
set of pixels. Seeded slots catch up using the damage rectangles. This
patch implements the hotty-blitz feedback ABI in hottyterm.
