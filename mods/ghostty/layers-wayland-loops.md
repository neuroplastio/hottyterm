---
title: "GTK on Wayland plays a hotty layer's loops in subsurfaces"
patch: 0036-gtk-on-Wayland-a-layer-s-loops-play-in-subsurfaces.patch
upstream-fit: no
---

**What it changes:** stage 2a on Wayland. The loops hotty-blitz hands
over (`layers.md`) play in subsurfaces of the layer's own
(`layers-wayland.md`), over its pixels, which are cleared where they play.
A flipbook is one shm buffer per image, attached as its keys come, on one
GLib timer for the window. A fade is its two images, the high one at the
curve's opacity through `wp_alpha_modifier_v1`, set at each frame
callback. A flipbook's commits wait for their frame callback too, so a
hidden window plays nothing. Each is padded to whole surface units, as the
layer is. A layer plays loops only while it is a subsurface with no layer over
it (Hyprland draws nested subsurfaces over every other layer): one GTK
draws, or one under another, gives them back, and hotty-blitz delivers its whole frame again and paints
them itself; once it is a subsurface again, the refused offer is asked for
again (`Layers.setPlayable`). Without the alpha modifier, fades are
refused. It binds `wp_alpha_modifier_v1` with the registry Ghostty keeps
(two lines in `Globals.zig`, two in `SharedDeps.zig`). It also fixes a
layer that dropped a frame it owed when its buffer was busy.

**Why we carry it:** with the loops in the compositor, hottyterm does
nothing for an animation but attach a buffer at each key or set an
opacity. `docs/compositor.md` has the numbers.

**For upstream:** no. It plays hotty's loops.
