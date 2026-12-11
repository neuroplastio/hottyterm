---
title: "A pinch's end keeps the scale the fingers left it at"
patch: 0039-gtk-a-pinch-s-end-and-cancel-keep-its-scale.patch
upstream-fit: no
---

**What it changes:** GDK's Wayland backend puts scale 1 and angle 0 on a
touchpad pinch's end and cancel, since the protocol sends neither with
them. hottyterm passed them to hotty-blitz as the gesture's final
transform, so `gestureend` said scale 1 and a zoom sprang back as the
fingers lifted. The end and cancel now carry the last update's scale; the
angle was already summed from the deltas. All of it is in `hotty.zig`, no
upstream lines.

**Why we carry it:** a program zoomed by a touchpad pinch (SPEC §9.8) commits
the transform `gestureend` says.

**Upstream:** it fixes hottyterm's own hotty code, which upstream does not
have.
