---
title: "Each finger reaches a surface by its own id (GTK)"
patch: 0080-gtk-each-finger-on-the-touchscreen-reaches-a-surface.patch
upstream-fit: no
---

**What it changes:** the capture-phase legacy controller hands hotty-blitz
every GDK touch event, before GTK's gestures see it. Each finger goes by
its sequence, through down, move, up and cancel (SPEC §9.1, §9.8).
hotty-blitz decides each finger alone and recognises two fingers' gesture
itself, so the terminal no longer ends a touch when a second finger lands.
GTK's touch drag first asks whether the host left its finger to the
terminal. If so, it scrolls the cells and reports the scroll as a finger's
pan, from a begin to an end. The long press holds its own finger. A finger
on the cells outside the program's areas is reported only at its touch and
lift. This replaces the single-finger hooks of the earlier touch patches,
and the workbench's cancel-then-up workaround is gone. Upstream lines: 31
hottyterm lines out of `src/apprt/gtk/class/surface.zig`, 11 in.

**Why we carry it:** HOTTY programs draw with many fingers and pinch on
touchscreens, and a multitouch device is the reason to have hotty 0.10.

**For upstream:** no. Ghostty has no per-finger consumer. The lines in
`surface.zig` only route GTK's gestures past hotty-blitz.
