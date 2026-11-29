---
title: "A trackpad's magnify and rotate reach a surface as one pinch (macOS)"
patch: 0087-macos-a-trackpad-s-magnify-and-rotate-reach-a-surfac.patch
upstream-fit: no
---

**What it changes:** `SurfaceView` overrides `magnify(with:)` and
`rotate(with:)`. Each goes to `hotty.zig` first, through
`hottyterm_surface_gesture`, and to AppKit's own handling only when no
surface takes it. AppKit sends magnify and rotate as separate gestures
that may overlap, so hotty-blitz hears them as one pinch. The pinch runs
from the first gesture's begin to the last one's end. Its scale is one plus
the summed magnification, and its angle is the summed rotation, clockwise,
in degrees (SPEC §9.8). Upstream lines: two added in `include/ghostty.h`,
seventeen in `SurfaceView_AppKit.swift`, five in `src/apprt/embedded.zig`.

**Why we carry it:** the GTK touchpad pinch's reason, on a Mac trackpad.
Unchecked on a Mac.

**For upstream:** no. Ghostty does nothing with either gesture.
