---
title: "A tablet's pen makes the pointer a pen (macOS)"
patch: 0088-macos-a-tablet-s-pen-near-the-tablet-makes-the-point.patch
upstream-fit: no
---

**What it changes:** `SurfaceView`'s `tabletProximity(with:)` tells
`hotty.zig`, through `hottyterm_surface_pen`, when a pen comes near the
tablet and when it leaves. A tablet's puck counts as a mouse. Presses and
moves until the pen leaves reach hotty-blitz as a pen's (SPEC §9,
`pointer`), and the first pen seen joins the pointers behind the media
features (SPEC §8). The trackpad or mouse stays the primary pointer, with
hover. AppKit reports no tablet until its pen comes near. Upstream lines:
one added in `include/ghostty.h`, eight in `SurfaceView_AppKit.swift`, four
in `src/apprt/embedded.zig`.

**Why we carry it:** the GTK pointer kind's reason, on a Mac. Unchecked on
a Mac.

**For upstream:** no. Ghostty's mouse reports carry no device kind.
