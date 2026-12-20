---
title: "Retain motion stage textures on GTK"
patch: 0057-hottyterm-retain-motion-stage-textures-on-GTK.patch
upstream-fit: no
---

A Hotty motion stage can show a source more than once. Drawing every
view into a fresh bitmap on each input sample made a camera move cost
as much as repainting the entire screen. Negotiate version 4 of the
hotty-blitz feedback presenter and keep a texture per source revision.
GTK draws the views in order with fractional positions, scale, clipping
and opacity. Bounded retention of offscreen cards makes reversing a pan
cheap. Keep the frozen grid through a switch to an HTML view so reversing
a drag shows the same cells.

Older libraries and HOTTY_STAGE_LAYERS=0 keep software composition.
Request a complete flat frame on rejection or texture loss. The ordered
views, source lifetime and native grid binding belong to Hotty.
