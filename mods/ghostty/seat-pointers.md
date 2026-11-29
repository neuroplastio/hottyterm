---
title: "The surfaces' pointer media features follow the seat (GTK)"
patch: 0085-gtk-the-surfaces-pointer-media-features-follow-the-s.patch
upstream-fit: no
---

**What it changes:** hotty-blitz answers `pointer`, `any-pointer`,
`hover` and `any-hover` from the device's pointers (SPEC §8, HOST.md
§4.2). The seat's pointing devices are read when the core surface is made,
and again whenever one is plugged or unplugged. A mouse, a touchpad, a
trackpoint or a pen is fine and hovers; a touchscreen is coarse and
doesn't. The primary pointer is a mouse or touchpad where the seat has
one, else a pen, else the touchscreen. A change redraws every surface, and
the program hears nothing. Upstream lines: two added in
`src/apprt/gtk/class/surface.zig`, beside the motion watch's.

**Why we carry it:** a surface's CSS sizes its targets for a finger only
when it can tell the device has one.

**For upstream:** no. Ghostty has no CSS media features.
