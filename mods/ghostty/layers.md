---
title: "hotty surfaces are layers the apprt composites"
patch: 0030-hottyterm-hotty-surfaces-are-layers-the-apprt-compos.patch
upstream-fit: no
---

**What it changes:** a surface placed above the text on the active screen
is a layer. Its paints go to a store of premultiplied pixels
(`src/renderer/hotty_layers.zig`), with the rectangles that changed, and
the renderer draws no quad for it. Each exported frame carries where its
layers show (`Geometry`), so a scroll moves them with the cells. A paint
that changed only layers asks the apprt to composite again and draws no
terminal frame. A surface that stops being a layer is drawn into its
kitty image again whole. A layer is kept by surface name: placed again
with a new image, it takes that image's pixels, with a version no other
layer's pixels share. A change of layers marks the image storage mutated
(`markMutated`), so the next edit gets a stamp of its own.
A layer also keeps its surface's loops, the infinite animations
hotty-blitz offers once it has seen them whole (`Loops`), for an apprt
that plays them; a surface that is no layer declines them. They come off
with the frame after them, under the store's lock. An apprt's notifier
runs on the painting thread, outside the store's lock, and may take the
pixels and show them itself (Wayland's subsurfaces do); a layer it leaves
untaken gets a redraw.

**Why we carry it:** it's stages 1 and 2a of `docs/compositor.md`, the
browser's model: only a surface's changed pixels move, and its loops run
in the compositor. The apprt patches
(`layers-gtk.md`, `layers-wayland.md`, `layers-macos.md`) composite
them.

**For upstream:** no. It's built on hotty's surfaces. Animated kitty
images could use the same idea, but not this code.
