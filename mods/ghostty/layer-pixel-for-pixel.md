---
title: "A layer shown pixel for pixel is drawn as the frame is"
patch: 0076-hottyterm-a-layer-shown-pixel-for-pixel-is-drawn-as-.patch
upstream-fit: no
---

**What it changes:** on GTK, a hotty surface drawn as a compositor layer
is appended to the snapshot as a plain texture, the way the terminal's
own frame is, whenever it is shown at its own size. Only a layer shown at
another size is still appended as a scaled texture.

**Why we carry it:** at a fractional scale (1.5, say) GTK draws a scaled
texture through an offscreen and resamples it, so every surface came out
blurred while the terminal's text stayed sharp, even though each of the
layer's pixels lands on exactly one device pixel. It showed after moving
to a screen at a fractional scale. Only
`src/apprt/gtk/class/render_surface.zig` changes, in the code the
compositor layers patch added.

**For upstream:** no. Upstream has no compositor layers.
