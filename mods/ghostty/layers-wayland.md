---
title: "GTK on Wayland shows hotty layers as subsurfaces"
patch: 0035-gtk-hotty-layers-are-Wayland-subsurfaces-the-paint-t.patch
upstream-fit: no
---

**What it changes:** on Wayland, each hotty layer (`layers.md`) is a
`wl_subsurface` of the window's surface, in desync mode, with `wl_shm`
buffers that the paint thread fills with the rectangles that changed and
commits right after it paints, so GTK draws no frame for an animation
(`src/apprt/gtk/hotty_subsurfaces.zig`). The render surface's snapshot
places the layers with each terminal frame, so a move goes out with GTK's
commit of it; a subsurface whose buffer must change as well is
synchronized for that frame and back to desync after GDK commits. A buffer
holds only what shows, clipped to the frame and to the widgets around it,
and padded to whole surface units at a fractional scale so that each of
its pixels lands on one device pixel. A layer GTK draws something over
(a widget painted after the terminal whose last render node meets it: the
search bar, toasts, dialogs, the unfocused-split dim, a floating window's
corners) stays a GL texture (`layers-gtk.md`) until it is clear, as does
one shown at another size; where those widgets are laid out is compared
in each frame's layout phase, so one that appears is under no layer even
in the frame that first paints it; GTK's offload of the terminal is off while a
layer is a subsurface, so no subsurface of GTK's sits above them. It binds
`wl_subcompositor`, `wl_shm` and `wp_viewporter` with the registry Ghostty
keeps. X11 is unchanged.

**Why we carry it:** as GL textures, every frame of a pulsing dot was a
GTK snapshot and GSK render of the window: about 0.08 cores at 144 Hz on
an AMD GPU, most of it GTK's main thread. `docs/compositor.md` has the
design and the numbers.

**For upstream:** no. It composites hotty's layers. The approach would
suit animated kitty images on Wayland, but not this code.
