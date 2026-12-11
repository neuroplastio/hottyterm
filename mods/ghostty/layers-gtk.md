---
title: "GTK composites hotty layers as GL textures"
patch: 0030-gtk-hotty-layers-are-GL-textures-over-the-terminal-s.patch
upstream-fit: no
---

**What it changes:** `RenderSurface` snapshots each hotty layer as its own
texture over the terminal's, where the frame says it shows, clipped to its
placement. A layer's texture is one of up to three GL textures in a
context shared with GTK's. The next one is brought up to date from the
newest on the GPU (`glCopyImageSubData`), only the rectangles that changed
are uploaded (`glTexSubImage2D`), and GTK waits on a fence. Without GL, a
layer is a memory texture. A layer shown at its own size is appended as a
plain texture, as the terminal's frame is, so at a fractional scale GTK
doesn't resample it through an offscreen. On Wayland most layers are
subsurfaces instead (`layers-wayland.md`); this draws the rest, and all of
them on X11.

**Why we carry it:** GTK 4.24's GL renderer uploads a memory texture
whole, even with an update region, so the layers upload their own
changes; and layers came out blurred at a fractional scale while the text
stayed sharp.

**For upstream:** no. It composites hotty's layers.
